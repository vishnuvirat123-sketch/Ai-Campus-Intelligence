import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from models import get_db, init_db
from ai_engine import predict_dropout_risk
import random, datetime

random.seed(7)

NAMES = [
    "Aarav Sharma","Ananya Patel","Rohit Kumar","Priya Singh","Vikram Nair",
    "Sneha Reddy","Arjun Mehta","Kavya Iyer","Rahul Gupta","Pooja Verma",
    "Aditya Rao","Meera Krishnan","Kiran Joshi","Divya Pillai","Nikhil Bose",
    "Lakshmi Menon","Saurabh Dubey","Riya Choudhary","Manish Tiwari","Shruti Das",
    "Varun Shetty","Nisha Agarwal","Harish Nambiar","Anjali Saxena","Deepak Pandey",
    "Kritika Malhotra","Suresh Yadav","Tanvi Bhatt","Rajesh Kapoor","Swati Chauhan",
    "Ashwin Kumar","Pallavi Mishra","Sidharth Nair","Geeta Rajan","Pranav Desai",
    "Sunita Goel","Arun Pillai","Madhuri Patil","Vivek Srivastava","Namita Roy",
    "Gaurav Banerjee","Rekha Mohan","Shubham Jain","Aarti Hegde","Mohit Khanna",
    "Sarita Batra","Naveen Reddy","Poonam Singh","Rajiv Mehrotra","Kamala Natarajan"
]
BRANCHES = ["CSE","ECE","ME","CE","EEE","IT","MBA","BBA","BCA","MCA"]
BLOCKS   = ["A","B","C","D"]
FEE_STATUS = ["Paid","Unpaid","Partial"]

def seed():
    init_db()
    conn = get_db()
    c = conn.cursor()

    # ---------- clear existing ----------
    for t in ['students','rooms','energy_readings','mood_logs','alerts','appointments','maintenance_requests', 'users']:
        c.execute(f'DELETE FROM {t}')
    conn.commit()

    # ---------- students ----------
    students = []
    for i, name in enumerate(NAMES):
        yr   = random.randint(1, 4)
        br   = random.choice(BRANCHES)
        blk  = random.choice(BLOCKS)
        room = f"{blk}{random.randint(101,420)}"
        att  = round(random.gauss(72, 18), 1)
        att  = max(20, min(100, att))
        gpa  = round(random.gauss(6.8, 1.6), 2)
        gpa  = max(2.0, min(10.0, gpa))
        act  = round(random.gauss(5, 2.5), 1)
        act  = max(0, min(10, act))
        fee  = random.choice(FEE_STATUS)
        soc  = round(random.gauss(5.5, 2), 1)
        soc  = max(0, min(10, soc))
        fee_paid = (fee == "Paid")
        risk_score, risk_level = predict_dropout_risk(att, gpa, act, fee_paid, soc)
        roll = f"2024{br[:2]}{str(i+1).zfill(3)}"
        email = f"{name.split()[0].lower()}.{name.split()[-1].lower()}@campus.edu"
        phone = f"+91 9{random.randint(100000000,999999999)}"
        c.execute('''INSERT INTO students
            (name,roll_no,year,branch,hostel_room,attendance_pct,gpa,
             activity_score,fee_status,social_score,risk_score,risk_level,email,phone)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (name,roll,yr,br,room,att,gpa,act,fee,soc,risk_score,risk_level,email,phone))
        students.append({'id': i+1, 'name': name, 'room': room, 'block': blk,
                         'risk_score': risk_score, 'risk_level': risk_level})

    conn.commit()

    # ---------- rooms ----------
    room_set = {}
    for s in students:
        room_no = s['room']
        blk = s['block']
        room_set.setdefault(room_no, {'block': blk, 'students': []})['students'].append(s['id'])

    for room_no, info in room_set.items():
        cap = random.randint(2, 3)
        occ = len(info['students'])
        ids = ','.join(map(str, info['students']))
        flr = int(room_no[1:]) // 100 if len(room_no) > 1 else 1
        c.execute('''INSERT INTO rooms (block,room_no,capacity,occupied,student_ids,floor)
                     VALUES (?,?,?,?,?,?)''',
                  (info['block'], room_no, cap, occ, ids, flr))

    # Extra vacant rooms
    for blk in BLOCKS:
        for i in range(5):
            room_no = f"{blk}{random.randint(200,419)}"
            c.execute('''INSERT INTO rooms (block,room_no,capacity,occupied,student_ids,floor)
                         VALUES (?,?,?,?,?,?)''',
                      (blk, room_no, 2, 0, '', random.randint(1,4)))

    conn.commit()

    # ---------- energy readings (last 30 days, hourly by block) ----------
    base_date = datetime.date(2026, 3, 13)
    for days_back in range(29, -1, -1):
        d = base_date - datetime.timedelta(days=days_back)
        date_str = d.isoformat()
        for blk in BLOCKS:
            base_kwh = {'A': 85, 'B': 78, 'C': 92, 'D': 70}[blk]
            for hour in [6, 9, 12, 15, 18, 21]:
                factor = 1.0
                if hour in [6, 21]: factor = 0.6
                elif hour in [9, 15]: factor = 0.9
                elif hour == 18: factor = 1.3
                kwh = round(base_kwh * factor * random.gauss(1, 0.12), 2)
                kwh = max(10, kwh)
                c.execute('''INSERT INTO energy_readings (block,date,units_kwh,hour)
                             VALUES (?,?,?,?)''', (blk, date_str, kwh, hour))

    conn.commit()

    # ---------- mood logs ----------
    moods = [
        ("I'm feeling really stressed about the exams coming up",-2),
        ("Had a great day today, feeling motivated!"           , 2),
        ("Very anxious about my project submission"            ,-2),
        ("Feeling lonely and disconnected from everyone"       ,-2),
        ("Went for a walk, feeling much better now"            , 1),
        ("Overwhelmed with assignments and deadlines"          ,-2),
        ("Happy with my test results!"                         , 2),
        ("Exhausted and unable to focus"                       ,-1),
    ]
    for s in students[:20]:
        text, _ = random.choice(moods)
        c.execute('''INSERT INTO mood_logs (student_id,text) VALUES (?,?)''',
                  (s['id'], text))
    conn.commit()

    # ---------- alerts ----------
    critical = [s for s in students if s['risk_level'] == 'Critical'][:5]
    high     = [s for s in students if s['risk_level'] == 'High'][:5]
    alert_templates = [
        ("Dropout Risk","Student shows high dropout risk indicators","Critical"),
        ("Low Attendance","Attendance below 60% for 3 consecutive weeks","High"),
        ("Mood Distress","Student reported severe stress in mood check-in","High"),
        ("Academic Decline","GPA drop of more than 1 point this semester","Medium"),
        ("Social Isolation","No social activities recorded in 2 weeks","Medium"),
    ]
    for s in (critical + high):
        atype, msg, sev = random.choice(alert_templates)
        c.execute('''INSERT INTO alerts (student_id,student_name,alert_type,message,severity)
                     VALUES (?,?,?,?,?)''',
                  (s['id'], s['name'], atype, msg, sev))
    conn.commit()

    # ---------- appointments ----------
    slots = ["09:00 AM","10:00 AM","11:00 AM","02:00 PM","03:00 PM","04:00 PM"]
    reasons = ["Academic stress","Family issues","Anxiety","Career guidance","General well-being"]
    for s in students[:8]:
        days_fwd = random.randint(1, 7)
        appt_date = (base_date + datetime.timedelta(days=days_fwd)).isoformat()
        c.execute('''INSERT INTO appointments
            (student_id,student_name,date,time_slot,reason,status)
            VALUES (?,?,?,?,?,?)''',
            (s['id'], s['name'], appt_date,
             random.choice(slots), random.choice(reasons),
             random.choice(["Pending","Confirmed","Completed"])))
    conn.commit()

    # ---------- maintenance requests ----------
    issues = ["Leaking tap","Broken fan","No hot water","Faulty switch",
              "WiFi not working","Broken bed","Blocked drain"]
    for i in range(10):
        blk = random.choice(BLOCKS)
        room = f"{blk}{random.randint(101,420)}"
        c.execute('''INSERT INTO maintenance_requests (room_no,block,issue,priority,status)
                     VALUES (?,?,?,?,?)''',
                  (room, blk, random.choice(issues),
                   random.choice(["Normal","High","Urgent"]),
                   random.choice(["Open","In Progress","Resolved"])))
    conn.commit()
    # ---------- users (Staff) ----------
    staff = [
        ('admin@campusiq.edu', 'admin123', 'Admin', 'Institutional Admin'),
        ('counsellor@campusiq.edu', 'priya123', 'Counsellor', 'Dr. Priya Sharma'),
        ('manager@campusiq.edu', 'hostel123', 'Hostel Manager', 'Rajesh Kumar')
    ]
    c.executemany('INSERT INTO users (email,password,role,name) VALUES (?,?,?,?)', staff)
    conn.commit()

    conn.close()
    print(f"✅  Seeded {len(students)} students, {len(room_set)+20} rooms, 30d energy data, alerts, appointments, and staff users")

if __name__ == '__main__':
    seed()
