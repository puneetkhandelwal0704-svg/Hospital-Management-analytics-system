"""
Hospital Management System — Database Layer
Creates SQLite schema and seeds realistic synthetic data
"""

import os
import sqlite3
import random
from datetime import datetime, timedelta
from faker import Faker

fake = Faker("en_IN")
random.seed(42)
Faker.seed(42)

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(ROOT_DIR, "data", "hospital.db")
FACT_CSV_PATH = os.path.join(ROOT_DIR, "fact_admissions.csv")
DATA_FACT_CSV_PATH = os.path.join(ROOT_DIR, "data", "fact_admissions.csv")


def get_fact_csv_path():
    return FACT_CSV_PATH if os.path.exists(FACT_CSV_PATH) else DATA_FACT_CSV_PATH


def has_fact_csv():
    return os.path.exists(get_fact_csv_path())

# ─── Schema ───────────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    head_doctor TEXT,
    capacity    INTEGER,
    floor       INTEGER
);

CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    specialization  TEXT,
    department_id   INTEGER,
    experience_yrs  INTEGER,
    rating          REAL,
    salary          REAL,
    FOREIGN KEY(department_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    age             INTEGER,
    gender          TEXT,
    blood_type      TEXT,
    contact         TEXT,
    address         TEXT,
    registered_on   TEXT
);

CREATE TABLE IF NOT EXISTS admissions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER,
    doctor_id       INTEGER,
    department_id   INTEGER,
    admit_date      TEXT,
    discharge_date  TEXT,
    diagnosis       TEXT,
    severity        TEXT,
    bed_number      INTEGER,
    FOREIGN KEY(patient_id) REFERENCES patients(id),
    FOREIGN KEY(doctor_id)  REFERENCES doctors(id),
    FOREIGN KEY(department_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS billing (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_id    INTEGER,
    patient_id      INTEGER,
    room_charges    REAL,
    medicine_charges REAL,
    surgery_charges REAL,
    lab_charges     REAL,
    total_amount    REAL,
    paid_amount     REAL,
    payment_mode    TEXT,
    bill_date       TEXT,
    status          TEXT,
    FOREIGN KEY(admission_id) REFERENCES admissions(id),
    FOREIGN KEY(patient_id)   REFERENCES patients(id)
);

CREATE TABLE IF NOT EXISTS inventory (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name       TEXT,
    category        TEXT,
    quantity        INTEGER,
    unit_price      REAL,
    reorder_level   INTEGER,
    supplier        TEXT,
    last_updated    TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER,
    doctor_id       INTEGER,
    appt_date       TEXT,
    time_slot       TEXT,
    status          TEXT,
    notes           TEXT,
    FOREIGN KEY(patient_id) REFERENCES patients(id),
    FOREIGN KEY(doctor_id)  REFERENCES doctors(id)
);

CREATE TABLE IF NOT EXISTS lab_tests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER,
    test_name       TEXT,
    result          TEXT,
    test_date       TEXT,
    cost            REAL,
    status          TEXT,
    FOREIGN KEY(patient_id) REFERENCES patients(id)
);
"""

# ─── Seed Data ────────────────────────────────────────────────────────────────

DEPARTMENTS = [
    ("Cardiology",       "Dr. Rajesh Sharma",   40, 3),
    ("Neurology",        "Dr. Priya Mehta",     30, 4),
    ("Orthopedics",      "Dr. Anil Kapoor",     35, 2),
    ("Pediatrics",       "Dr. Sunita Rao",      50, 1),
    ("Oncology",         "Dr. Vikram Singh",    25, 5),
    ("Emergency",        "Dr. Meera Iyer",      60, 0),
    ("Dermatology",      "Dr. Kavya Nair",      20, 2),
    ("Gynecology",       "Dr. Rekha Patel",     35, 3),
    ("Psychiatry",       "Dr. Arjun Bose",      20, 4),
    ("General Medicine", "Dr. Suresh Kumar",    80, 1),
]

SPECIALIZATIONS = [
    "Cardiologist","Neurologist","Orthopedic Surgeon","Pediatrician",
    "Oncologist","Emergency Physician","Dermatologist","Gynecologist",
    "Psychiatrist","General Physician","Radiologist","Anesthesiologist"
]

DIAGNOSES = [
    "Hypertension","Diabetes Mellitus","Cardiac Arrest","Fracture",
    "Appendicitis","Pneumonia","Dengue Fever","Typhoid","Malaria",
    "COVID-19","Brain Tumor","Kidney Stones","Anemia","Arthritis",
    "Asthma","Migraine","Gastritis","Appendectomy","Hernia","Cataract"
]

SEVERITIES   = ["Low","Moderate","High","Critical"]
BLOOD_TYPES  = ["A+","A-","B+","B-","AB+","AB-","O+","O-"]
PAY_MODES    = ["Cash","Card","UPI","Insurance","NEFT"]
BILL_STATUS  = ["Paid","Pending","Partial"]
TIME_SLOTS   = ["09:00","10:00","11:00","14:00","15:00","16:00","17:00"]
APPT_STATUS  = ["Completed","Scheduled","Cancelled","No-Show"]

INV_ITEMS = [
    ("Paracetamol 500mg","Medicine",500,2.5,100),
    ("Amoxicillin 250mg","Medicine",300,8.0,80),
    ("Surgical Gloves","Supplies",1000,15.0,200),
    ("Syringes 5ml","Supplies",2000,3.0,500),
    ("IV Drip Set","Equipment",150,45.0,30),
    ("BP Monitor","Equipment",20,2500.0,5),
    ("Oxygen Cylinder","Equipment",10,3500.0,3),
    ("Bandages","Supplies",800,5.0,200),
    ("Antiseptic Solution","Medicine",200,35.0,50),
    ("Stethoscope","Equipment",15,800.0,3),
    ("Glucometer","Equipment",25,1200.0,5),
    ("Morphine 10mg","Medicine",100,120.0,20),
    ("Insulin Pen","Medicine",250,180.0,60),
    ("Thermometer","Equipment",40,250.0,10),
    ("Gauze Rolls","Supplies",600,12.0,150),
]

LAB_TESTS_LIST = [
    ("CBC","Blood",350),("Blood Sugar Fasting","Blood",120),
    ("Lipid Profile","Blood",450),("Thyroid Profile","Blood",650),
    ("Urine R/M","Urine",80),("ECG","Cardiac",200),
    ("X-Ray Chest","Radiology",400),("MRI Brain","Radiology",4500),
    ("CT Scan Abdomen","Radiology",3500),("Liver Function Test","Blood",600),
    ("Kidney Function Test","Blood",550),("COVID-19 RTPCR","Swab",900),
]


def seed(conn):
    cur = conn.cursor()

    # Departments
    cur.executemany(
        "INSERT INTO departments(name,head_doctor,capacity,floor) VALUES(?,?,?,?)",
        DEPARTMENTS
    )

    # Doctors (4–6 per dept)
    for dept_id in range(1, len(DEPARTMENTS) + 1):
        for _ in range(random.randint(4, 6)):
            cur.execute(
                "INSERT INTO doctors(name,specialization,department_id,experience_yrs,rating,salary)"
                " VALUES(?,?,?,?,?,?)",
                (
                    fake.name(),
                    random.choice(SPECIALIZATIONS),
                    dept_id,
                    random.randint(2, 25),
                    round(random.uniform(3.5, 5.0), 1),
                    round(random.uniform(80000, 250000), 2),
                )
            )

    # Patients (500)
    for _ in range(500):
        reg = fake.date_between(start_date="-2y", end_date="today")
        cur.execute(
            "INSERT INTO patients(name,age,gender,blood_type,contact,address,registered_on)"
            " VALUES(?,?,?,?,?,?,?)",
            (
                fake.name(),
                random.randint(1, 85),
                random.choice(["Male","Female","Other"]),
                random.choice(BLOOD_TYPES),
                fake.phone_number(),
                fake.address().replace("\n", ", "),
                str(reg),
            )
        )

    # Admissions (800)
    for _ in range(800):
        admit = fake.date_between(start_date="-1y", end_date="today")
        stay  = random.randint(1, 15)
        disch = admit + timedelta(days=stay)
        cur.execute(
            "INSERT INTO admissions(patient_id,doctor_id,department_id,admit_date,discharge_date,"
            "diagnosis,severity,bed_number) VALUES(?,?,?,?,?,?,?,?)",
            (
                random.randint(1, 500),
                random.randint(1, 50),
                random.randint(1, 10),
                str(admit),
                str(disch) if disch <= datetime.today().date() else None,
                random.choice(DIAGNOSES),
                random.choice(SEVERITIES),
                random.randint(1, 60),
            )
        )

    # Billing (800)
    for adm_id in range(1, 801):
        room   = round(random.uniform(1500, 8000), 2)
        meds   = round(random.uniform(500, 5000),  2)
        surg   = round(random.uniform(0, 50000),   2)
        lab    = round(random.uniform(200, 8000),  2)
        total  = room + meds + surg + lab
        paid   = round(total * random.uniform(0.3, 1.0), 2)
        status = "Paid" if paid >= total else ("Partial" if paid > 0 else "Pending")
        cur.execute(
            "INSERT INTO billing(admission_id,patient_id,room_charges,medicine_charges,"
            "surgery_charges,lab_charges,total_amount,paid_amount,payment_mode,bill_date,status)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                adm_id,
                random.randint(1, 500),
                room, meds, surg, lab, total, paid,
                random.choice(PAY_MODES),
                str(fake.date_between(start_date="-1y", end_date="today")),
                status,
            )
        )

    # Inventory
    for item in INV_ITEMS:
        cur.execute(
            "INSERT INTO inventory(item_name,category,quantity,unit_price,reorder_level,supplier,last_updated)"
            " VALUES(?,?,?,?,?,?,?)",
            (*item, fake.company(), str(datetime.today().date()))
        )

    # Appointments (600)
    for _ in range(600):
        cur.execute(
            "INSERT INTO appointments(patient_id,doctor_id,appt_date,time_slot,status,notes)"
            " VALUES(?,?,?,?,?,?)",
            (
                random.randint(1, 500),
                random.randint(1, 50),
                str(fake.date_between(start_date="-6m", end_date="+1m")),
                random.choice(TIME_SLOTS),
                random.choice(APPT_STATUS),
                fake.sentence(nb_words=6),
            )
        )

    # Lab Tests (1000)
    for _ in range(1000):
        t = random.choice(LAB_TESTS_LIST)
        cur.execute(
            "INSERT INTO lab_tests(patient_id,test_name,result,test_date,cost,status)"
            " VALUES(?,?,?,?,?,?)",
            (
                random.randint(1, 500),
                t[0], t[1],
                str(fake.date_between(start_date="-1y", end_date="today")),
                t[2],
                random.choice(["Completed","Pending"]),
            )
        )

    conn.commit()
    print("✅  Database seeded successfully.")


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    cur = conn.execute("SELECT COUNT(*) FROM patients")
    if cur.fetchone()[0] == 0:
        seed(conn)
    else:
        print("✅  Database already initialised.")
    return conn


if __name__ == "__main__":
    init_db()
