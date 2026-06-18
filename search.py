"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   HOSPITAL MANAGEMENT SYSTEM — INTERACTIVE SEARCH & QUERY TOOL             ║
║   Look up patients, doctors, bills, appointments — or run any SQL query    ║
╚══════════════════════════════════════════════════════════════════════════════╝

USAGE:
------
1) Interactive menu:
      python search.py

2) Direct lookup from command line:
      python search.py patient "Anjali"
      python search.py patient 42
      python search.py doctor "Sharma"
      python search.py doctor 7

3) Run ANY custom SQL query directly:
      python search.py sql "SELECT * FROM patients WHERE age > 60 LIMIT 5"

4) Run an INSERT/UPDATE/DELETE command:
      python search.py insert "INSERT INTO patients(name,age,gender,blood_type,contact,address,registered_on) VALUES ('Anjali', 29, 'Female', 'A+', '9999999999', 'Mumbai', date('now'))"

5) From inside Python / Jupyter:
      from search import run_sql, execute_sql, find_patient, find_doctor
      run_sql("SELECT * FROM billing WHERE status='Pending'")
      find_patient("Anjali")
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import sqlite3
import pandas as pd
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich         import box
from database      import DB_PATH, init_db

console = Console()


# ══════════════════════════════════════════════════════════════════════════════
# CORE: Run any SQL query and pretty-print it
# ══════════════════════════════════════════════════════════════════════════════

def run_sql(sql: str, params=(), title: str = "", show=True):
    """
    Run ANY SQL query against the hospital database and return a DataFrame.
    Also pretty-prints the result as a table (set show=False to suppress).
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    except Exception as e:
        console.print(f"[bold red]SQL Error:[/bold red] {e}")
        return None
    finally:
        conn.close()

    if show:
        if title:
            console.print(f"\n[bold cyan]── {title}[/bold cyan]")
        if df.empty:
            console.print("[yellow]  (no rows found)[/yellow]")
        else:
            t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
            for col in df.columns:
                t.add_column(str(col), overflow="fold")
            for _, row in df.head(50).iterrows():
                t.add_row(*[
                    f"{v:,.2f}" if isinstance(v, float) else ("—" if v is None else str(v))
                    for v in row
                ])
            console.print(t)
            if len(df) > 50:
                console.print(f"[dim]  ... {len(df)-50} more rows (showing first 50)[/dim]")
    return df


def execute_sql(sql: str, params=(), title: str = "", show=True):
    """
    Execute INSERT/UPDATE/DELETE/DDL SQL against the hospital database.
    Returns number of rows affected or None on error.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        rowcount = cur.rowcount
    except Exception as e:
        console.print(f"[bold red]SQL Error:[/bold red] {e}")
        return None
    finally:
        conn.close()

    if show:
        if title:
            console.print(f"\n[bold cyan]── {title}[/bold cyan]")
        console.print(f"[green]✅ Query executed successfully.[/green] [dim]{rowcount} row(s) affected.[/dim]")
    return rowcount


# ══════════════════════════════════════════════════════════════════════════════
# PATIENT LOOKUP — by ID or by (partial) name
# ══════════════════════════════════════════════════════════════════════════════

def find_patient(search_term):
    """
    Look up a patient by ID (e.g. 42) or by name (partial match, e.g. 'Anjali').
    Prints full profile: personal info, admissions, bills, appointments, lab tests.
    """
    conn = sqlite3.connect(DB_PATH)

    # Resolve search term -> patient id
    if str(search_term).isdigit():
        match = pd.read_sql_query("SELECT * FROM patients WHERE id = ?", conn, params=(int(search_term),))
    else:
        match = pd.read_sql_query(
            "SELECT * FROM patients WHERE name LIKE ? ORDER BY name", conn,
            params=(f"%{search_term}%",)
        )

    if match.empty:
        console.print(f"[bold red]No patient found matching '{search_term}'[/bold red]")
        conn.close()
        return None

    if len(match) > 1:
        console.print(Panel(f"[yellow]{len(match)} patients match '{search_term}' — showing all. "
                             f"Use the exact ID for a single profile.[/yellow]", expand=False))
        t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta")
        for col in ["id","name","age","gender","blood_type","contact"]:
            t.add_column(col)
        for _, r in match.iterrows():
            t.add_row(*[str(r[c]) for c in ["id","name","age","gender","blood_type","contact"]])
        console.print(t)
        conn.close()
        return match

    # Single match -> full profile
    p = match.iloc[0]
    pid = int(p["id"])

    console.print(Panel(
        f"[bold white]{p['name']}[/bold white]   "
        f"(ID: {pid})\n"
        f"Age: {p['age']}  |  Gender: {p['gender']}  |  Blood Type: {p['blood_type']}\n"
        f"Contact: {p['contact']}\n"
        f"Address: {p['address']}\n"
        f"Registered: {p['registered_on']}",
        title="🧑‍⚕️ PATIENT PROFILE", border_style="cyan"
    ))

    # Admissions
    run_sql("""
        SELECT a.admit_date, a.discharge_date, a.diagnosis, a.severity,
               doc.name AS doctor, dept.name AS department, a.bed_number
        FROM admissions a
        JOIN doctors doc ON doc.id = a.doctor_id
        JOIN departments dept ON dept.id = a.department_id
        WHERE a.patient_id = ?
        ORDER BY a.admit_date DESC
    """, params=(pid,), title="🛏️  Admission History")

    # Billing
    run_sql("""
        SELECT b.bill_date, b.total_amount, b.paid_amount,
               (b.total_amount - b.paid_amount) AS pending,
               b.payment_mode, b.status
        FROM billing b
        WHERE b.patient_id = ?
        ORDER BY b.bill_date DESC
    """, params=(pid,), title="💰 Billing History")

    # Appointments
    run_sql("""
        SELECT ap.appt_date, ap.time_slot, doc.name AS doctor, ap.status, ap.notes
        FROM appointments ap
        JOIN doctors doc ON doc.id = ap.doctor_id
        WHERE ap.patient_id = ?
        ORDER BY ap.appt_date DESC
    """, params=(pid,), title="📅 Appointments")

    # Lab tests
    run_sql("""
        SELECT test_name, result, test_date, cost, status
        FROM lab_tests WHERE patient_id = ?
        ORDER BY test_date DESC
    """, params=(pid,), title="🧪 Lab Tests")

    conn.close()
    return p


# ══════════════════════════════════════════════════════════════════════════════
# DOCTOR LOOKUP — by ID or by (partial) name
# ══════════════════════════════════════════════════════════════════════════════

def find_doctor(search_term):
    """
    Look up a doctor by ID or by name (partial match).
    Prints profile + their admissions handled + revenue generated.
    """
    conn = sqlite3.connect(DB_PATH)

    if str(search_term).isdigit():
        match = pd.read_sql_query("""
            SELECT doc.*, dept.name AS department_name
            FROM doctors doc JOIN departments dept ON dept.id = doc.department_id
            WHERE doc.id = ?
        """, conn, params=(int(search_term),))
    else:
        match = pd.read_sql_query("""
            SELECT doc.*, dept.name AS department_name
            FROM doctors doc JOIN departments dept ON dept.id = doc.department_id
            WHERE doc.name LIKE ? ORDER BY doc.name
        """, conn, params=(f"%{search_term}%",))

    if match.empty:
        console.print(f"[bold red]No doctor found matching '{search_term}'[/bold red]")
        conn.close()
        return None

    if len(match) > 1:
        console.print(Panel(f"[yellow]{len(match)} doctors match '{search_term}' — showing all.[/yellow]", expand=False))
        t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta")
        for col in ["id","name","specialization","department_name","rating","experience_yrs"]:
            t.add_column(col)
        for _, r in match.iterrows():
            t.add_row(*[str(r[c]) for c in ["id","name","specialization","department_name","rating","experience_yrs"]])
        console.print(t)
        conn.close()
        return match

    d = match.iloc[0]
    did = int(d["id"])

    console.print(Panel(
        f"[bold white]Dr. {d['name']}[/bold white]   (ID: {did})\n"
        f"Specialization: {d['specialization']}\n"
        f"Department: {d['department_name']}\n"
        f"Experience: {d['experience_yrs']} years   |   Rating: {d['rating']} ⭐\n"
        f"Salary: ₹{d['salary']:,.0f}",
        title="👨‍⚕️ DOCTOR PROFILE", border_style="green"
    ))

    run_sql("""
        SELECT a.admit_date, a.discharge_date, p.name AS patient, a.diagnosis, a.severity,
               b.total_amount
        FROM admissions a
        JOIN patients p ON p.id = a.patient_id
        LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.doctor_id = ?
        ORDER BY a.admit_date DESC
    """, params=(did,), title="🛏️  Patients Admitted Under This Doctor")

    run_sql("""
        SELECT COUNT(*) AS total_admissions,
               COALESCE(SUM(b.total_amount),0) AS total_revenue_generated,
               ROUND(AVG(julianday(COALESCE(a.discharge_date,date('now')))-julianday(a.admit_date)),1) AS avg_los
        FROM admissions a LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.doctor_id = ?
    """, params=(did,), title="📊 Summary Stats")

    conn.close()
    return d


# ══════════════════════════════════════════════════════════════════════════════
# QUICK LOOKUPS for other entities
# ══════════════════════════════════════════════════════════════════════════════

def find_appointment(patient_or_doctor_name):
    """Search appointments by patient or doctor name."""
    return run_sql("""
        SELECT ap.id, p.name AS patient, doc.name AS doctor, ap.appt_date, ap.time_slot, ap.status
        FROM appointments ap
        JOIN patients p   ON p.id = ap.patient_id
        JOIN doctors  doc ON doc.id = ap.doctor_id
        WHERE p.name LIKE ? OR doc.name LIKE ?
        ORDER BY ap.appt_date DESC
    """, params=(f"%{patient_or_doctor_name}%", f"%{patient_or_doctor_name}%"),
       title=f"📅 Appointments matching '{patient_or_doctor_name}'")


def find_bill(patient_name):
    """Search billing records by patient name."""
    return run_sql("""
        SELECT p.name AS patient, b.bill_date, b.total_amount, b.paid_amount,
               (b.total_amount-b.paid_amount) AS pending, b.status, b.payment_mode
        FROM billing b JOIN patients p ON p.id = b.patient_id
        WHERE p.name LIKE ?
        ORDER BY b.bill_date DESC
    """, params=(f"%{patient_name}%",), title=f"💰 Bills for '{patient_name}'")


# ══════════════════════════════════════════════════════════════════════════════
# INTERACTIVE MENU
# ══════════════════════════════════════════════════════════════════════════════

EXAMPLE_QUERIES = {
    "1": ("All patients over 60",
          "SELECT name, age, gender, blood_type FROM patients WHERE age > 60 ORDER BY age DESC"),
    "2": ("Pending bills",
          "SELECT p.name, b.total_amount, b.paid_amount, b.status FROM billing b "
          "JOIN patients p ON p.id=b.patient_id WHERE b.status != 'Paid'"),
    "3": ("Doctors in Cardiology",
          "SELECT doc.name, doc.specialization, doc.rating FROM doctors doc "
          "JOIN departments d ON d.id=doc.department_id WHERE d.name='Cardiology'"),
    "4": ("Today's appointments",
          "SELECT p.name AS patient, doc.name AS doctor, ap.time_slot, ap.status "
          "FROM appointments ap JOIN patients p ON p.id=ap.patient_id "
          "JOIN doctors doc ON doc.id=ap.doctor_id WHERE ap.appt_date = date('now')"),
    "5": ("Currently admitted patients",
          "SELECT p.name, a.diagnosis, a.severity, a.admit_date, a.bed_number "
          "FROM admissions a JOIN patients p ON p.id=a.patient_id "
          "WHERE a.discharge_date IS NULL"),
    "6": ("Low stock inventory",
          "SELECT item_name, quantity, reorder_level, unit_price FROM inventory "
          "WHERE quantity <= reorder_level"),
}


def _is_write_query(sql: str) -> bool:
    """Return True if SQL is INSERT / UPDATE / DELETE / DROP / CREATE etc."""
    first_word = sql.strip().split()[0].upper() if sql.strip() else ""
    return first_word in ("INSERT", "UPDATE", "DELETE", "DROP", "CREATE",
                          "ALTER", "REPLACE", "TRUNCATE")


def interactive_menu():
    while True:
        console.print(Panel(
            "[bold cyan]1[/bold cyan]  Find a Patient (by name or ID)\n"
            "[bold cyan]2[/bold cyan]  Find a Doctor (by name or ID)\n"
            "[bold cyan]3[/bold cyan]  Search Bills by Patient Name\n"
            "[bold cyan]4[/bold cyan]  Search Appointments\n"
            "[bold cyan]5[/bold cyan]  Run a SELECT Query\n"
            "[bold cyan]6[/bold cyan]  Example Queries Library\n"
            "[bold cyan]7[/bold cyan]  Insert / Update / Delete Data\n"
            "[bold cyan]0[/bold cyan]  Exit",
            title="🏥 HOSPITAL MANAGEMENT SYSTEM — QUERY TOOL",
            border_style="magenta"
        ))
        choice = console.input("[bold yellow]Choose an option: [/bold yellow]").strip()

        if choice == "1":
            term = console.input("Enter patient name or ID: ").strip()
            find_patient(term)
        elif choice == "2":
            term = console.input("Enter doctor name or ID: ").strip()
            find_doctor(term)
        elif choice == "3":
            term = console.input("Enter patient name: ").strip()
            find_bill(term)
        elif choice == "4":
            term = console.input("Enter patient or doctor name: ").strip()
            find_appointment(term)
        elif choice == "5":
            console.print("[dim]Tables: patients, doctors, departments, admissions, billing, appointments, lab_tests, inventory[/dim]")
            sql = console.input("[bold yellow]SQL> [/bold yellow]").strip()
            # Auto-detect: if user accidentally types an INSERT here, handle it correctly
            if _is_write_query(sql):
                console.print("[yellow]⚠  Detected a write query — routing to execute automatically.[/yellow]")
                execute_sql(sql)
            else:
                run_sql(sql)
        elif choice == "6":
            console.print("\n[bold cyan]── Example Queries ──[/bold cyan]")
            for k, (desc, _) in EXAMPLE_QUERIES.items():
                console.print(f"  [yellow]{k}[/yellow]  {desc}")
            pick = console.input("\nRun which one? (number, or Enter to go back): ").strip()
            if pick in EXAMPLE_QUERIES:
                desc, sql = EXAMPLE_QUERIES[pick]
                console.print(f"\n[dim]SQL: {sql}[/dim]")
                run_sql(sql, title=desc)
        elif choice == "7":
            console.print(Panel(
                "[bold white]Examples:[/bold white]\n"
                "[dim]INSERT INTO admissions (patient_id, doctor_id, department_id, admit_date, diagnosis, severity, bed_number)\n"
                "VALUES (501, 1, 1, '2026-06-18', 'Hypertension', 'Moderate', 12)[/dim]\n\n"
                "[dim]INSERT INTO billing (patient_id, room_charges, medicine_charges, surgery_charges,\n"
                "lab_charges, total_amount, paid_amount, payment_mode, bill_date, status)\n"
                "VALUES (501, 2000, 1500, 0, 500, 4000, 2000, 'Cash', '2026-06-18', 'Partial')[/dim]\n\n"
                "[dim]INSERT INTO appointments (patient_id, doctor_id, appt_date, time_slot, status, notes)\n"
                "VALUES (501, 1, '2026-06-20', '10:00', 'Scheduled', 'Follow-up')[/dim]\n\n"
                "[dim]INSERT INTO lab_tests (patient_id, test_name, result, test_date, cost, status)\n"
                "VALUES (501, 'CBC', 'Blood', '2026-06-18', 350, 'Completed')[/dim]",
                title="📝 INSERT / UPDATE / DELETE", border_style="yellow"
            ))
            sql = console.input("[bold yellow]SQL> [/bold yellow]").strip()
            if not _is_write_query(sql):
                console.print("[yellow]⚠  This looks like a SELECT — use option 5 for queries.[/yellow]")
                run_sql(sql)
            else:
                execute_sql(sql)
        elif choice == "0":
            console.print("[green]Goodbye! 👋[/green]")
            break
        else:
            console.print("[red]Invalid option, try again.[/red]")

        console.input("\n[dim]Press Enter to continue...[/dim]")
        console.clear()


# ══════════════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()

    if len(sys.argv) == 1:
        interactive_menu()

    elif sys.argv[1] == "patient" and len(sys.argv) >= 3:
        find_patient(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "doctor" and len(sys.argv) >= 3:
        find_doctor(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "bill" and len(sys.argv) >= 3:
        find_bill(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "appt" and len(sys.argv) >= 3:
        find_appointment(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "sql" and len(sys.argv) >= 3:
        sql = " ".join(sys.argv[2:])
        if _is_write_query(sql):
            execute_sql(sql)
        else:
            run_sql(sql)

    elif sys.argv[1] == "insert" and len(sys.argv) >= 3:
        execute_sql(" ".join(sys.argv[2:]))

    else:
        console.print("[red]Usage:[/red]")
        console.print("  python search.py                          (interactive menu)")
        console.print("  python search.py patient <name or id>")
        console.print("  python search.py doctor <name or id>")
        console.print("  python search.py bill <patient name>")
        console.print("  python search.py appt <name>")
        console.print('  python search.py sql "<your SQL query>"')
        console.print('  python search.py insert "<your INSERT/UPDATE/DELETE SQL>"')
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   HOSPITAL MANAGEMENT SYSTEM — INTERACTIVE SEARCH & QUERY TOOL             ║
║   Look up patients, doctors, bills, appointments — or run any SQL query    ║
╚══════════════════════════════════════════════════════════════════════════════╝

USAGE:
------
1) Interactive menu:
      python search.py

2) Direct lookup from command line:
      python search.py patient "Anjali"
      python search.py patient 42
      python search.py doctor "Sharma"
      python search.py doctor 7

3) Run ANY custom SQL query directly:
      python search.py sql "SELECT * FROM patients WHERE age > 60 LIMIT 5"

4) Run an INSERT/UPDATE/DELETE command:
      python search.py insert "INSERT INTO patients(name,age,gender,blood_type,contact,address,registered_on) VALUES ('Anjali', 29, 'Female', 'A+', '9999999999', 'Mumbai', date('now'))"

5) From inside Python / Jupyter:
      from search import run_sql, execute_sql, find_patient, find_doctor
      run_sql("SELECT * FROM billing WHERE status='Pending'")
      find_patient("Anjali")
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import sqlite3
import pandas as pd
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich         import box
from database      import DB_PATH, init_db

console = Console()


# ══════════════════════════════════════════════════════════════════════════════
# CORE: Run any SQL query and pretty-print it
# ══════════════════════════════════════════════════════════════════════════════

def run_sql(sql: str, params=(), title: str = "", show=True):
    """
    Run ANY SQL query against the hospital database and return a DataFrame.
    Also pretty-prints the result as a table (set show=False to suppress).
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    except Exception as e:
        console.print(f"[bold red]SQL Error:[/bold red] {e}")
        return None
    finally:
        conn.close()

    if show:
        if title:
            console.print(f"\n[bold cyan]── {title}[/bold cyan]")
        if df.empty:
            console.print("[yellow]  (no rows found)[/yellow]")
        else:
            t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
            for col in df.columns:
                t.add_column(str(col), overflow="fold")
            for _, row in df.head(50).iterrows():
                t.add_row(*[
                    f"{v:,.2f}" if isinstance(v, float) else ("—" if v is None else str(v))
                    for v in row
                ])
            console.print(t)
            if len(df) > 50:
                console.print(f"[dim]  ... {len(df)-50} more rows (showing first 50)[/dim]")
    return df


def execute_sql(sql: str, params=(), title: str = "", show=True):
    """
    Execute INSERT/UPDATE/DELETE/DDL SQL against the hospital database.
    Returns number of rows affected or None on error.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        rowcount = cur.rowcount
    except Exception as e:
        console.print(f"[bold red]SQL Error:[/bold red] {e}")
        return None
    finally:
        conn.close()

    if show:
        if title:
            console.print(f"\n[bold cyan]── {title}[/bold cyan]")
        console.print(f"[green]✅ Query executed successfully.[/green] [dim]{rowcount} row(s) affected.[/dim]")
    return rowcount


# ══════════════════════════════════════════════════════════════════════════════
# PATIENT LOOKUP — by ID or by (partial) name
# ══════════════════════════════════════════════════════════════════════════════

def find_patient(search_term):
    """
    Look up a patient by ID (e.g. 42) or by name (partial match, e.g. 'Anjali').
    Prints full profile: personal info, admissions, bills, appointments, lab tests.
    """
    conn = sqlite3.connect(DB_PATH)

    # Resolve search term -> patient id
    if str(search_term).isdigit():
        match = pd.read_sql_query("SELECT * FROM patients WHERE id = ?", conn, params=(int(search_term),))
    else:
        match = pd.read_sql_query(
            "SELECT * FROM patients WHERE name LIKE ? ORDER BY name", conn,
            params=(f"%{search_term}%",)
        )

    if match.empty:
        console.print(f"[bold red]No patient found matching '{search_term}'[/bold red]")
        conn.close()
        return None

    if len(match) > 1:
        console.print(Panel(f"[yellow]{len(match)} patients match '{search_term}' — showing all. "
                             f"Use the exact ID for a single profile.[/yellow]", expand=False))
        t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta")
        for col in ["id","name","age","gender","blood_type","contact"]:
            t.add_column(col)
        for _, r in match.iterrows():
            t.add_row(*[str(r[c]) for c in ["id","name","age","gender","blood_type","contact"]])
        console.print(t)
        conn.close()
        return match

    # Single match -> full profile
    p = match.iloc[0]
    pid = int(p["id"])

    console.print(Panel(
        f"[bold white]{p['name']}[/bold white]   "
        f"(ID: {pid})\n"
        f"Age: {p['age']}  |  Gender: {p['gender']}  |  Blood Type: {p['blood_type']}\n"
        f"Contact: {p['contact']}\n"
        f"Address: {p['address']}\n"
        f"Registered: {p['registered_on']}",
        title="🧑‍⚕️ PATIENT PROFILE", border_style="cyan"
    ))

    # Admissions
    run_sql("""
        SELECT a.admit_date, a.discharge_date, a.diagnosis, a.severity,
               doc.name AS doctor, dept.name AS department, a.bed_number
        FROM admissions a
        JOIN doctors doc ON doc.id = a.doctor_id
        JOIN departments dept ON dept.id = a.department_id
        WHERE a.patient_id = ?
        ORDER BY a.admit_date DESC
    """, params=(pid,), title="🛏️  Admission History")

    # Billing
    run_sql("""
        SELECT b.bill_date, b.total_amount, b.paid_amount,
               (b.total_amount - b.paid_amount) AS pending,
               b.payment_mode, b.status
        FROM billing b
        WHERE b.patient_id = ?
        ORDER BY b.bill_date DESC
    """, params=(pid,), title="💰 Billing History")

    # Appointments
    run_sql("""
        SELECT ap.appt_date, ap.time_slot, doc.name AS doctor, ap.status, ap.notes
        FROM appointments ap
        JOIN doctors doc ON doc.id = ap.doctor_id
        WHERE ap.patient_id = ?
        ORDER BY ap.appt_date DESC
    """, params=(pid,), title="📅 Appointments")

    # Lab tests
    run_sql("""
        SELECT test_name, result, test_date, cost, status
        FROM lab_tests WHERE patient_id = ?
        ORDER BY test_date DESC
    """, params=(pid,), title="🧪 Lab Tests")

    conn.close()
    return p


# ══════════════════════════════════════════════════════════════════════════════
# DOCTOR LOOKUP — by ID or by (partial) name
# ══════════════════════════════════════════════════════════════════════════════

def find_doctor(search_term):
    """
    Look up a doctor by ID or by name (partial match).
    Prints profile + their admissions handled + revenue generated.
    """
    conn = sqlite3.connect(DB_PATH)

    if str(search_term).isdigit():
        match = pd.read_sql_query("""
            SELECT doc.*, dept.name AS department_name
            FROM doctors doc JOIN departments dept ON dept.id = doc.department_id
            WHERE doc.id = ?
        """, conn, params=(int(search_term),))
    else:
        match = pd.read_sql_query("""
            SELECT doc.*, dept.name AS department_name
            FROM doctors doc JOIN departments dept ON dept.id = doc.department_id
            WHERE doc.name LIKE ? ORDER BY doc.name
        """, conn, params=(f"%{search_term}%",))

    if match.empty:
        console.print(f"[bold red]No doctor found matching '{search_term}'[/bold red]")
        conn.close()
        return None

    if len(match) > 1:
        console.print(Panel(f"[yellow]{len(match)} doctors match '{search_term}' — showing all.[/yellow]", expand=False))
        t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta")
        for col in ["id","name","specialization","department_name","rating","experience_yrs"]:
            t.add_column(col)
        for _, r in match.iterrows():
            t.add_row(*[str(r[c]) for c in ["id","name","specialization","department_name","rating","experience_yrs"]])
        console.print(t)
        conn.close()
        return match

    d = match.iloc[0]
    did = int(d["id"])

    console.print(Panel(
        f"[bold white]Dr. {d['name']}[/bold white]   (ID: {did})\n"
        f"Specialization: {d['specialization']}\n"
        f"Department: {d['department_name']}\n"
        f"Experience: {d['experience_yrs']} years   |   Rating: {d['rating']} ⭐\n"
        f"Salary: ₹{d['salary']:,.0f}",
        title="👨‍⚕️ DOCTOR PROFILE", border_style="green"
    ))

    run_sql("""
        SELECT a.admit_date, a.discharge_date, p.name AS patient, a.diagnosis, a.severity,
               b.total_amount
        FROM admissions a
        JOIN patients p ON p.id = a.patient_id
        LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.doctor_id = ?
        ORDER BY a.admit_date DESC
    """, params=(did,), title="🛏️  Patients Admitted Under This Doctor")

    run_sql("""
        SELECT COUNT(*) AS total_admissions,
               COALESCE(SUM(b.total_amount),0) AS total_revenue_generated,
               ROUND(AVG(julianday(COALESCE(a.discharge_date,date('now')))-julianday(a.admit_date)),1) AS avg_los
        FROM admissions a LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.doctor_id = ?
    """, params=(did,), title="📊 Summary Stats")

    conn.close()
    return d


# ══════════════════════════════════════════════════════════════════════════════
# QUICK LOOKUPS for other entities
# ══════════════════════════════════════════════════════════════════════════════

def find_appointment(patient_or_doctor_name):
    """Search appointments by patient or doctor name."""
    return run_sql("""
        SELECT ap.id, p.name AS patient, doc.name AS doctor, ap.appt_date, ap.time_slot, ap.status
        FROM appointments ap
        JOIN patients p   ON p.id = ap.patient_id
        JOIN doctors  doc ON doc.id = ap.doctor_id
        WHERE p.name LIKE ? OR doc.name LIKE ?
        ORDER BY ap.appt_date DESC
    """, params=(f"%{patient_or_doctor_name}%", f"%{patient_or_doctor_name}%"),
       title=f"📅 Appointments matching '{patient_or_doctor_name}'")


def find_bill(patient_name):
    """Search billing records by patient name."""
    return run_sql("""
        SELECT p.name AS patient, b.bill_date, b.total_amount, b.paid_amount,
               (b.total_amount-b.paid_amount) AS pending, b.status, b.payment_mode
        FROM billing b JOIN patients p ON p.id = b.patient_id
        WHERE p.name LIKE ?
        ORDER BY b.bill_date DESC
    """, params=(f"%{patient_name}%",), title=f"💰 Bills for '{patient_name}'")


# ══════════════════════════════════════════════════════════════════════════════
# INTERACTIVE MENU
# ══════════════════════════════════════════════════════════════════════════════

EXAMPLE_QUERIES = {
    "1": ("All patients over 60",
          "SELECT name, age, gender, blood_type FROM patients WHERE age > 60 ORDER BY age DESC"),
    "2": ("Pending bills",
          "SELECT p.name, b.total_amount, b.paid_amount, b.status FROM billing b "
          "JOIN patients p ON p.id=b.patient_id WHERE b.status != 'Paid'"),
    "3": ("Doctors in Cardiology",
          "SELECT doc.name, doc.specialization, doc.rating FROM doctors doc "
          "JOIN departments d ON d.id=doc.department_id WHERE d.name='Cardiology'"),
    "4": ("Today's appointments",
          "SELECT p.name AS patient, doc.name AS doctor, ap.time_slot, ap.status "
          "FROM appointments ap JOIN patients p ON p.id=ap.patient_id "
          "JOIN doctors doc ON doc.id=ap.doctor_id WHERE ap.appt_date = date('now')"),
    "5": ("Currently admitted patients",
          "SELECT p.name, a.diagnosis, a.severity, a.admit_date, a.bed_number "
          "FROM admissions a JOIN patients p ON p.id=a.patient_id "
          "WHERE a.discharge_date IS NULL"),
    "6": ("Low stock inventory",
          "SELECT item_name, quantity, reorder_level, unit_price FROM inventory "
          "WHERE quantity <= reorder_level"),
}


def _is_write_query(sql: str) -> bool:
    """Return True if SQL is INSERT / UPDATE / DELETE / DROP / CREATE etc."""
    first_word = sql.strip().split()[0].upper() if sql.strip() else ""
    return first_word in ("INSERT", "UPDATE", "DELETE", "DROP", "CREATE",
                          "ALTER", "REPLACE", "TRUNCATE")


def interactive_menu():
    while True:
        console.print(Panel(
            "[bold cyan]1[/bold cyan]  Find a Patient (by name or ID)\n"
            "[bold cyan]2[/bold cyan]  Find a Doctor (by name or ID)\n"
            "[bold cyan]3[/bold cyan]  Search Bills by Patient Name\n"
            "[bold cyan]4[/bold cyan]  Search Appointments\n"
            "[bold cyan]5[/bold cyan]  Run a SELECT Query\n"
            "[bold cyan]6[/bold cyan]  Example Queries Library\n"
            "[bold cyan]7[/bold cyan]  Insert / Update / Delete Data\n"
            "[bold cyan]0[/bold cyan]  Exit",
            title="🏥 HOSPITAL MANAGEMENT SYSTEM — QUERY TOOL",
            border_style="magenta"
        ))
        choice = console.input("[bold yellow]Choose an option: [/bold yellow]").strip()

        if choice == "1":
            term = console.input("Enter patient name or ID: ").strip()
            find_patient(term)
        elif choice == "2":
            term = console.input("Enter doctor name or ID: ").strip()
            find_doctor(term)
        elif choice == "3":
            term = console.input("Enter patient name: ").strip()
            find_bill(term)
        elif choice == "4":
            term = console.input("Enter patient or doctor name: ").strip()
            find_appointment(term)
        elif choice == "5":
            console.print("[dim]Tables: patients, doctors, departments, admissions, billing, appointments, lab_tests, inventory[/dim]")
            sql = console.input("[bold yellow]SQL> [/bold yellow]").strip()
            # Auto-detect: if user accidentally types an INSERT here, handle it correctly
            if _is_write_query(sql):
                console.print("[yellow]⚠  Detected a write query — routing to execute automatically.[/yellow]")
                execute_sql(sql)
            else:
                run_sql(sql)
        elif choice == "6":
            console.print("\n[bold cyan]── Example Queries ──[/bold cyan]")
            for k, (desc, _) in EXAMPLE_QUERIES.items():
                console.print(f"  [yellow]{k}[/yellow]  {desc}")
            pick = console.input("\nRun which one? (number, or Enter to go back): ").strip()
            if pick in EXAMPLE_QUERIES:
                desc, sql = EXAMPLE_QUERIES[pick]
                console.print(f"\n[dim]SQL: {sql}[/dim]")
                run_sql(sql, title=desc)
        elif choice == "7":
            console.print(Panel(
                "[bold white]Examples:[/bold white]\n"
                "[dim]INSERT INTO admissions (patient_id, doctor_id, department_id, admit_date, diagnosis, severity, bed_number)\n"
                "VALUES (501, 1, 1, '2026-06-18', 'Hypertension', 'Moderate', 12)[/dim]\n\n"
                "[dim]INSERT INTO billing (patient_id, room_charges, medicine_charges, surgery_charges,\n"
                "lab_charges, total_amount, paid_amount, payment_mode, bill_date, status)\n"
                "VALUES (501, 2000, 1500, 0, 500, 4000, 2000, 'Cash', '2026-06-18', 'Partial')[/dim]\n\n"
                "[dim]INSERT INTO appointments (patient_id, doctor_id, appt_date, time_slot, status, notes)\n"
                "VALUES (501, 1, '2026-06-20', '10:00', 'Scheduled', 'Follow-up')[/dim]\n\n"
                "[dim]INSERT INTO lab_tests (patient_id, test_name, result, test_date, cost, status)\n"
                "VALUES (501, 'CBC', 'Blood', '2026-06-18', 350, 'Completed')[/dim]",
                title="📝 INSERT / UPDATE / DELETE", border_style="yellow"
            ))
            sql = console.input("[bold yellow]SQL> [/bold yellow]").strip()
            if not _is_write_query(sql):
                console.print("[yellow]⚠  This looks like a SELECT — use option 5 for queries.[/yellow]")
                run_sql(sql)
            else:
                execute_sql(sql)
        elif choice == "0":
            console.print("[green]Goodbye! 👋[/green]")
            break
        else:
            console.print("[red]Invalid option, try again.[/red]")

        console.input("\n[dim]Press Enter to continue...[/dim]")
        console.clear()


# ══════════════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()

    if len(sys.argv) == 1:
        interactive_menu()

    elif sys.argv[1] == "patient" and len(sys.argv) >= 3:
        find_patient(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "doctor" and len(sys.argv) >= 3:
        find_doctor(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "bill" and len(sys.argv) >= 3:
        find_bill(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "appt" and len(sys.argv) >= 3:
        find_appointment(" ".join(sys.argv[2:]))

    elif sys.argv[1] == "sql" and len(sys.argv) >= 3:
        sql = " ".join(sys.argv[2:])
        if _is_write_query(sql):
            execute_sql(sql)
        else:
            run_sql(sql)

    elif sys.argv[1] == "insert" and len(sys.argv) >= 3:
        execute_sql(" ".join(sys.argv[2:]))

    else:
        console.print("[red]Usage:[/red]")
        console.print("  python search.py                          (interactive menu)")
        console.print("  python search.py patient <name or id>")
        console.print("  python search.py doctor <name or id>")
        console.print("  python search.py bill <patient name>")
        console.print("  python search.py appt <name>")
        console.print('  python search.py sql "<your SQL query>"')
        console.print('  python search.py insert "<your INSERT/UPDATE/DELETE SQL>"')
