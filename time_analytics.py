"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   HOSPITAL MANAGEMENT SYSTEM — TIME-BASED ANALYTICS                        ║
║   Query analytical data for any date range, month, year, or period         ║
╚══════════════════════════════════════════════════════════════════════════════╝

USAGE:
------
Interactive menu:
    python time_analytics.py

Command line shortcuts:
    python time_analytics.py today
    python time_analytics.py week
    python time_analytics.py month
    python time_analytics.py year
    python time_analytics.py range 2025-01-01 2025-06-30
    python time_analytics.py custom 2026-06
    python time_analytics.py custom 2025
"""

import sys, os
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import sqlite3
import pandas as pd
import numpy as np
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich.rule    import Rule
from rich         import box
from database     import DB_PATH

console = Console()


# ── DB helper ─────────────────────────────────────────────────────────────────

def q(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    df   = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


# ── Pretty print ──────────────────────────────────────────────────────────────

def show(df, title=""):
    if title:
        console.print(f"\n[bold cyan]── {title}[/bold cyan]")
    if df is None or df.empty:
        console.print("  [yellow](no data for this period)[/yellow]")
        return
    t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta",
              show_edge=False, highlight=True)
    for col in df.columns:
        t.add_column(str(col), overflow="fold")
    for _, row in df.iterrows():
        t.add_row(*[
            f"₹{v:,.2f}" if col.lower() in ("revenue","amount","total","collected","pending","avg_bill","salary")
            else f"{v:.1f}" if isinstance(v, float)
            else ("—" if v is None else str(v))
            for col, v in zip(df.columns, row)
        ])
    console.print(t)


def kpi_panel(title, data: dict, color="cyan"):
    """Show a row of KPI values in a panel."""
    lines = "  ".join(
        f"[bold {color}]{v}[/bold {color}] [dim]{k}[/dim]"
        for k, v in data.items()
    )
    console.print(Panel(lines, title=f"[bold]{title}[/bold]",
                        border_style=color, expand=False))


# ══════════════════════════════════════════════════════════════════════════════
# CORE ANALYTICS FUNCTION — all reports for a given date range
# ══════════════════════════════════════════════════════════════════════════════

def analyse(start: str, end: str, label: str = ""):
    """
    Run all analytical reports for admissions/billing/appointments
    between start and end dates (inclusive). Dates in YYYY-MM-DD format.
    """
    label = label or f"{start}  →  {end}"
    console.print(Rule(f"[bold yellow]📅 Analytics: {label}[/bold yellow]"))

    # ── 1. SUMMARY KPIs ───────────────────────────────────────────────────────
    adm = q("""
        SELECT COUNT(*)                                                     AS total_admissions,
               COALESCE(SUM(CASE WHEN discharge_date IS NULL     THEN 1 ELSE 0 END), 0) AS still_admitted,
               COALESCE(SUM(CASE WHEN discharge_date IS NOT NULL THEN 1 ELSE 0 END), 0) AS discharged,
               COALESCE(ROUND(AVG(julianday(COALESCE(discharge_date,date('now')))
                       - julianday(admit_date)), 1), 0)                     AS avg_los_days
        FROM admissions
        WHERE admit_date BETWEEN ? AND ?
    """, (start, end)).iloc[0]

    bil = q("""
        SELECT COALESCE(COUNT(*), 0)                       AS total_bills,
               COALESCE(ROUND(SUM(total_amount),2), 0)     AS total_billed,
               COALESCE(ROUND(SUM(paid_amount),2), 0)      AS collected,
               COALESCE(ROUND(SUM(total_amount - paid_amount),2), 0) AS pending,
               COALESCE(ROUND(AVG(total_amount),2), 0)     AS avg_bill,
               COALESCE(ROUND(SUM(paid_amount)*100.0/NULLIF(SUM(total_amount),0),1), 0) AS collection_pct
        FROM billing
        WHERE bill_date BETWEEN ? AND ?
    """, (start, end)).iloc[0]

    new_pts = q("""
        SELECT COUNT(*) AS new_patients
        FROM patients WHERE registered_on BETWEEN ? AND ?
    """, (start, end)).iloc[0]["new_patients"]

    appts = q("""
        SELECT COALESCE(COUNT(*), 0) AS total,
               COALESCE(SUM(CASE WHEN status='Completed'  THEN 1 ELSE 0 END), 0) AS completed,
               COALESCE(SUM(CASE WHEN status='Scheduled'  THEN 1 ELSE 0 END), 0) AS scheduled,
               COALESCE(SUM(CASE WHEN status='Cancelled'  THEN 1 ELSE 0 END), 0) AS cancelled
        FROM appointments WHERE appt_date BETWEEN ? AND ?
    """, (start, end)).iloc[0]

    kpi_panel("📊 Period Summary", {
        "Admissions":     int(adm["total_admissions"]),
        "Discharged":     int(adm["discharged"]),
        "Still Admitted": int(adm["still_admitted"]),
        "Avg LOS":        f"{adm['avg_los_days']} days",
        "New Patients":   int(new_pts),
        "Appointments":   int(appts["total"]),
    }, color="cyan")

    kpi_panel("💰 Billing Summary", {
        "Total Billed":    f"₹{bil['total_billed']:,.0f}",
        "Collected":       f"₹{bil['collected']:,.0f}",
        "Pending":         f"₹{bil['pending']:,.0f}",
        "Avg Bill":        f"₹{bil['avg_bill']:,.0f}",
        "Collection Rate": f"{bil['collection_pct']}%",
        "Total Bills":     int(bil["total_bills"]),
    }, color="green")

    # ── 2. REVENUE BY MONTH (for multi-month ranges) ──────────────────────────
    show(q("""
        SELECT strftime('%Y-%m', bill_date) AS month,
               COUNT(*)                    AS bills,
               ROUND(SUM(total_amount),2)  AS revenue,
               ROUND(SUM(paid_amount),2)   AS collected,
               ROUND(SUM(total_amount-paid_amount),2) AS pending
        FROM billing WHERE bill_date BETWEEN ? AND ?
        GROUP BY month ORDER BY month
    """, (start, end)), "💰 Revenue by Month")

    # ── 3. ADMISSIONS BY DEPARTMENT ───────────────────────────────────────────
    show(q("""
        SELECT d.name AS department,
               COUNT(a.id)   AS admissions,
               ROUND(AVG(julianday(COALESCE(a.discharge_date,date('now')))
                       - julianday(a.admit_date)),1) AS avg_los,
               ROUND(SUM(b.total_amount),2)          AS revenue
        FROM admissions a
        JOIN departments d ON d.id = a.department_id
        LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.admit_date BETWEEN ? AND ?
        GROUP BY d.name ORDER BY admissions DESC
    """, (start, end)), "🏥 Admissions by Department")

    # ── 4. TOP DIAGNOSES ──────────────────────────────────────────────────────
    show(q("""
        SELECT diagnosis,
               COUNT(*)  AS cases,
               ROUND(AVG(julianday(COALESCE(discharge_date,date('now')))
                       - julianday(admit_date)),1) AS avg_los,
               SUM(CASE WHEN severity='Critical' THEN 1 ELSE 0 END) AS critical_cases
        FROM admissions
        WHERE admit_date BETWEEN ? AND ?
        GROUP BY diagnosis ORDER BY cases DESC LIMIT 10
    """, (start, end)), "🔬 Top Diagnoses")

    # ── 5. SEVERITY BREAKDOWN ─────────────────────────────────────────────────
    show(q("""
        SELECT severity,
               COUNT(*) AS cases,
               ROUND(COUNT(*)*100.0/(SELECT COUNT(*) FROM admissions
                     WHERE admit_date BETWEEN ? AND ?), 1) AS pct
        FROM admissions
        WHERE admit_date BETWEEN ? AND ?
        GROUP BY severity ORDER BY cases DESC
    """, (start, end, start, end)), "⚠️ Severity Breakdown")

    # ── 6. DOCTOR PERFORMANCE ─────────────────────────────────────────────────
    show(q("""
        SELECT doc.name AS doctor, doc.specialization,
               COUNT(a.id)  AS admissions,
               ROUND(SUM(b.total_amount),2)  AS revenue,
               ROUND(AVG(julianday(COALESCE(a.discharge_date,date('now')))
                       - julianday(a.admit_date)),1) AS avg_los
        FROM admissions a
        JOIN doctors doc ON doc.id = a.doctor_id
        LEFT JOIN billing b ON b.admission_id = a.id
        WHERE a.admit_date BETWEEN ? AND ?
        GROUP BY doc.id ORDER BY admissions DESC LIMIT 10
    """, (start, end)), "⭐ Top Doctors (by Admissions)")

    # ── 7. PAYMENT MODE SPLIT ─────────────────────────────────────────────────
    show(q("""
        SELECT payment_mode,
               COUNT(*)                   AS transactions,
               ROUND(SUM(paid_amount),2)  AS amount_collected,
               ROUND(SUM(paid_amount)*100.0/NULLIF(SUM(SUM(paid_amount)) OVER (),0),1) AS pct
        FROM billing WHERE bill_date BETWEEN ? AND ?
        GROUP BY payment_mode ORDER BY amount_collected DESC
    """, (start, end)), "💳 Payment Mode Split")

    # ── 8. APPOINTMENT STATS ──────────────────────────────────────────────────
    show(q("""
        SELECT status,
               COUNT(*) AS count,
               ROUND(COUNT(*)*100.0/(SELECT COUNT(*) FROM appointments
                     WHERE appt_date BETWEEN ? AND ?),1) AS pct
        FROM appointments WHERE appt_date BETWEEN ? AND ?
        GROUP BY status ORDER BY count DESC
    """, (start, end, start, end)), "📅 Appointment Status")

    # ── 9. NEW PATIENTS ───────────────────────────────────────────────────────
    show(q("""
        SELECT strftime('%Y-%m', registered_on) AS month,
               COUNT(*) AS new_patients,
               SUM(CASE WHEN gender='Male'   THEN 1 ELSE 0 END) AS male,
               SUM(CASE WHEN gender='Female' THEN 1 ELSE 0 END) AS female
        FROM patients WHERE registered_on BETWEEN ? AND ?
        GROUP BY month ORDER BY month
    """, (start, end)), "🧑‍⚕️ New Patient Registrations by Month")

    # ── 10. LAB TEST SUMMARY ──────────────────────────────────────────────────
    show(q("""
        SELECT test_name,
               COUNT(*)            AS tests_done,
               ROUND(SUM(cost),2)  AS revenue,
               SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) AS completed,
               SUM(CASE WHEN status='Pending'   THEN 1 ELSE 0 END) AS pending
        FROM lab_tests WHERE test_date BETWEEN ? AND ?
        GROUP BY test_name ORDER BY tests_done DESC
    """, (start, end)), "🧪 Lab Tests")

    console.print(Rule(f"[dim]End of report: {label}[/dim]"))


# ══════════════════════════════════════════════════════════════════════════════
# PRESET PERIOD HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _today():
    from datetime import date
    return date.today().strftime("%Y-%m-%d")

def _days_ago(n):
    from datetime import date, timedelta
    return (date.today() - timedelta(days=n)).strftime("%Y-%m-%d")

def analyse_today():
    t = _today()
    analyse(t, t, "Today")

def analyse_last_7_days():
    analyse(_days_ago(6), _today(), "Last 7 Days")

def analyse_last_30_days():
    analyse(_days_ago(29), _today(), "Last 30 Days")

def analyse_this_month():
    from datetime import date
    today = date.today()
    start = today.replace(day=1).strftime("%Y-%m-%d")
    end   = today.strftime("%Y-%m-%d")
    analyse(start, end, f"This Month ({today.strftime('%B %Y')})")

def analyse_last_month():
    from datetime import date
    import calendar
    today = date.today()
    first_this = today.replace(day=1)
    last_prev  = first_this - __import__("datetime").timedelta(days=1)
    start = last_prev.replace(day=1).strftime("%Y-%m-%d")
    end   = last_prev.strftime("%Y-%m-%d")
    analyse(start, end, f"Last Month ({last_prev.strftime('%B %Y')})")

def analyse_last_3_months():
    analyse(_days_ago(89), _today(), "Last 3 Months")

def analyse_last_6_months():
    analyse(_days_ago(179), _today(), "Last 6 Months")

def analyse_this_year():
    from datetime import date
    y = date.today().year
    analyse(f"{y}-01-01", f"{y}-12-31", f"Year {y}")

def analyse_year(year: int):
    analyse(f"{year}-01-01", f"{year}-12-31", f"Year {year}")

def analyse_month(year_month: str):
    """year_month = 'YYYY-MM'"""
    import calendar
    y, m = int(year_month[:4]), int(year_month[5:7])
    last_day = calendar.monthrange(y, m)[1]
    start = f"{y}-{m:02d}-01"
    end   = f"{y}-{m:02d}-{last_day:02d}"
    import datetime
    label = datetime.date(y, m, 1).strftime("%B %Y")
    analyse(start, end, label)

def analyse_quarter(year: int, quarter: int):
    """quarter = 1,2,3,4"""
    starts = {1:"01-01", 2:"04-01", 3:"07-01", 4:"10-01"}
    ends   = {1:"03-31", 2:"06-30", 3:"09-30", 4:"12-31"}
    analyse(f"{year}-{starts[quarter]}", f"{year}-{ends[quarter]}",
            f"Q{quarter} {year}")


# ══════════════════════════════════════════════════════════════════════════════
# INTERACTIVE MENU
# ══════════════════════════════════════════════════════════════════════════════

def interactive_menu():
    while True:
        console.print(Panel(
            "[bold cyan] 1[/bold cyan]  Today\n"
            "[bold cyan] 2[/bold cyan]  Last 7 days\n"
            "[bold cyan] 3[/bold cyan]  Last 30 days\n"
            "[bold cyan] 4[/bold cyan]  This month\n"
            "[bold cyan] 5[/bold cyan]  Last month\n"
            "[bold cyan] 6[/bold cyan]  Last 3 months\n"
            "[bold cyan] 7[/bold cyan]  Last 6 months\n"
            "[bold cyan] 8[/bold cyan]  This year\n"
            "[bold cyan] 9[/bold cyan]  Specific year          [dim](e.g. 2025)[/dim]\n"
            "[bold cyan]10[/bold cyan]  Specific month         [dim](e.g. 2025-11)[/dim]\n"
            "[bold cyan]11[/bold cyan]  Specific quarter       [dim](e.g. 2025 Q3)[/dim]\n"
            "[bold cyan]12[/bold cyan]  Custom date range      [dim](e.g. 2025-01-01 to 2025-06-30)[/dim]\n"
            "[bold cyan] 0[/bold cyan]  Exit",
            title="[bold yellow]🏥 HMS — TIME-BASED ANALYTICS[/bold yellow]",
            border_style="yellow"
        ))

        choice = console.input("[bold yellow]Choose a period: [/bold yellow]").strip()

        if   choice == "1":  analyse_today()
        elif choice == "2":  analyse_last_7_days()
        elif choice == "3":  analyse_last_30_days()
        elif choice == "4":  analyse_this_month()
        elif choice == "5":  analyse_last_month()
        elif choice == "6":  analyse_last_3_months()
        elif choice == "7":  analyse_last_6_months()
        elif choice == "8":  analyse_this_year()

        elif choice == "9":
            yr = console.input("Enter year [dim](e.g. 2025)[/dim]: ").strip()
            if yr.isdigit():
                analyse_year(int(yr))
            else:
                console.print("[red]Invalid year.[/red]")

        elif choice == "10":
            ym = console.input("Enter month [dim](YYYY-MM, e.g. 2025-11)[/dim]: ").strip()
            try:
                analyse_month(ym)
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")

        elif choice == "11":
            yr  = console.input("Enter year [dim](e.g. 2025)[/dim]: ").strip()
            qtr = console.input("Enter quarter [dim](1 / 2 / 3 / 4)[/dim]: ").strip()
            if yr.isdigit() and qtr in ("1","2","3","4"):
                analyse_quarter(int(yr), int(qtr))
            else:
                console.print("[red]Invalid input.[/red]")

        elif choice == "12":
            start = console.input("Start date [dim](YYYY-MM-DD)[/dim]: ").strip()
            end   = console.input("End date   [dim](YYYY-MM-DD)[/dim]: ").strip()
            analyse(start, end)

        elif choice == "0":
            console.print("[green]Goodbye! 👋[/green]")
            break
        else:
            console.print("[red]Invalid option.[/red]")

        console.input("\n[dim]Press Enter to continue...[/dim]")
        console.clear()


# ══════════════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    from database import init_db
    init_db()

    if len(sys.argv) == 1:
        interactive_menu()

    elif sys.argv[1] == "today":
        analyse_today()

    elif sys.argv[1] == "week":
        analyse_last_7_days()

    elif sys.argv[1] == "month":
        analyse_this_month()

    elif sys.argv[1] == "year":
        analyse_this_year()

    elif sys.argv[1] == "range" and len(sys.argv) == 4:
        analyse(sys.argv[2], sys.argv[3])

    elif sys.argv[1] == "custom" and len(sys.argv) == 3:
        val = sys.argv[2]
        if len(val) == 7 and "-" in val:          # YYYY-MM
            analyse_month(val)
        elif len(val) == 4 and val.isdigit():      # YYYY
            analyse_year(int(val))
        else:
            console.print("[red]Use YYYY or YYYY-MM format.[/red]")

    else:
        console.print("[bold yellow]Usage:[/bold yellow]")
        console.print("  python time_analytics.py              (interactive menu)")
        console.print("  python time_analytics.py today")
        console.print("  python time_analytics.py week")
        console.print("  python time_analytics.py month")
        console.print("  python time_analytics.py year")
        console.print("  python time_analytics.py range 2025-01-01 2025-06-30")
        console.print("  python time_analytics.py custom 2025-11")
        console.print("  python time_analytics.py custom 2025")
