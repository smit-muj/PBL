import cv2

def gate_decision(label, in_zone, mode, is_priority):
    severity = "LOW"
    gate_type = "DETECTION"
    message = f"Detected {label}"
 
    if in_zone and label in {"person", "car", "bicycle", "truck", "bus"}:
        severity = "HIGH"
        gate_type = "ALERT_CANDIDATE"
        message = f"Candidate alert: {label} in danger zone"
    elif is_priority:
        severity = "MEDIUM"
        gate_type = "DETECTION"
        message = f"Priority object: {label}"

    return severity, gate_type, message


def get_direction(cx, frame_w):
    if cx < frame_w / 3:
        return "LEFT"
    elif cx < 2 * frame_w / 3:
        return "CENTER"
    return "RIGHT"


def compute_threat_score(in_zone, is_priority, box_area, frame_area):
    norm_area = 0.0
    if frame_area > 0:
        norm_area = box_area / frame_area

    closeness_boost = min(norm_area * 2.0, 0.2)

    score = 0.0
    if in_zone:
        score += 0.60
    if is_priority:
        score += 0.20
    score += closeness_boost

    score = min(score, 1.0)

    if score >= 0.75:
        level = "HIGH"
    elif score >= 0.45:
        level = "MED"
    else:
        level = "LOW"

    return score, level


def draw_panel(frame, mode, status, fps, det_count, threat_score, threat_text):
    cv2.rectangle(frame, (10, 10), (470, 175), (0, 0, 0), -1)

    cv2.putText(frame, f"MODE: {mode}", (20, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2)

    cv2.putText(frame, f"STATUS: {status}", (20, 80),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

    cv2.putText(frame, f"FPS: {fps:.1f}", (20, 110),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

    cv2.putText(frame, f"DETECTIONS: {det_count}", (20, 140),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

    cv2.putText(frame, f"THREAT: {threat_score:.2f} {threat_text}", (20, 165),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2)


