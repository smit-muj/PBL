import sqlite3
from config import DB_NAME

def view_logs(limit=50):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        SELECT id, timestamp, mode, event_type, label, confidence,
               in_danger_zone, severity, message
        FROM events
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))

    rows = cur.fetchall()
    conn.close()

    print("\n===== LAST LOGS =====\n")
    for r in rows:
        print(f"ID: {r[0]}")
        print(f"TIME: {r[1]}")
        print(f"MODE: {r[2]}")
        print(f"TYPE: {r[3]}")
        print(f"LABEL: {r[4]}")
        print(f"CONF: {r[5]}")
        print(f"IN_ZONE: {r[6]}")
        print(f"SEVERITY: {r[7]}")
        print(f"MESSAGE: {r[8]}")
        print("-" * 40)

if __name__ == "__main__":
    view_logs(limit=50)

