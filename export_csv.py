import sqlite3
import csv

DB_NAME = "smart_stick.db"
CSV_NAME = "event_logs.csv"

conn = sqlite3.connect(DB_NAME)
cur = conn.cursor()

cur.execute("""
SELECT id, timestamp, mode, label, confidence, in_danger_zone, severity, message
FROM events
ORDER BY id DESC
""")

rows = cur.fetchall()
conn.close()

with open(CSV_NAME, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["id", "timestamp", "mode", "label", "confidence", "in_danger_zone", "severity", "message"])
    writer.writerows(rows)

print(f"Exported {len(rows)} rows to {CSV_NAME} ✅")

