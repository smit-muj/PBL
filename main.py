import time
import re
import cv2
import easyocr
from ultralytics import YOLO
import pyttsx3

from config import (
    MODEL_NAME, CONF_THRESH, TEXT_CONF_THRESH,
    OUTDOOR_PRIORITY, INDOOR_PRIORITY, ALERT_PERSIST_FRAMES
)

from db_utils import init_db, log_event, export_logs_to_csv
from feedback import beep, should_log
from vision_utils import (
    gate_decision, get_direction,
    compute_threat_score, draw_panel
)

MODE = "OUTDOOR"
alert_counter = 0
last_alert_label = None


# ------------------- TEXT CLEANING -------------------
def clean_ocr_text(text: str) -> str:
    if not text:
        return ""

    text = text.replace("\n", " ").replace("\r", " ").strip()

    # keep only readable characters
    text = re.sub(r"[^a-zA-Z0-9\s\.\,\:\;\-\(\)\/\+\@]", "", text)

    # collapse multiple spaces
    text = re.sub(r"\s+", " ", text).strip()

    return text


def remove_ui_phrases(text: str) -> str:
    """
    Removes common UI phrases that OCR might capture from screen overlays or UI.
    """
    if not text:
        return ""

    bad_phrases = [
        "TEXT AVAILABLE",
        "TEXT AHEAD",
        "Press T to read",
        "Press T",
        "to read",
        "PATH ZONE",
        "MODE",
        "STATUS",
        "DETECTIONS",
        "THREAT",
        "OCR",
    ]

    cleaned = text
    for p in bad_phrases:
        cleaned = cleaned.replace(p, "")

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


# ------------------- SPEAK -------------------
def speak(text: str):
    """
    Most reliable TTS on Windows: re-init engine each time.
    """
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 175)
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print("⚠️ TTS Error:", e)


# ------------------- OCR MODULE -------------------
def run_ocr_on_box(reader, frame_raw, x1, y1, x2, y2):
    """
    OCR only inside selected bounding box region.
    """
    roi = frame_raw[y1:y2, x1:x2]
    if roi.size == 0:
        return ""

    roi_rgb = cv2.cvtColor(roi, cv2.COLOR_BGR2RGB)
    results = reader.readtext(roi_rgb)

    extracted = []
    for (_, txt, score) in results:
        if score >= 0.30 and txt.strip():
            extracted.append(txt.strip())

    raw_text = " ".join(extracted).strip()

    cleaned = clean_ocr_text(raw_text)
    cleaned = remove_ui_phrases(cleaned)

    return cleaned


def main():
    global MODE, alert_counter, last_alert_label

    init_db()
    model = YOLO(MODEL_NAME)
    reader = easyocr.Reader(['en'], gpu=False)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Webcam not found.")
        return

    print("Running YOLO + OCR + DB + Beeps ✅")
    print("Controls: I=Indoor | O=Outdoor | T=Read Text | S=SOS | E=Export CSV | Q=Quit")

    # OCR memory
    text_active_until = 0.0
    text_source_label = None
    TEXT_MEMORY_SEC = 5.0
    text_candidate_labels = {"book", "cell phone", "laptop", "tv"}

    # One-time beep for text ready
    text_ready_beeped = False

    # OCR cooldown
    last_ocr_time = 0.0
    OCR_COOLDOWN_SEC = 2.0

    # After OCR, keep window active a bit
    OCR_RETRIGGER_GRACE_SEC = 3.0

    last_status = "READY"

    prev_time = time.time()
    fps = 0.0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # ✅ clean copy for OCR (no drawings)
        frame_raw = frame.copy()

        h, w, _ = frame.shape

        # FPS update
        cur_time = time.time()
        dt = cur_time - prev_time
        prev_time = cur_time
        if dt > 0:
            fps = 1.0 / dt

        # Path Zone
        zx1, zy1 = int(w * 0.35), int(h * 0.25)
        zx2, zy2 = int(w * 0.65), int(h * 0.85)

        now = time.time()

        cv2.rectangle(frame, (zx1, zy1), (zx2, zy2), (0, 255, 255), 2)
        cv2.putText(frame, "PATH ZONE", (zx1, zy1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        results = model(frame_raw, verbose=False)[0]

        danger_seen_this_frame = False
        danger_label_this_frame = None

        det_count = 0
        best_threat_score = 0.0
        best_threat_text = "LOW"
        best_threat_label = None
        best_threat_direction = None

        # ✅ best text source bbox storage (phone/book etc.)
        best_text_box = None
        best_text_conf = 0.0

        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < CONF_THRESH:
                continue

            det_count += 1

            cls_id = int(box.cls[0])
            label = model.names[cls_id]

            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            in_zone = (zx1 <= cx <= zx2) and (zy1 <= cy <= zy2)

            is_priority = label in (OUTDOOR_PRIORITY if MODE == "OUTDOOR" else INDOOR_PRIORITY)
            direction = get_direction(cx, w)

            box_area = (x2 - x1) * (y2 - y1)
            frame_area = w * h

            threat_score, threat_level = compute_threat_score(
                in_zone=in_zone,
                is_priority=is_priority,
                box_area=box_area,
                frame_area=frame_area
            )

            if threat_score > best_threat_score:
                best_threat_score = threat_score
                best_threat_text = threat_level
                best_threat_label = label
                best_threat_direction = direction

            # draw detection overlays on DISPLAY frame only
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 0), 2)
            cv2.putText(frame, f"{label} {conf:.2f} {direction}", (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0), 2)

            severity, gate_type, message = gate_decision(label, in_zone, MODE, is_priority)

            if gate_type == "ALERT_CANDIDATE":
                danger_seen_this_frame = True
                danger_label_this_frame = label

            # ✅ text availability trigger (INDOOR)
            if MODE == "INDOOR" and (label in text_candidate_labels) and (conf >= TEXT_CONF_THRESH):
                text_active_until = now + TEXT_MEMORY_SEC
                text_source_label = label
                text_ready_beeped = False

                # store best text bbox (highest conf)
                if conf > best_text_conf:
                    best_text_conf = conf
                    best_text_box = (x1, y1, x2, y2)

            # log medium detections
            if severity == "MEDIUM":
                if label != "person":
                    if should_log(label):
                        log_event(MODE, "DETECTION", label, conf, in_zone, severity, message)
                        print(f"[DB LOGGED] {MODE} | DETECTION | {label} | {severity} | {message}")

        # Alert persistence
        if danger_seen_this_frame:
            if last_alert_label == danger_label_this_frame or last_alert_label is None:
                alert_counter += 1
            else:
                alert_counter = 1
            last_alert_label = danger_label_this_frame
        else:
            alert_counter = 0
            last_alert_label = None

        # ALERT
        if alert_counter >= ALERT_PERSIST_FRAMES:
            if best_threat_direction is None:
                best_threat_direction = "CENTER"

            last_status = f"ALERT: {last_alert_label} {best_threat_direction}"
            cv2.putText(frame, f"ALERT: {last_alert_label} {best_threat_direction}!", (20, h - 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 3)
            beep("ALERT", "alert")

            keyname = f"ALERT_{last_alert_label}"
            if should_log(keyname):
                log_event(
                    MODE, "ALERT", last_alert_label, 1.0, 1, "HIGH",
                    f"ALERT: {last_alert_label} {best_threat_direction} persistent in danger zone"
                )

        # TEXT READY UI + one-time beep
        if now < text_active_until:
            cv2.putText(frame, "TEXT AVAILABLE! Press T to read", (20, 210),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 150, 0), 2)

            if not text_ready_beeped:
                beep("TEXT_READY", "text")
                text_ready_beeped = True

            last_status = f"TEXT READY ({text_source_label})"
        else:
            text_ready_beeped = False

        threat_line = best_threat_text
        if best_threat_label is not None and best_threat_direction is not None:
            threat_line = f"{best_threat_text} ({best_threat_label} {best_threat_direction})"

        draw_panel(frame, MODE, last_status, fps, det_count, best_threat_score, threat_line)

        cv2.imshow("Smart Stick (OCR DEMO)", frame)
        cv2.setWindowProperty("Smart Stick (OCR DEMO)", cv2.WND_PROP_TOPMOST, 1)
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break

        elif key == ord("i"):
            MODE = "INDOOR"
            last_status = "MODE: INDOOR"
            beep("MODE", "mode")

        elif key == ord("o"):
            MODE = "OUTDOOR"
            last_status = "MODE: OUTDOOR"
            beep("MODE", "mode")

        elif key == ord("s"):
            last_status = "SOS TRIGGERED"
            log_event(MODE, "SOS", "SOS_BUTTON", 1.0, 0, "CRITICAL", "SOS activated by user")
            beep("SOS", "sos")

        elif key == ord("e"):
            last_status = "EXPORTED CSV"
            export_logs_to_csv()
            beep("EXPORT", "mode")

        elif key == ord("t"):

            # No text available
            if time.time() > text_active_until:
                last_status = "NO TEXT AVAILABLE"
                beep("NO_TEXT", "error")
                print("❌ T pressed but no text available")
                continue

            # Cooldown
            if time.time() - last_ocr_time < OCR_COOLDOWN_SEC:
                last_status = "OCR COOLING DOWN"
                beep("OCR_WAIT", "wait")
                print("⏳ OCR cooling down...")
                continue

            last_ocr_time = time.time()

            last_status = "OCR RUNNING"
            beep("OCR", "ocr")

            log_event(
                MODE,
                "OCR_TRIGGER",
                text_source_label or "TEXT",
                1.0,
                1,
                "MEDIUM",
                "OCR triggered by user"
            )
            print("[DB LOGGED] OCR_TRIGGER ✅")

            # ✅ OCR on best text source bbox if found, else fallback to path zone
            if best_text_box is not None:
                bx1, by1, bx2, by2 = best_text_box
                ocr_text = run_ocr_on_box(reader, frame_raw, bx1, by1, bx2, by2)
            else:
                ocr_text = run_ocr_on_box(reader, frame_raw, zx1, zy1, zx2, zy2)

            # final cleanup
            ocr_text = clean_ocr_text(ocr_text)
            ocr_text = remove_ui_phrases(ocr_text)

            if ocr_text == "" or len(ocr_text) < 4:
                ocr_text = "No readable text found"

            print("OCR RESULT (final):", ocr_text)

            # Speak aloud
            speak(ocr_text)

            # Log result
            log_event(
                MODE,
                "OCR_RESULT",
                text_source_label or "TEXT",
                1.0,
                1,
                "MEDIUM",
                f"OCR: {ocr_text}"
            )
            print("[DB LOGGED] OCR_RESULT ✅")

            # Keep active to allow re-trigger
            text_active_until = time.time() + OCR_RETRIGGER_GRACE_SEC
            last_status = "OCR DONE"

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()


    
