DB_NAME = "smart_stick.db"
MODEL_NAME = "yolov8n.pt"

CONF_THRESH = 0.60
TEXT_CONF_THRESH = 0.70

OUTDOOR_PRIORITY = {"person", "bicycle", "car", "motorcycle", "bus", "truck"}
INDOOR_PRIORITY = {"person", "chair", "couch", "bottle", "laptop"}

LOG_COOLDOWN_SEC = 3.0
PERSON_LOG_COOLDOWN_SEC = 10.0

BEEP_COOLDOWN_SEC = 1.5

ALERT_PERSIST_FRAMES = 3