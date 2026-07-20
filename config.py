# config.py
LOG_FILE = "run.log"
PROMPT_FILE = "prompt.txt"
PROMPT_PLACEHOLDER = "PASTE_YOUR_PROMPT_HERE"
INPUT_CSV = "input.csv"
OUTPUT_CSV = "output.csv"
PROGRESS_FILE = "progress.json"
RESPONSES_DIR = "responses"
PROFILE_DIR = "chrome_profile"

BATCH_SIZE = 20
MAX_BATCH_RETRIES = 3
RETRY_BACKOFF_SECONDS = [10, 30, 60]
SLEEP_BETWEEN_BATCHES = (3, 8)   # seconds, random.uniform range

HEADLESS = False
USE_SYSTEM_CHROME = True
RELOAD_EACH_BATCH = True
NAV_TIMEOUT_MS = 30000

PROMPT_URL = "https://aistudio.google.com/prompts/1NMgg7Wk7k_PSI_up5GduU-bwXrfdjvea"  # your saved prompt URL

WAIT_MODE = "poll"          # "poll" or "fixed"
FIXED_WAIT_SECONDS = 20
MAX_WAIT_SECONDS = 120
STABLE_POLLS = 2

SELECTORS = {
    "prompt_box":  ["textarea", "div[contenteditable='true']"],
    "run_button":  ["button:has-text('Run')"],
    "stop_button": ["button:has-text('Stop')"],
    "response":    ["div.response-text"],   # placeholder — needs real selector
    "copy_button": ["button:has-text('Copy')"],
}