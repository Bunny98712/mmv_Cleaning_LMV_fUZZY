import time as s
s = s.strftime("%H:%M:%S")
t = t.strftime("%Y:%m:%d")
print(s)
print(t)
if s >= "12:00:00" and s <= "18:00:00":
    print("good afternoon sir the time is:-",s)
elif s>= "18:00:00" and s <= "23:59:59":
    print("good evening sir the time is:-",s)
elif s>= "00:00:00" and s <= "11:59:59":
    print("good morning sir the time is:-",s)
print("have a nice day")    