"""
╔══════════════════════════════════════════════════════════════════════════════╗
║     HOSPITAL MANAGEMENT SYSTEM — SQL QUERIES SHOWCASE                       ║
║     Advanced SQL: JOINs, CTEs, Window Functions, Subqueries, Aggregations   ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import sqlite3
import pandas as pd
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich.text    import Text
from rich         import box
from database     import DB_PATH, init_db

console = Console()

def run(sql, title="", params=()):
    conn = sqlite3.connect(DB_PATH)
    df   = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    if title:
        console.print(f"\n[bold cyan]── {title}[/bold cyan]")
    if df.empty:
        console.print("[yellow]  (no rows)[/yellow]")
        return df

    t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
    for col in df.columns:
        t.add_column(str(col), style="white", overflow="fold")
    for _, row in df.iterrows():
        t.add_row(*[str(v) if v is not None else "—" for v in row])
    console.print(t)
    return df


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 – BASIC AGGREGATIONS
# ══════════════════════════════════════════════════════════════════════════════

def section_basic():
    console.print(Panel("[bold green]SECTION 1 — BASIC AGGREGATIONS[/bold green]", expand=False))

    run("""
        SELECT
            COUNT(*)                         AS total_patients,
            AVG(age)                         AS avg_age,
            MIN(age)                         AS youngest,
            MAX(age)                         AS oldest,
            SUM(CASE WHEN gender='Male'   THEN 1 ELSE 0 END) AS male_count,
            SUM(CASE WHEN gender='Female' THEN 1 ELSE 0 END) AS female_count
        FROM patients
    """, "Patient Demographics Overview")

    run("""
        SELECT
            COUNT(*)                          AS total_admissions,
            SUM(CASE WHEN discharge_date IS NULL THEN 1 ELSE 0 END) AS currently_admitted,
            ROUND(AVG(julianday(COALESCE(discharge_date, date('now')))
                    - julianday(admit_date)), 2) AS avg_length_of_stay_days,
            MIN(julianday(COALESCE(discharge_date, date('now')))
                - julianday(admit_date))        AS min_stay_days,
            MAX(julianday(COALESCE(discharge_date, date('now')))
                - julianday(admit_date))        AS max_stay_days
        FROM admissions
    """, "Admission Statistics")

    run("""
        SELECT
            SUM(total_amount)              AS total_billed,
            SUM(paid_amount)               AS total_collected,
            SUM(total_amount - paid_amount) AS total_pending,
            ROUND(SUM(paid_amount)*100.0/SUM(total_amount),1) AS collection_pct,
            COUNT(*)                        AS total_bills,
            ROUND(AVG(total_amount),2)      AS avg_bill
        FROM billing
    """, "Billing Summary")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 – JOINS (INNER, LEFT, MULTI-TABLE)
# ══════════════════════════════════════════════════════════════════════════════

def section_joins():
    console.print(Panel("[bold green]SECTION 2 — JOINS[/bold green]", expand=False))

    run("""
        SELECT
            p.name      AS patient_name,
            p.age,
            p.blood_type,
            a.diagnosis,
            a.severity,
            d.name      AS doctor_name,
            dept.name   AS department,
            a.admit_date,
            a.discharge_date
        FROM admissions a
        INNER JOIN patients    p    ON p.id    = a.patient_id
        INNER JOIN doctors     d    ON d.id    = a.doctor_id
        INNER JOIN departments dept ON dept.id = a.department_id
        ORDER BY a.admit_date DESC
        LIMIT 12
    """, "Recent Admissions — 4-Table INNER JOIN")

    run("""
        SELECT
            p.name          AS patient_name,
            p.age,
            COUNT(ap.id)    AS total_appointments,
            COUNT(a.id)     AS total_admissions,
            COALESCE(SUM(b.total_amount), 0) AS lifetime_billing
        FROM patients p
        LEFT JOIN appointments ap ON ap.patient_id = p.id
        LEFT JOIN admissions   a  ON a.patient_id  = p.id
        LEFT JOIN billing      b  ON b.patient_id  = p.id
        GROUP BY p.id
        ORDER BY lifetime_billing DESC
        LIMIT 10
    """, "Top 10 Patients by Lifetime Value — LEFT JOIN")

    run("""
        SELECT
            doc.name            AS doctor,
            doc.specialization,
            dept.name           AS department,
            doc.experience_yrs,
            doc.rating,
            COUNT(a.id)         AS admissions_handled,
            COALESCE(SUM(b.total_amount),0) AS revenue_generated
        FROM doctors doc
        INNER JOIN departments dept ON dept.id = doc.department_id
        LEFT  JOIN admissions  a    ON a.doctor_id = doc.id
        LEFT  JOIN billing     b    ON b.admission_id = a.id
        GROUP BY doc.id
        ORDER BY revenue_generated DESC
        LIMIT 10
    """, "Doctor Revenue Contribution — Multi-table JOIN")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3 – CTEs (Common Table Expressions)
# ══════════════════════════════════════════════════════════════════════════════

def section_ctes():
    console.print(Panel("[bold green]SECTION 3 — CTEs (Common Table Expressions)[/bold green]", expand=False))

    run("""
        WITH dept_revenue AS (
            SELECT
                dept.name             AS department,
                SUM(b.total_amount)   AS total_revenue,
                SUM(b.paid_amount)    AS collected,
                COUNT(b.id)           AS bill_count
            FROM billing b
            JOIN admissions   a    ON b.admission_id = a.id
            JOIN departments  dept ON a.department_id = dept.id
            GROUP BY dept.name
        ),
        dept_patients AS (
            SELECT
                dept.name     AS department,
                COUNT(DISTINCT a.patient_id) AS unique_patients
            FROM admissions a
            JOIN departments dept ON a.department_id = dept.id
            GROUP BY dept.name
        )
        SELECT
            dr.department,
            dr.total_revenue,
            dr.collected,
            ROUND(dr.collected * 100.0 / dr.total_revenue, 1) AS collection_rate,
            dp.unique_patients,
            ROUND(dr.total_revenue / dp.unique_patients, 2)   AS revenue_per_patient
        FROM dept_revenue dr
        JOIN dept_patients dp ON dr.department = dp.department
        ORDER BY dr.total_revenue DESC
    """, "Department Revenue + Patient Count — Chained CTEs")

    run("""
        WITH monthly_stats AS (
            SELECT
                strftime('%Y-%m', admit_date) AS month,
                COUNT(*)                       AS admissions,
                SUM(CASE WHEN severity='Critical' THEN 1 ELSE 0 END) AS critical_cases
            FROM admissions
            GROUP BY month
        ),
        running_total AS (
            SELECT
                month,
                admissions,
                critical_cases,
                SUM(admissions) OVER (ORDER BY month) AS cumulative_admissions
            FROM monthly_stats
        )
        SELECT * FROM running_total ORDER BY month DESC LIMIT 12
    """, "Monthly Admissions with Cumulative Total — CTE + Window")

    run("""
        WITH high_value_patients AS (
            SELECT patient_id, SUM(total_amount) AS total_spend
            FROM billing
            GROUP BY patient_id
            HAVING total_spend > (SELECT AVG(total_amount)*2 FROM billing)
        )
        SELECT
            p.name, p.age, p.blood_type,
            hvp.total_spend,
            COUNT(a.id) AS admissions
        FROM high_value_patients hvp
        JOIN patients   p ON p.id = hvp.patient_id
        LEFT JOIN admissions a ON a.patient_id = p.id
        GROUP BY p.id
        ORDER BY hvp.total_spend DESC
        LIMIT 10
    """, "High-Value Patients (spend > 2× avg) — CTE with Subquery")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4 – WINDOW FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def section_window():
    console.print(Panel("[bold green]SECTION 4 — WINDOW FUNCTIONS[/bold green]", expand=False))

    run("""
        SELECT
            name,
            department_id,
            rating,
            experience_yrs,
            RANK()       OVER (PARTITION BY department_id ORDER BY rating DESC)       AS rank_in_dept,
            DENSE_RANK() OVER (ORDER BY rating DESC)                                  AS overall_rank,
            AVG(rating)  OVER (PARTITION BY department_id)                            AS dept_avg_rating,
            rating - AVG(rating) OVER (PARTITION BY department_id)                    AS diff_from_dept_avg,
            NTILE(4)     OVER (ORDER BY rating DESC)                                  AS rating_quartile
        FROM doctors
        ORDER BY department_id, rank_in_dept
        LIMIT 15
    """, "Doctor Rankings with RANK, DENSE_RANK, NTILE, AVG OVER")

    run("""
        SELECT
            strftime('%Y-%m', bill_date)                          AS month,
            SUM(total_amount)                                     AS monthly_revenue,
            LAG(SUM(total_amount))  OVER (ORDER BY strftime('%Y-%m', bill_date)) AS prev_month,
            ROUND(
              (SUM(total_amount) - LAG(SUM(total_amount)) OVER (ORDER BY strftime('%Y-%m', bill_date)))
              * 100.0 /
              LAG(SUM(total_amount)) OVER (ORDER BY strftime('%Y-%m', bill_date)), 1
            )                                                     AS mom_growth_pct,
            ROUND(AVG(SUM(total_amount)) OVER (
              ORDER BY strftime('%Y-%m', bill_date)
              ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ), 2)                                                 AS rolling_3mo_avg
        FROM billing
        GROUP BY month
        ORDER BY month DESC
        LIMIT 12
    """, "Revenue MoM Growth + 3-Month Rolling Avg — LAG + ROWS BETWEEN")

    run("""
        SELECT
            p.name          AS patient,
            a.diagnosis,
            b.total_amount,
            SUM(b.total_amount) OVER (PARTITION BY a.patient_id
                                      ORDER BY b.bill_date)       AS running_patient_total,
            ROUND(b.total_amount * 100.0 /
                  SUM(b.total_amount) OVER (PARTITION BY a.patient_id), 1) AS pct_of_patient_total,
            ROW_NUMBER() OVER (PARTITION BY a.patient_id ORDER BY b.total_amount DESC) AS visit_rank
        FROM billing b
        JOIN admissions a ON b.admission_id = a.id
        JOIN patients   p ON p.id = a.patient_id
        ORDER BY b.total_amount DESC
        LIMIT 15
    """, "Per-Patient Running Totals — SUM OVER PARTITION + ROW_NUMBER")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 5 – SUBQUERIES & CORRELATED QUERIES
# ══════════════════════════════════════════════════════════════════════════════

def section_subqueries():
    console.print(Panel("[bold green]SECTION 5 — SUBQUERIES & CORRELATED QUERIES[/bold green]", expand=False))

    run("""
        SELECT name, age, blood_type,
               (SELECT COUNT(*) FROM admissions WHERE patient_id = p.id)  AS admissions,
               (SELECT COUNT(*) FROM appointments WHERE patient_id = p.id) AS appointments,
               (SELECT COALESCE(SUM(total_amount),0) FROM billing WHERE patient_id = p.id) AS total_billed
        FROM patients p
        WHERE (SELECT COUNT(*) FROM admissions WHERE patient_id = p.id) >= 3
        ORDER BY admissions DESC
        LIMIT 10
    """, "Correlated Subquery — Patients with 3+ Admissions")

    run("""
        SELECT name, specialization, rating
        FROM doctors
        WHERE rating > (
            SELECT AVG(rating) + 0.5 FROM doctors
        )
        ORDER BY rating DESC
        LIMIT 10
    """, "Scalar Subquery — Doctors Rated Above (avg + 0.5)")

    run("""
        SELECT diagnosis, COUNT(*) AS cases,
               ROUND(AVG(julianday(COALESCE(discharge_date,date('now')))-julianday(admit_date)),1) AS avg_los,
               (SELECT ROUND(AVG(total_amount),0) FROM billing b
                JOIN admissions a2 ON b.admission_id=a2.id
                WHERE a2.diagnosis = a.diagnosis) AS avg_bill
        FROM admissions a
        GROUP BY diagnosis
        ORDER BY cases DESC
        LIMIT 10
    """, "Correlated Subquery — Avg Bill Per Diagnosis")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 6 – ADVANCED: PIVOT, CONDITIONAL AGGREGATION, DATE OPS
# ══════════════════════════════════════════════════════════════════════════════

def section_advanced():
    console.print(Panel("[bold green]SECTION 6 — ADVANCED SQL[/bold green]", expand=False))

    run("""
        SELECT
            strftime('%Y-%m', admit_date) AS month,
            SUM(CASE WHEN severity='Low'      THEN 1 ELSE 0 END) AS low,
            SUM(CASE WHEN severity='Moderate' THEN 1 ELSE 0 END) AS moderate,
            SUM(CASE WHEN severity='High'     THEN 1 ELSE 0 END) AS high,
            SUM(CASE WHEN severity='Critical' THEN 1 ELSE 0 END) AS critical
        FROM admissions
        GROUP BY month
        ORDER BY month DESC
        LIMIT 10
    """, "PIVOT — Monthly Admissions by Severity (CASE WHEN)")

    run("""
        SELECT
            payment_mode,
            SUM(CASE WHEN status='Paid'    THEN paid_amount ELSE 0 END) AS paid_amount,
            SUM(CASE WHEN status='Partial' THEN paid_amount ELSE 0 END) AS partial_amount,
            COUNT(*)                                                     AS total_txns,
            ROUND(AVG(total_amount),0)                                   AS avg_bill
        FROM billing
        GROUP BY payment_mode
        ORDER BY paid_amount DESC
    """, "Conditional Aggregation — Payment Mode Breakdown")

    run("""
        SELECT
            CASE
                WHEN age < 18  THEN 'Pediatric (0-17)'
                WHEN age < 40  THEN 'Young Adult (18-39)'
                WHEN age < 60  THEN 'Middle-Aged (40-59)'
                ELSE               'Senior (60+)'
            END                                AS age_group,
            COUNT(*)                           AS patients,
            ROUND(AVG(
              julianday(COALESCE(a.discharge_date,date('now')))
              - julianday(a.admit_date)), 1)   AS avg_los,
            ROUND(AVG(b.total_amount),0)       AS avg_bill,
            COUNT(DISTINCT a.diagnosis)        AS distinct_diagnoses
        FROM patients p
        LEFT JOIN admissions a ON a.patient_id = p.id
        LEFT JOIN billing    b ON b.admission_id = a.id
        GROUP BY age_group
        ORDER BY patients DESC
    """, "Age-Group Cohort Analysis — CASE WHEN + Multi JOIN")

    run("""
        SELECT
            item_name, category, quantity, reorder_level, unit_price,
            (quantity * unit_price)                  AS stock_value,
            CASE
                WHEN quantity = 0            THEN '🔴 OUT OF STOCK'
                WHEN quantity <= reorder_level THEN '🟡 LOW STOCK'
                WHEN quantity <= reorder_level*2 THEN '🟠 MODERATE'
                ELSE                              '🟢 ADEQUATE'
            END                                      AS stock_status
        FROM inventory
        ORDER BY quantity ASC
    """, "Inventory Status with CASE WHEN Thresholds")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 7 – STORED-PROCEDURE-STYLE FUNCTIONS (Python + SQL)
# ══════════════════════════════════════════════════════════════════════════════

def section_procedures():
    console.print(Panel("[bold green]SECTION 7 — STORED PROCEDURE EQUIVALENTS[/bold green]", expand=False))

    def patient_360(patient_id: int):
        console.print(f"\n[bold yellow]► Patient 360° View — ID {patient_id}[/bold yellow]")
        run(f"""
            SELECT p.*,
                   COUNT(DISTINCT a.id) AS total_admissions,
                   COUNT(DISTINCT ap.id) AS total_appointments,
                   COALESCE(SUM(b.total_amount),0) AS lifetime_value,
                   COALESCE(SUM(b.paid_amount),0)  AS amount_paid,
                   COUNT(DISTINCT lt.id)            AS lab_tests_done
            FROM patients p
            LEFT JOIN admissions   a  ON a.patient_id  = p.id
            LEFT JOIN appointments ap ON ap.patient_id = p.id
            LEFT JOIN billing      b  ON b.patient_id  = p.id
            LEFT JOIN lab_tests    lt ON lt.patient_id = p.id
            WHERE p.id = {patient_id}
            GROUP BY p.id
        """, f"Patient Profile")

        run(f"""
            SELECT a.admit_date, a.discharge_date, a.diagnosis, a.severity,
                   d.name AS doctor, dept.name AS department, b.total_amount
            FROM admissions a
            JOIN doctors     d    ON d.id    = a.doctor_id
            JOIN departments dept ON dept.id = a.department_id
            LEFT JOIN billing b   ON b.admission_id = a.id
            WHERE a.patient_id = {patient_id}
            ORDER BY a.admit_date DESC
        """, "Admission History")

    def dept_kpi(dept_id: int):
        console.print(f"\n[bold yellow]► Department KPI Report — ID {dept_id}[/bold yellow]")
        run(f"""
            SELECT
                dept.name,
                COUNT(DISTINCT a.patient_id)          AS unique_patients,
                COUNT(a.id)                           AS total_admissions,
                ROUND(AVG(julianday(COALESCE(a.discharge_date,date('now')))-julianday(a.admit_date)),1) AS avg_los,
                COALESCE(SUM(b.total_amount),0)        AS total_revenue,
                ROUND(AVG(doc.rating),2)               AS avg_doctor_rating,
                COUNT(DISTINCT doc.id)                 AS doctor_count
            FROM departments dept
            LEFT JOIN admissions a   ON a.department_id = dept.id
            LEFT JOIN billing    b   ON b.admission_id  = a.id
            LEFT JOIN doctors    doc ON doc.department_id = dept.id
            WHERE dept.id = {dept_id}
            GROUP BY dept.id
        """, "Department KPIs")

    patient_360(1)
    patient_360(42)
    dept_kpi(1)
    dept_kpi(6)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()
    console.print(Panel(
        "[bold white]HOSPITAL MANAGEMENT SYSTEM[/bold white]\n"
        "[cyan]SQL Queries Showcase — Aggregations · JOINs · CTEs · Window Functions · Subqueries[/cyan]",
        title="[bold magenta]HMS SQL ENGINE[/bold magenta]",
        border_style="magenta"
    ))

    section_basic()
    section_joins()
    section_ctes()
    section_window()
    section_subqueries()
    section_advanced()
    section_procedures()

    console.print("\n[bold green]✅  All SQL sections executed successfully![/bold green]\n")
