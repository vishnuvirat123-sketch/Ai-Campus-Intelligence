import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'campus.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_no TEXT UNIQUE NOT NULL,
            year INTEGER,
            branch TEXT,
            hostel_room TEXT,
            attendance_pct REAL DEFAULT 75.0,
            gpa REAL DEFAULT 7.0,
            activity_score REAL DEFAULT 5.0,
            fee_status TEXT DEFAULT 'Paid',
            social_score REAL DEFAULT 5.0,
            risk_score REAL DEFAULT 0.0,
            risk_level TEXT DEFAULT 'Low',
            email TEXT,
            phone TEXT,
            password TEXT DEFAULT 'student123'
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            name TEXT
        );

        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            block TEXT NOT NULL,
            room_no TEXT NOT NULL,
            capacity INTEGER DEFAULT 2,
            occupied INTEGER DEFAULT 0,
            student_ids TEXT DEFAULT '',
            floor INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS energy_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            block TEXT NOT NULL,
            date TEXT NOT NULL,
            units_kwh REAL NOT NULL,
            hour INTEGER DEFAULT 12
        );

        CREATE TABLE IF NOT EXISTS mood_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            text TEXT,
            sentiment_score REAL DEFAULT 0.0,
            sentiment_label TEXT DEFAULT 'Neutral',
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            student_name TEXT,
            alert_type TEXT,
            message TEXT,
            severity TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            student_name TEXT,
            counsellor TEXT DEFAULT 'Dr. Priya Sharma',
            date TEXT,
            time_slot TEXT,
            reason TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS maintenance_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_no TEXT,
            block TEXT,
            issue TEXT,
            priority TEXT DEFAULT 'Normal',
            status TEXT DEFAULT 'Open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    ''')
    conn.commit()
    conn.close()
