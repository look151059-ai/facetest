import sqlite3
import json
from datetime import datetime
from config import Config


def get_db():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    try:
        conn = get_db()
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS detection_logs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   TEXT    DEFAULT (datetime('now','localtime')),
                source      TEXT,
                faces_count INTEGER DEFAULT 0,
                all_adults  INTEGER DEFAULT 0,
                result_json TEXT
            );

            CREATE TABLE IF NOT EXISTS face_records (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                detection_id INTEGER REFERENCES detection_logs(id),
                timestamp    TEXT    DEFAULT (datetime('now','localtime')),
                estimated_age REAL,
                age_range    TEXT,
                is_adult     INTEGER DEFAULT 0,
                face_encoding TEXT,
                known_identity TEXT
            );
        ''')
        conn.commit()
        conn.close()
    except sqlite3.Error:
        pass


def log_detection(source, faces_count, all_adults, result_json):
    try:
        conn = get_db()
        cur = conn.execute(
            'INSERT INTO detection_logs (source, faces_count, all_adults, result_json) VALUES (?,?,?,?)',
            (source, faces_count, int(all_adults), result_json)
        )
        detection_id = cur.lastrowid
        conn.commit()
        conn.close()
        return detection_id
    except sqlite3.Error:
        return None


def log_face(detection_id, estimated_age, age_range, is_adult, encoding_json, identity=None):
    try:
        conn = get_db()
        conn.execute(
            '''INSERT INTO face_records
               (detection_id, estimated_age, age_range, is_adult, face_encoding, known_identity)
               VALUES (?,?,?,?,?,?)''',
            (detection_id, estimated_age, age_range, int(is_adult), encoding_json, identity)
        )
        conn.commit()
        conn.close()
    except sqlite3.Error:
        pass


def get_recent_logs(limit=30):
    try:
        conn = get_db()
        rows = conn.execute(
            'SELECT * FROM detection_logs ORDER BY timestamp DESC LIMIT ?', (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def get_stats():
    try:
        conn = get_db()
        total = conn.execute('SELECT COUNT(*) FROM detection_logs').fetchone()[0]
        adults = conn.execute('SELECT COUNT(*) FROM face_records WHERE is_adult=1').fetchone()[0]
        minors = conn.execute('SELECT COUNT(*) FROM face_records WHERE is_adult=0').fetchone()[0]
        avg_age = conn.execute('SELECT AVG(estimated_age) FROM face_records').fetchone()[0]
        conn.close()
        return {
            'total_detections': total,
            'adult_faces': adults,
            'minor_faces': minors,
            'avg_estimated_age': round(avg_age or 0, 1),
        }
    except sqlite3.Error:
        return {
            'total_detections': 0,
            'adult_faces': 0,
            'minor_faces': 0,
            'avg_estimated_age': 0,
        }


def search_known_face(encoding, threshold=0.6):
    """Return identity name if a matching face encoding exists in DB."""
    import numpy as np
    try:
        conn = get_db()
        rows = conn.execute(
            'SELECT known_identity, face_encoding FROM face_records WHERE known_identity IS NOT NULL'
        ).fetchall()
        conn.close()
    except sqlite3.Error:
        return None

    query = np.array(encoding)
    for row in rows:
        try:
            stored = np.array(json.loads(row['face_encoding']))
            dist = np.linalg.norm(query - stored)
            if dist < threshold:
                return row['known_identity']
        except Exception:
            continue
    return None
