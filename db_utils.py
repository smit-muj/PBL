import sqlite3
import csv
from datetime import datetime
from config import DB_NAME

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        mode TEXT NOT NULL,
        event_type TEXT NOT NULL,
        label TEXT NOT NULL,
        confidence REAL NOT NULL,
        in_danger_zone INTEGER NOT NULL,
        severity TEXT NOT NULL,
        message TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


def log_event(mode, event_type, label, conf, in_zone, severity, message):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO events (timestamp, mode, event_type, label, confidence, in_danger_zone, severity, message)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().isoformat(timespec="seconds"),
        mode,
        event_type,
        label,
        float(conf),
        1 if in_zone else 0,
        severity,
        message
    ))

    conn.commit()
    conn.close()


def export_logs_to_csv(limit=200, filename="demo_export.csv"):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute(f"""
    SELECT id, timestamp, mode, event_type, label, confidence, in_danger_zone, severity, message
    FROM events
    ORDER BY id DESC
    LIMIT {limit}
    """)

    rows = cur.fetchall()
    conn.close()

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id", "timestamp", "mode", "event_type", "label",
            "confidence", "in_danger_zone", "severity", "message"
        ])
        writer.writerows(rows)

    print(f"✅ Exported {len(rows)} logs to {filename}")


