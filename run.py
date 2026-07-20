#!/usr/bin/env python3
"""
MMV batch automation for a saved Google AI Studio prompt -- no API key needed.

It drives your own logged-in Chrome:

    reload prompt page -> paste (prompt.txt + N MMV rows from input.csv)
    -> click Run -> wait for the answer -> read the response
    -> append rows to output.csv -> checkpoint progress.json -> next batch

Resume-safe: stop anytime with Ctrl+C, rerun the same command to continue.
Raw model output for every batch is also saved in responses/batch_XXXX.txt.

Usage:
    python run.py --login       first time only: sign into Google, then Enter
    python run.py --self-test   verify the page controls are found
    python run.py --dry-run     print what batch 1 would send (no browser)
    python run.py               process everything (resumes automatically)
    python run.py --fresh       discard saved progress and start over
    python run.py --batch-size 25
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import random
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import config as C

try:
    from tqdm import tqdm
except ImportError:  # progress bar is nice-to-have, not required
    def tqdm(*_a, **_k):
        class _Bar:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def update(self, n): log.info("progress: +%s rows", n)
        return _Bar()

log = logging.getLogger("mmv")
BASE_DIR = Path(__file__).resolve().parent


def resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else BASE_DIR / path


# --------------------------------------------------------------------- I/O --

def setup_logging() -> None:
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s", "%H:%M:%S")
    log.handlers.clear()
    for h in (logging.FileHandler(resolve(C.LOG_FILE), encoding="utf-8"),
              logging.StreamHandler(sys.stdout)):
        h.setFormatter(fmt)
        log.addHandler(h)


def load_prompt_template() -> str:
    path = resolve(C.PROMPT_FILE)
    if not path.exists():
        sys.exit(f"[error] {C.PROMPT_FILE} not found - paste your AI Studio prompt text into it.")
    text = path.read_text(encoding="utf-8").strip()
    if not text or C.PROMPT_PLACEHOLDER in text:
        sys.exit(f"[error] {C.PROMPT_FILE} still has the placeholder - paste your real prompt first.")
    return text


def read_input_rows() -> tuple[list[str], list[dict]]:
    path = resolve(C.INPUT_CSV)
    if not path.exists():
        sys.exit(f"[error] {C.INPUT_CSV} not found - add your MMV rows (headers: make,model,variant).")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        rows = [dict(r) for r in reader if any((v or "").strip() for v in r.values())]
    if not rows:
        sys.exit(f"[error] {C.INPUT_CSV} has no data rows.")
    return fields, rows


def load_progress() -> dict:
    path = resolve(C.PROGRESS_FILE)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            log.warning("progress.json unreadable - starting fresh.")
    return {"next_row": 0, "failed": []}


def save_progress(prog: dict) -> None:
    resolve(C.PROGRESS_FILE).write_text(json.dumps(prog, indent=2), encoding="utf-8")


def build_batch_text(template: str, fields: list[str], batch_rows: list[dict]) -> str:
    """One tab-separated MMV line per row, appended to (or substituted into) the prompt."""
    block = "\n".join("\t".join((r.get(f) or "").strip() for f in fields) for r in batch_rows)
    if "{BATCH}" in template:
        return template.replace("{BATCH}", block)
    return f"{template.rstrip()}\n\n{block}"


# ----------------------------------------------------------------- parsing --

_FENCE      = re.compile(r"^```[\w-]*\s*$")
_RATE_LIMIT = re.compile(
    r"(rate.?limit|quota exceeded|too many requests|try again later|usage cap|resource exhausted)",
    re.IGNORECASE,
)


def parse_response_lines(text: str) -> list[str]:
    """Strip code fences / markdown-table dressing, keep the data lines."""
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or _FENCE.match(line):
            continue
        if line.startswith("|") and line.endswith("|"):           # markdown table -> TSV
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):          # --- separator row
                continue
            line = "\t".join(cells)
        lines.append(line)
    return lines


def save_raw(batch_index: int, raw: str) -> None:
    d = resolve(C.RESPONSES_DIR)
    d.mkdir(exist_ok=True)
    (d / f"batch_{batch_index:04d}.txt").write_text(raw, encoding="utf-8")


# ------------------------------------------------------------ output writer --

class CsvSink:
    """Append-only writer. Header is written once, on a fresh output.csv."""

    def __init__(self, input_fields: list[str]):
        self.path = resolve(C.OUTPUT_CSV)
        self.input_fields = input_fields
        self.header_written = self.path.exists() and self.path.stat().st_size > 0

    def fresh_start(self) -> None:
        if self.path.exists():
            backup = self.path.with_suffix(f".bak_{time.strftime('%Y%m%d_%H%M%S')}.csv")
            self.path.rename(backup)
            log.info("Old %s moved to %s", self.path.name, backup.name)
        self.header_written = False

    def write_batch(self, batch_rows: list[dict], lines: list[str]) -> None:
        with self.path.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if not self.header_written:
                width = max((len(l.split("\t")) for l in lines), default=1)
                w.writerow(self.input_fields + [f"out_{i}" for i in range(1, width + 1)])
                self.header_written = True
            for i, line in enumerate(lines):
                src = batch_rows[i] if i < len(batch_rows) else {}
                w.writerow([(src.get(fld) or "") for fld in self.input_fields] + line.split("\t"))


# ------------------------------------------------------------------ browser --

def launch_browser(p):
    kwargs = dict(
        user_data_dir=str(resolve(C.PROFILE_DIR)),
        headless=C.HEADLESS,
        no_viewport=True,
        args=["--start-maximized", "--disable-blink-features=AutomationControlled"],
    )
    try:
        return p.chromium.launch_persistent_context(channel="chrome", **kwargs) \
            if C.USE_SYSTEM_CHROME else p.chromium.launch_persistent_context(**kwargs)
    except Exception as exc:
        log.warning("System Chrome unavailable (%s) - using bundled Chromium.", exc)
        return p.chromium.launch_persistent_context(**kwargs)


def first_match(page, key: str):
    """First selector for `key` that is visible right now -> (selector, locator)."""
    for sel in C.SELECTORS[key]:
        try:
            loc = page.locator(sel)
            if loc.count() and loc.first.is_visible():
                return sel, loc
        except Exception:
            continue
    return None, None


def open_prompt_page(page) -> None:
    page.goto(C.PROMPT_URL, timeout=C.NAV_TIMEOUT_MS, wait_until="domcontentloaded")
    waited = 0
    while not first_match(page, "prompt_box")[0]:
        if waited == 0:
            log.info("Prompt box not visible yet - if a Google sign-in is showing,")
            log.info("finish it in the browser window; the script waits for you.")
        page.wait_for_timeout(5000)
        waited += 5


def fill_prompt_box(page, text: str) -> None:
    sel, loc = first_match(page, "prompt_box")
    if not sel:
        raise RuntimeError("prompt input box not found (run: python run.py --self-test)")
    target = loc.first
    target.click()
    if sel.startswith("div[contenteditable"):
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        page.keyboard.insert_text(text)
    else:
        target.fill(text)


def click_run(page) -> None:
    sel, loc = first_match(page, "run_button")
    if not sel:
        raise RuntimeError("Run button not found (run: python run.py --self-test)")
    loc.first.click()


def last_response_text(page) -> str:
    _sel, loc = first_match(page, "response")
    if not loc:
        return ""
    try:
        return (loc.nth(loc.count() - 1).inner_text() or "").strip()
    except Exception:
        return ""


def read_via_clipboard(page) -> str:
    """Fallback: click the built-in Copy button and read the clipboard."""
    _sel, loc = first_match(page, "copy_button")
    if not loc:
        return ""
    try:
        loc.last.click()
        page.wait_for_timeout(600)
        return (page.evaluate("() => navigator.clipboard.readText()") or "").strip()
    except Exception:
        return ""


def get_response_text(page) -> str:
    return last_response_text(page) or read_via_clipboard(page)


def wait_for_answer(page) -> str:
    page.wait_for_timeout(1500)  # let the Run actually kick in
    if C.WAIT_MODE == "fixed":
        page.wait_for_timeout(int(C.FIXED_WAIT_SECONDS * 1000))
        return get_response_text(page)
    start, last, stable = time.time(), "", 0
    while time.time() - start < C.MAX_WAIT_SECONDS:
        txt = get_response_text(page)
        if txt and not first_match(page, "stop_button")[0]:
            stable = stable + 1 if txt == last else 0
            last = txt
            if stable >= C.STABLE_POLLS:
                return txt
        page.wait_for_timeout(1000)
    log.warning("Timed out after %ss - using whatever is on screen.", C.MAX_WAIT_SECONDS)
    return get_response_text(page)


def self_test(page) -> None:
    log.info("--- selector self-test ---")
    for key in C.SELECTORS:
        sel, loc = first_match(page, key)
        extra = ""
        if loc and key == "response":
            extra = f" (preview: {last_response_text(page)[:80]!r})"
        log.info("%-12s : %s%s", key, f"OK -> {sel}" if sel else "NOT FOUND", extra)
    log.info("If any line says NOT FOUND, update SELECTORS in config.py (press F12 on the page).")


# -------------------------------------------------------------- batch logic --

def process_batch(page, template, fields, rows, start, prog, sink, batch_index, end=None) -> int:
    end = end or min(start + C.BATCH_SIZE, len(rows))
    batch = rows[start:end]
    prompt_text = build_batch_text(template, fields, batch)
    label = f"batch {batch_index} (rows {start + 1}-{end})"

    for attempt in range(1, C.MAX_BATCH_RETRIES + 1):
        try:
            if C.RELOAD_EACH_BATCH or attempt > 1:
                open_prompt_page(page)
            fill_prompt_box(page, prompt_text)
            click_run(page)
            raw = wait_for_answer(page)
            if not raw:
                raise RuntimeError("empty response on the page")
            if _RATE_LIMIT.search(raw) and len(raw) < 400:
                raise RuntimeError("rate-limit message from the site")
            lines = parse_response_lines(raw)
            save_raw(batch_index, raw)
            if len(lines) != len(batch):
                log.warning("%s: %s output lines for %s input rows - check responses/batch_%04d.txt",
                            label, len(lines), len(batch), batch_index)
            sink.write_batch(batch, lines)
            prog["next_row"] = max(prog["next_row"], end)
            save_progress(prog)
            log.info("%s done -> %s lines appended.", label, len(lines))
            return end
        except Exception as exc:
            log.warning("%s attempt %s/%s failed: %s", label, attempt, C.MAX_BATCH_RETRIES, exc)
            if attempt < C.MAX_BATCH_RETRIES:
                backoff = C.RETRY_BACKOFF_SECONDS[min(attempt - 1, len(C.RETRY_BACKOFF_SECONDS) - 1)]
                log.info("retrying in %ss ...", backoff)
                time.sleep(backoff)

    prog["failed"].append([start, end])
    save_progress(prog)
    log.error("%s moved to the failed list; continuing with the next batch.", label)
    return end


def run_all(page, fresh: bool) -> None:
    template = load_prompt_template()
    fields, rows = read_input_rows()
    total = len(rows)
    n_batches = (total + C.BATCH_SIZE - 1) // C.BATCH_SIZE
    log.info("%s MMV rows -> %s batches of %s.", total, n_batches, C.BATCH_SIZE)

    prog = load_progress()
    sink = CsvSink(fields)
    if fresh:
        prog = {"next_row": 0, "failed": []}
        save_progress(prog)
        sink.fresh_start()
    if prog["next_row"]:
        log.info("Resuming at row %s of %s.", prog["next_row"] + 1, total)

    open_prompt_page(page)

    row = prog["next_row"]
    batch_index = row // C.BATCH_SIZE
    with tqdm(total=total - row, unit="row") as bar:
        while row < total:
            end = process_batch(page, template, fields, rows, row, prog, sink, batch_index)
            bar.update(end - row)
            row, batch_index = end, batch_index + 1
            if row < total:
                pause = random.uniform(*C.SLEEP_BETWEEN_BATCHES)
                time.sleep(pause)

    # retry pass for batches that failed earlier (this run or a previous one)
    still_failed = []
    for start, end in list(prog["failed"]):
        log.info("retrying failed rows %s-%s ...", start + 1, end)
        before = len(prog["failed"])
        process_batch(page, template, fields, rows, start, prog, sink, batch_index, end=end)
        batch_index += 1
        if len(prog["failed"]) > before:  # process_batch appended it -> still failing
            still_failed.append([start, end])
        time.sleep(random.uniform(*C.SLEEP_BETWEEN_BATCHES))
    prog["failed"] = still_failed
    save_progress(prog)

    log.info("=== finished: %s/%s rows done, %s failed batch(es). ===",
             prog["next_row"], total, len(still_failed))
    log.info("Results: %s   |   raw answers: %s/   |   log: %s",
             C.OUTPUT_CSV, C.RESPONSES_DIR, C.LOG_FILE)


# --------------------------------------------------------------------- main --

def grant_clipboard(ctx) -> None:
    try:
        ctx.grant_permissions(["clipboard-read", "clipboard-write"],
                              origin="https://aistudio.google.com")
    except Exception:
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="MMV batch automation for AI Studio (no API key).")
    ap.add_argument("--login", action="store_true", help="open the browser just to sign in, then exit")
    ap.add_argument("--self-test", action="store_true", help="check page controls are found, then exit")
    ap.add_argument("--dry-run", action="store_true", help="print batch 1 prompt without a browser")
    ap.add_argument("--fresh", action="store_true", help="discard saved progress and start over")
    ap.add_argument("--batch-size", type=int, default=C.BATCH_SIZE)
    args = ap.parse_args()

    setup_logging()
    C.BATCH_SIZE = args.batch_size

    if args.dry_run:
        template = load_prompt_template()
        fields, rows = read_input_rows()
        print(build_batch_text(template, fields, rows[:C.BATCH_SIZE]))
        print(f"\n---\n{len(rows)} rows -> {(len(rows) + C.BATCH_SIZE - 1) // C.BATCH_SIZE} batches of {C.BATCH_SIZE}")
        return

    if args.fresh:
        load_prompt_template()  # fail fast on prompt placeholder even in --fresh

    with sync_playwright() as p:
        ctx = launch_browser(p)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(15_000)
        try:
            grant_clipboard(ctx)
            if args.login:
                open_prompt_page(page)
                input("When you can see your prompt page fully loaded, press ENTER here to save the login and exit. ")
                return
            if args.self_test:
                open_prompt_page(page)
                self_test(page)
                return
            run_all(page, fresh=args.fresh)
        except KeyboardInterrupt:
            log.info("Stopped by user (Ctrl+C). Progress is saved - just rerun the same command.")
        finally:
            ctx.close()


if __name__ == "__main__":
    main()
