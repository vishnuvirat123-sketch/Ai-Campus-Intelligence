import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, request, jsonify
from flask_cors import CORS
from models import get_db, init_db
from ai_engine import predict_dropout_risk, analyze_sentiment, detect_energy_anomalies, chatbot_respond
import json, datetime

app = Flask(__name__)
CORS(app)

# ── initialise DB on first run ──────────────────────────────────────────────
init_db()

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def row_to_dict(row):
    return dict(row) if row else None

def rows_to_list(rows):
    return [dict(r) for r in rows]

# ─────────────────────────────────────────────────────────────────────────────
# AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = data.get('username') # roll_no for students, email for staff
    password = data.get('password')
    
    conn = get_db()
    
    # Try Staff first
    user = row_to_dict(conn.execute('SELECT * FROM users WHERE email=? AND password=?', (username, password)).fetchone())
    if user:
        conn.close()
        return jsonify({
            'success': True,
            'user': {
                'id': user['id'],
                'name': user['name'],
                'role': user['role'],
                'email': user['email']
            }
        })
    
    # Try Student
    student = row_to_dict(conn.execute('SELECT * FROM students WHERE roll_no=? AND password=?', (username, password)).fetchone())
    if student:
        conn.close()
        return jsonify({
            'success': True,
            'user': {
                'id': student['id'],
                'name': student['name'],
                'role': 'Student',
                'roll_no': student['roll_no']
            }
        })
    
    conn.close()
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/me', methods=['GET'])
def get_me():
    # In a real app, this would use tokens. For the demo, we trust the client's role header or query param.
    role = request.args.get('role')
    uid = request.args.get('id')
    
    conn = get_db()
    if role == 'Student':
        user = row_to_dict(conn.execute('SELECT * FROM students WHERE id=?', (uid,)).fetchone())
    else:
        user = row_to_dict(conn.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone())
    conn.close()
    
    if user:
        return jsonify(row_to_dict(user))
    return jsonify({'error': 'Not logged in'}), 401

# ─────────────────────────────────────────────────────────────────────────────
# STUDENTS
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/students', methods=['GET'])
def get_students():
    conn = get_db()
    students = rows_to_list(conn.execute('SELECT * FROM students ORDER BY risk_score DESC').fetchall())
    conn.close()
    return jsonify(students)

@app.route('/api/students/<int:sid>', methods=['GET'])
def get_student(sid):
    conn = get_db()
    s = row_to_dict(conn.execute('SELECT * FROM students WHERE id=?', (sid,)).fetchone())
    moods = rows_to_list(conn.execute(
        'SELECT * FROM mood_logs WHERE student_id=? ORDER BY timestamp DESC LIMIT 5', (sid,)).fetchall())
    appts = rows_to_list(conn.execute(
        'SELECT * FROM appointments WHERE student_id=? ORDER BY date DESC LIMIT 5', (sid,)).fetchall())
    conn.close()
    if not s:
        return jsonify({'error': 'Student not found'}), 404
    s['mood_logs'] = moods
    s['appointments'] = appts
    return jsonify(s)

# ─────────────────────────────────────────────────────────────────────────────
# RISK SCORES  (re-compute live from AI engine)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/risk-scores', methods=['GET'])
def get_risk_scores():
    conn = get_db()
    students = rows_to_list(conn.execute('SELECT * FROM students').fetchall())
    conn.close()
    result = []
    for s in students:
        score, level = predict_dropout_risk(
            s['attendance_pct'], s['gpa'], s['activity_score'],
            s['fee_status'] == 'Paid', s['social_score'])
        result.append({
            'id': s['id'], 'name': s['name'], 'roll_no': s['roll_no'],
            'branch': s['branch'], 'year': s['year'],
            'risk_score': score, 'risk_level': level,
            'attendance_pct': s['attendance_pct'], 'gpa': s['gpa'],
            'hostel_room': s['hostel_room']
        })
    # sort descending risk
    result.sort(key=lambda x: x['risk_score'], reverse=True)
    return jsonify(result)

# ─────────────────────────────────────────────────────────────────────────────
# ENERGY
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/energy', methods=['GET'])
def get_energy():
    conn = get_db()
    rows = rows_to_list(conn.execute(
        'SELECT block, date, SUM(units_kwh) as total FROM energy_readings '
        'GROUP BY block, date ORDER BY date ASC').fetchall())
    conn.close()

    # per-block daily time-series
    blocks = {}
    for r in rows:
        b = r['block']
        blocks.setdefault(b, {'dates': [], 'values': [], 'anomalies': []})
        blocks[b]['dates'].append(r['date'])
        blocks[b]['values'].append(round(r['total'], 2))

    for b, data in blocks.items():
        data['anomalies'] = detect_energy_anomalies(data['values'])
        data['total_today'] = data['values'][-1] if data['values'] else 0
        data['avg']  = round(sum(data['values']) / len(data['values']), 2) if data['values'] else 0

    return jsonify(blocks)

# ─────────────────────────────────────────────────────────────────────────────
# ROOMS
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/rooms', methods=['GET'])
def get_rooms():
    conn = get_db()
    rooms = rows_to_list(conn.execute('SELECT * FROM rooms ORDER BY block, room_no').fetchall())
    conn.close()
    for r in rooms:
        r['occupancy_pct'] = round(r['occupied'] / r['capacity'] * 100) if r['capacity'] else 0
        r['status'] = 'Full' if r['occupied'] >= r['capacity'] else ('Partial' if r['occupied'] > 0 else 'Vacant')
    return jsonify(rooms)

@app.route('/api/rooms/allocate', methods=['POST'])
def allocate_room():
    data   = request.json or {}
    sid    = data.get('student_id')
    room_no= data.get('room_no')
    conn   = get_db()
    room   = row_to_dict(conn.execute('SELECT * FROM rooms WHERE room_no=?', (room_no,)).fetchone())
    if not room:
        conn.close()
        return jsonify({'error': 'Room not found'}), 404
    if room['occupied'] >= room['capacity']:
        conn.close()
        return jsonify({'error': 'Room is full'}), 400
    ids = [x for x in room['student_ids'].split(',') if x]
    ids.append(str(sid))
    conn.execute('UPDATE rooms SET occupied=?, student_ids=? WHERE room_no=?',
                 (room['occupied']+1, ','.join(ids), room_no))
    conn.execute('UPDATE students SET hostel_room=? WHERE id=?', (room_no, sid))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'room': room_no})

# ─────────────────────────────────────────────────────────────────────────────
# ALERTS
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    conn = get_db()
    alerts = rows_to_list(conn.execute(
        "SELECT * FROM alerts ORDER BY CASE severity WHEN 'Critical' THEN 1 "
        "WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, created_at DESC").fetchall())
    conn.close()
    return jsonify(alerts)

@app.route('/api/alerts/<int:aid>/resolve', methods=['POST'])
def resolve_alert(aid):
    conn = get_db()
    conn.execute("UPDATE alerts SET status='Resolved' WHERE id=?", (aid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ─────────────────────────────────────────────────────────────────────────────
# MOOD / SENTIMENT
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/mood', methods=['POST'])
def log_mood():
    data  = request.json or {}
    sid   = data.get('student_id', 0)
    text  = data.get('text', '')
    score, label, crisis = analyze_sentiment(text)

    conn = get_db()
    conn.execute('INSERT INTO mood_logs (student_id,text,sentiment_score,sentiment_label) VALUES (?,?,?,?)',
                 (sid, text, score, label))

    if crisis:
        s = row_to_dict(conn.execute('SELECT name FROM students WHERE id=?', (sid,)).fetchone())
        name = s['name'] if s else 'Anonymous'
        conn.execute('''INSERT INTO alerts (student_id,student_name,alert_type,message,severity)
                        VALUES (?,?,?,?,?)''',
                     (sid, name, 'Crisis Detected',
                      f'Student expressed distress in mood check-in: "{text[:80]}..."', 'Critical'))
    conn.commit()
    conn.close()
    return jsonify({'score': score, 'label': label, 'crisis': crisis})

# ─────────────────────────────────────────────────────────────────────────────
# CHATBOT
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/chat', methods=['POST'])
def chat():
    data    = request.json or {}
    message = data.get('message', '')
    if not message.strip():
        return jsonify({'reply': 'Please type something — I\'m here to listen.', 'crisis': False})
    reply, crisis = chatbot_respond(message)
    return jsonify({'reply': reply, 'crisis': crisis})

# ─────────────────────────────────────────────────────────────────────────────
# APPOINTMENTS
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/appointments', methods=['GET'])
def get_appointments():
    conn = get_db()
    appts = rows_to_list(conn.execute(
        'SELECT * FROM appointments ORDER BY date ASC').fetchall())
    conn.close()
    return jsonify(appts)

@app.route('/api/appointments', methods=['POST'])
def book_appointment():
    data = request.json or {}
    conn = get_db()
    conn.execute('''INSERT INTO appointments
        (student_id,student_name,date,time_slot,reason,status)
        VALUES (?,?,?,?,?,?)''',
        (data.get('student_id', 0), data.get('student_name', 'Anonymous'),
         data.get('date'), data.get('time_slot'), data.get('reason','General'),
         'Pending'))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Appointment booked successfully'})

@app.route('/api/appointments/<int:aid>', methods=['PATCH'])
def update_appointment(aid):
    data = request.json or {}
    conn = get_db()
    conn.execute('UPDATE appointments SET status=? WHERE id=?',
                 (data.get('status','Confirmed'), aid))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ─────────────────────────────────────────────────────────────────────────────
# MAINTENANCE
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/maintenance', methods=['GET'])
def get_maintenance():
    conn = get_db()
    reqs = rows_to_list(conn.execute(
        'SELECT * FROM maintenance_requests ORDER BY created_at DESC').fetchall())
    conn.close()
    return jsonify(reqs)

@app.route('/api/maintenance', methods=['POST'])
def add_maintenance():
    data = request.json or {}
    conn = get_db()
    conn.execute('''INSERT INTO maintenance_requests (room_no,block,issue,priority)
                    VALUES (?,?,?,?)''',
                 (data.get('room_no',''), data.get('block','A'),
                  data.get('issue',''), data.get('priority','Normal')))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD STATS (admin overview)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/dashboard-stats', methods=['GET'])
def dashboard_stats():
    conn = get_db()
    total_students = conn.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    critical       = conn.execute("SELECT COUNT(*) FROM students WHERE risk_level='Critical'").fetchone()[0]
    high           = conn.execute("SELECT COUNT(*) FROM students WHERE risk_level='High'").fetchone()[0]
    medium         = conn.execute("SELECT COUNT(*) FROM students WHERE risk_level='Medium'").fetchone()[0]
    low_risk       = conn.execute("SELECT COUNT(*) FROM students WHERE risk_level='Low'").fetchone()[0]
    avg_att        = conn.execute('SELECT AVG(attendance_pct) FROM students').fetchone()[0]
    avg_gpa        = conn.execute('SELECT AVG(gpa) FROM students').fetchone()[0]
    open_alerts    = conn.execute("SELECT COUNT(*) FROM alerts WHERE status='Open'").fetchone()[0]
    total_rooms    = conn.execute('SELECT COUNT(*) FROM rooms').fetchone()[0]
    occupied_rooms = conn.execute('SELECT COUNT(*) FROM rooms WHERE occupied>0').fetchone()[0]
    pending_appts  = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Pending'").fetchone()[0]

    # branch-wise distribution
    branch_data = rows_to_list(conn.execute(
        'SELECT branch, COUNT(*) as count, AVG(risk_score) as avg_risk FROM students GROUP BY branch').fetchall())

    # year-wise
    year_data = rows_to_list(conn.execute(
        'SELECT year, COUNT(*) as count FROM students GROUP BY year ORDER BY year').fetchall())

    conn.close()
    return jsonify({
        'total_students': total_students,
        'risk_distribution': {
            'critical': critical, 'high': high, 'medium': medium, 'low': low_risk
        },
        'avg_attendance': round(avg_att or 0, 1),
        'avg_gpa': round(avg_gpa or 0, 2),
        'open_alerts': open_alerts,
        'room_stats': {'total': total_rooms, 'occupied': occupied_rooms,
                       'vacant': total_rooms - occupied_rooms},
        'pending_appointments': pending_appts,
        'branch_data': branch_data,
        'year_data': year_data
    })

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print("🚀  Campus Intelligence API running at http://localhost:5000")
    app.run(debug=True, port=5000)
