import time
import winsound
from config import LOG_COOLDOWN_SEC, PERSON_LOG_COOLDOWN_SEC, BEEP_COOLDOWN_SEC

last_logged = {}
last_beep = {}


def should_log(key_name):
    now = time.time()

    cooldown = LOG_COOLDOWN_SEC
    if key_name == "person":
        cooldown = PERSON_LOG_COOLDOWN_SEC

    if key_name not in last_logged:
        last_logged[key_name] = now
        return True

    if now - last_logged[key_name] >= cooldown:
        last_logged[key_name] = now
        return True

    return False


def beep(key, pattern="short"):
    now = time.time()

    # prevent beep spam
    if key in last_beep and (now - last_beep[key] < BEEP_COOLDOWN_SEC):
        return
    last_beep[key] = now

    def b(freq, dur):
        winsound.Beep(freq, dur) 

    if pattern == "mode":
        b(900, 250)

    elif pattern == "text":  # text available beep (unique)
        b(750, 180)
        time.sleep(0.08)
        b(1050, 180)

    elif pattern == "ocr":  # OCR starting beep
        b(1300, 130)

    elif pattern == "wait":  # cooldown/wait beep
        b(600, 120)
        time.sleep(0.05)
        b(600, 120)

    elif pattern == "alert":
        b(1600, 120)
        time.sleep(0.05)
        b(1600, 120)
        time.sleep(0.05)
        b(1600, 120)

    elif pattern == "sos":
        b(500, 600)
        time.sleep(0.15)
        b(500, 600)

    elif pattern == "error":
        b(400, 160)

    else:
        b(900, 120)
