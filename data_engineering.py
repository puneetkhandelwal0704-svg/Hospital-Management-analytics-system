"""
╔══════════════════════════════════════════════════════════════════════════════╗
║   HOSPITAL MANAGEMENT SYSTEM — DATA ENGINEERING & NUMPY ANALYSIS           ║
║   ETL Pipeline · Statistical Analysis · NumPy · Pandas · SciPy             ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy  as np
import pandas as pd
import sqlite3
try:
    from scipy import stats
except ModuleNotFoundError:
    stats = None
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich         import box
from database     import DB_PATH, init_db, get_fact_csv_path

console = Console()


def get_fact_path():
    return get_fact_csv_path()


def load_fact_csv():
    fact_path = get_fact_path()
    if not os.path.exists(fact_path):
        raise FileNotFoundError(f"{fact_path} not found")
    sample = pd.read_csv(fact_path, nrows=0)
    parse_dates = [c for c in ["admit_date", "discharge_date", "bill_date", "registered_on"] if c in sample.columns]
    fact = pd.read_csv(fact_path, parse_dates=parse_dates)
    if "los_days" not in fact.columns and "admit_date" in fact.columns:
        fact["los_days"] = (fact["discharge_date"].fillna(pd.Timestamp.today()) - fact["admit_date"]).dt.days
    if "age_group" not in fact.columns and "age" in fact.columns:
        fact["age_group"] = pd.cut(
            fact["age"],
            bins=[0,18,30,45,60,75,100],
            labels=["<18","18-29","30-44","45-59","60-74","75+"],
        )
    for col in ["room_charges", "medicine_charges", "surgery_charges", "lab_charges"]:
        if col not in fact.columns:
            fact[col] = 0.0
    if "bill_date" not in fact.columns and "bill_month" in fact.columns:
        fact["bill_date"] = pd.to_datetime(fact["bill_month"].astype(str) + "-01", errors="coerce")
    if "bill_quarter" not in fact.columns and "bill_month" in fact.columns:
        fact["bill_quarter"] = (fact["bill_month"].astype(str).str[:4] + "Q" + fact["bill_month"].astype(str).str[-1])
    if "registered_on" not in fact.columns and "admit_date" in fact.columns:
        fact["registered_on"] = fact["admit_date"]
    if "payment_mode" not in fact.columns:
        fact["payment_mode"] = "Unknown"
    if "status" not in fact.columns:
        fact["status"] = "Unknown"
    return fact


def load_fact():
    fact_path = get_fact_path()
    if os.path.exists(fact_path):
        console.print(f"\n[yellow]LOAD: Using existing dataset {fact_path} as source[/yellow]")
        return load_fact_csv()
    return None


def qdf(sql):
    conn = sqlite3.connect(DB_PATH)
    df   = pd.read_sql_query(sql, conn)
    conn.close()
    return df

def show_df(df, title, max_rows=12):
    console.print(f"\n[bold cyan]── {title}[/bold cyan]")
    t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
    for col in df.columns:
        t.add_column(str(col), overflow="fold")
    for _, row in df.head(max_rows).iterrows():
        t.add_row(*[f"{v:.2f}" if isinstance(v, float) else str(v) for v in row])
    console.print(t)

def divider(title):
    console.print(Panel(f"[bold green]{title}[/bold green]", expand=False))


# ══════════════════════════════════════════════════════════════════════════════
# MODULE 1 — ETL PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

def etl_pipeline():
    divider("MODULE 1 — ETL PIPELINE (Extract → Transform → Load)")

    fact = load_fact()
    if fact is not None:
        console.print(f"  fact_admissions.csv loaded: {len(fact):>5} rows × {len(fact.columns)} cols")
        return fact

    # ── EXTRACT ───────────────────────────────────────────────────────────────
    console.print("\n[yellow]EXTRACT: Loading raw tables from SQLite...[/yellow]")
    patients    = qdf("SELECT * FROM patients")
    admissions  = qdf("SELECT * FROM admissions")
    billing     = qdf("SELECT * FROM billing")
    doctors     = qdf("SELECT * FROM doctors")
    departments = qdf("SELECT * FROM departments")
    lab_tests   = qdf("SELECT * FROM lab_tests")

    console.print(f"  patients   : {len(patients):>5} rows × {len(patients.columns)} cols")
    console.print(f"  admissions : {len(admissions):>5} rows × {len(admissions.columns)} cols")
    console.print(f"  billing    : {len(billing):>5} rows × {len(billing.columns)} cols")
    console.print(f"  doctors    : {len(doctors):>5} rows × {len(doctors.columns)} cols")
    console.print(f"  lab_tests  : {len(lab_tests):>5} rows × {len(lab_tests.columns)} cols")

    # ── TRANSFORM ─────────────────────────────────────────────────────────────
    console.print("\n[yellow]TRANSFORM: Cleaning, enriching, feature engineering...[/yellow]")

    # T1: Date parsing
    admissions["admit_date"]     = pd.to_datetime(admissions["admit_date"])
    admissions["discharge_date"] = pd.to_datetime(admissions["discharge_date"])
    admissions["los_days"]       = (
        admissions["discharge_date"].fillna(pd.Timestamp.today()) - admissions["admit_date"]
    ).dt.days
    billing["bill_date"]         = pd.to_datetime(billing["bill_date"])
    patients["registered_on"]    = pd.to_datetime(patients["registered_on"])

    # T2: Derived columns
    billing["pending_amount"]    = billing["total_amount"] - billing["paid_amount"]
    billing["collection_rate"]   = (billing["paid_amount"] / billing["total_amount"] * 100).round(1)
    billing["bill_month"]        = billing["bill_date"].dt.to_period("M").astype(str)
    billing["bill_quarter"]      = billing["bill_date"].dt.to_period("Q").astype(str)

    # T3: Age bins
    patients["age_group"] = pd.cut(
        patients["age"],
        bins=[0,18,30,45,60,75,100],
        labels=["<18","18-29","30-44","45-59","60-74","75+"]
    )

    # T4: Merge master fact table
    fact = (
        admissions
        .merge(patients[["id","name","age","gender","blood_type","age_group","registered_on"]], left_on="patient_id", right_on="id", suffixes=("","_p"))
        .merge(doctors[["id","name","specialization","rating","experience_yrs"]],  left_on="doctor_id",  right_on="id", suffixes=("","_doc"))
        .merge(departments[["id","name"]],                                          left_on="department_id", right_on="id", suffixes=("","_dept"))
        .merge(billing[["admission_id","total_amount","paid_amount","pending_amount","collection_rate","bill_date","bill_month","bill_quarter","payment_mode","status","room_charges","medicine_charges","surgery_charges","lab_charges"]],
               left_on="id", right_on="admission_id", how="left")
    )
    fact.rename(columns={"name":"patient","name_doc":"doctor","name_dept":"department"}, inplace=True)

    console.print(f"  ✔ Fact table built: {len(fact)} rows × {len(fact.columns)} cols")

    # T5: Null audit
    null_report = fact.isnull().sum()
    null_report = null_report[null_report > 0]
    if len(null_report):
        console.print(f"  ✔ Null values detected: {dict(null_report)}")
    else:
        console.print("  ✔ No unexpected nulls in key columns")

    # ── LOAD ──────────────────────────────────────────────────────────────────
    console.print("\n[yellow]LOAD: Writing transformed data back to SQLite as analytics views...[/yellow]")
    conn = sqlite3.connect(DB_PATH)

    # Save transformed fact table as CSV
    fact.to_csv(get_fact_path(), index=False)

    # Create summary view
    monthly_summary = (
        billing.groupby("bill_month")
        .agg(total_billed=("total_amount","sum"),
             collected=("paid_amount","sum"),
             bill_count=("total_amount","count"))
        .reset_index()
    )
    monthly_summary.to_sql("v_monthly_revenue", conn, if_exists="replace", index=False)
    conn.close()
    console.print("  ✔ fact_admissions.csv saved")
    console.print("  ✔ v_monthly_revenue view created in SQLite")

    return fact


# ══════════════════════════════════════════════════════════════════════════════
# MODULE 2 — NUMPY DEEP ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════

def numpy_deep_analysis():
    divider("MODULE 2 — NUMPY DEEP STATISTICAL ANALYSIS")

    if os.path.exists(get_fact_path()):
        fact = load_fact_csv()
        billing = fact[["total_amount","paid_amount","room_charges","medicine_charges","surgery_charges","lab_charges"]].copy()
        adm     = fact[["los_days","severity"]].rename(columns={"los_days":"los"}).copy()
    else:
        billing = qdf("SELECT total_amount, paid_amount, room_charges, medicine_charges, surgery_charges, lab_charges FROM billing")
        adm     = qdf("""
            SELECT julianday(COALESCE(discharge_date,date('now')))-julianday(admit_date) AS los,
                   severity
            FROM admissions
        """)

    arr = billing["total_amount"].values
    los = adm["los"].values

    console.print("\n[bold cyan]── Billing Amount — Full Distribution Report[/bold cyan]")
    rows = [
        ("N (bills)",          f"{len(arr):,}"),
        ("Sum",                f"₹{arr.sum():,.0f}"),
        ("Mean",               f"₹{np.mean(arr):,.2f}"),
        ("Median",             f"₹{np.median(arr):,.2f}"),
        ("Std Dev",            f"₹{np.std(arr):,.2f}"),
        ("Variance",           f"₹²{np.var(arr):,.0f}"),
        ("Min",                f"₹{np.min(arr):,.2f}"),
        ("Max",                f"₹{np.max(arr):,.2f}"),
        ("Range",              f"₹{np.ptp(arr):,.2f}"),
        ("P10",                f"₹{np.percentile(arr,10):,.2f}"),
        ("P25 (Q1)",           f"₹{np.percentile(arr,25):,.2f}"),
        ("P50 (Q2)",           f"₹{np.percentile(arr,50):,.2f}"),
        ("P75 (Q3)",           f"₹{np.percentile(arr,75):,.2f}"),
        ("P90",                f"₹{np.percentile(arr,90):,.2f}"),
        ("P95",                f"₹{np.percentile(arr,95):,.2f}"),
        ("IQR",                f"₹{np.percentile(arr,75)-np.percentile(arr,25):,.2f}"),
        ("Skewness",           f"{stats.skew(arr):.4f}" if stats is not None else f"{((np.mean((arr-np.mean(arr))/np.std(arr))**3) if np.std(arr) else 0):.4f}"),
        ("Kurtosis",           f"{stats.kurtosis(arr):.4f}" if stats is not None else f"{((np.mean(((arr-np.mean(arr))/np.std(arr))**4)-3) if np.std(arr) else 0):.4f}"),
        ("Coeff of Variation", f"{np.std(arr)/np.mean(arr)*100:.1f}%"),
    ]
    t = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
    t.add_column("Metric", style="cyan"); t.add_column("Value", style="white")
    for k, v in rows: t.add_row(k, v)
    console.print(t)

    console.print("\n[bold cyan]── Length of Stay Analysis[/bold cyan]")
    for sev in ["Low","Moderate","High","Critical"]:
        sub = adm[adm["severity"]==sev]["los"].values
        if len(sub):
            console.print(
                f"  [yellow]{sev:<10}[/yellow]  "
                f"n={len(sub):>3}  "
                f"mean={np.mean(sub):.1f}d  "
                f"median={np.median(sub):.1f}d  "
                f"std={np.std(sub):.1f}  "
                f"max={np.max(sub):.0f}d"
            )

    console.print("\n[bold cyan]── Correlation Matrix (Billing Components)[/bold cyan]")
    cols = ["total_amount","room_charges","medicine_charges","surgery_charges","lab_charges"]
    mat  = billing[cols].values.T
    corr = np.corrcoef(mat)
    t2   = Table(box=box.SIMPLE_HEAVY, header_style="bold magenta", show_edge=False)
    t2.add_column("", style="cyan")
    for c in cols: t2.add_column(c[:10], style="white")
    for i, c in enumerate(cols):
        t2.add_row(c[:10], *[f"{corr[i,j]:.2f}" for j in range(len(cols))])
    console.print(t2)

    console.print("\n[bold cyan]── Z-Score Outlier Detection (Billing > |z|=2.5)[/bold cyan]")
    if stats is not None:
        z_scores = np.abs(stats.zscore(arr))
        outliers = billing[z_scores > 2.5]
        console.print(f"  Found {len(outliers)} outlier bills (z > 2.5)")
        console.print(f"  Outlier range: ₹{outliers['total_amount'].min():,.0f} – ₹{outliers['total_amount'].max():,.0f}")
    else:
        console.print("  [yellow]SciPy not installed; outlier detection skipped.[/yellow]")

    console.print("\n[bold cyan]── Revenue Charge Component Breakdown (NumPy)[/bold cyan]")
    for col in ["room_charges","medicine_charges","surgery_charges","lab_charges"]:
        vals = billing[col].values
        console.print(
            f"  [yellow]{col:<22}[/yellow]  "
            f"sum=₹{vals.sum():>12,.0f}  "
            f"mean=₹{vals.mean():>8,.0f}  "
            f"pct={vals.sum()/arr.sum()*100:.1f}%"
        )

    # Linear regression: LOS → bill amount
    console.print("\n[bold cyan]── Linear Regression: Length of Stay → Bill Amount[/bold cyan]")
    if os.path.exists(get_fact_path()):
        fact = load_fact_csv()
        reg_df = fact[["los_days","total_amount","severity"]].dropna()
        if stats is not None and len(reg_df):
            slope, intercept, r, p, se = stats.linregress(reg_df["los_days"].values, reg_df["total_amount"].values)
            console.print(f"  Slope     : ₹{slope:,.2f} per extra day")
            console.print(f"  Intercept : ₹{intercept:,.2f} (base cost)")
            console.print(f"  R²        : {r**2:.4f}")
            console.print(f"  p-value   : {p:.4e}")
            console.print(f"  Std Error : {se:.4f}")

            hs = reg_df[reg_df["severity"]=="High"]["total_amount"].values
            ls = reg_df[reg_df["severity"]=="Low"]["total_amount"].values
            if len(hs) and len(ls):
                t_stat, p_val = stats.ttest_ind(hs, ls)
                console.print(f"  High severity mean : ₹{np.mean(hs):,.0f}")
                console.print(f"  Low  severity mean : ₹{np.mean(ls):,.0f}")
                console.print(f"  t-statistic        : {t_stat:.4f}")
                console.print(f"  p-value            : {p_val:.4e} {'✅ Significant' if p_val<0.05 else '⚠ Not significant'}")
            else:
                console.print("  [yellow]Not enough severity data for t-test.[/yellow]")
        elif stats is None:
            console.print("  [yellow]SciPy not installed; regression and t-test skipped.[/yellow]")
        else:
            console.print("  [yellow]Not enough data available for regression analysis.[/yellow]")
    else:
        if stats is not None:
            merged = qdf("""
                SELECT b.total_amount,
                       julianday(COALESCE(a.discharge_date,date('now')))-julianday(a.admit_date) AS los
                FROM billing b JOIN admissions a ON b.admission_id = a.id
            """).dropna()
            slope, intercept, r, p, se = stats.linregress(merged["los"].values, merged["total_amount"].values)
            console.print(f"  Slope     : ₹{slope:,.2f} per extra day")
            console.print(f"  Intercept : ₹{intercept:,.2f} (base cost)")
            console.print(f"  R²        : {r**2:.4f}")
            console.print(f"  p-value   : {p:.4e}")
            console.print(f"  Std Error : {se:.4f}")

            hs = qdf("SELECT b.total_amount FROM billing b JOIN admissions a ON b.admission_id=a.id WHERE a.severity='High'")["total_amount"].values
            ls = qdf("SELECT b.total_amount FROM billing b JOIN admissions a ON b.admission_id=a.id WHERE a.severity='Low'")["total_amount"].values
            t_stat, p_val = stats.ttest_ind(hs, ls)
            console.print(f"  High severity mean : ₹{np.mean(hs):,.0f}")
            console.print(f"  Low  severity mean : ₹{np.mean(ls):,.0f}")
            console.print(f"  t-statistic        : {t_stat:.4f}")
            console.print(f"  p-value            : {p_val:.4e} {'✅ Significant' if p_val<0.05 else '⚠ Not significant'}")
        else:
            console.print("  [yellow]SciPy not installed; regression and t-test skipped.[/yellow]")

# ══════════════════════════════════════════════════════════════════════════════
# MODULE 3 — PANDAS ADVANCED DATA ENGINEERING
# ══════════════════════════════════════════════════════════════════════════════

def pandas_analysis():
    divider("MODULE 3 — PANDAS ADVANCED DATA ENGINEERING")

    if os.path.exists(get_fact_path()):
        fact = load_fact_csv()
        billing = fact.copy()
        admissions = fact.copy()
        patient_cols = [c for c in ["patient_id","patient","age","gender","blood_type","registered_on","age_group"] if c in fact.columns]
        patients = fact[patient_cols].drop_duplicates(subset=["patient_id"])
        patients = patients.rename(columns={"patient_id":"id", "patient":"name"})
        doctor_cols = [c for c in ["doctor_id","doctor","specialization","rating","experience_yrs"] if c in fact.columns]
        doctors = fact[doctor_cols].drop_duplicates(subset=["doctor_id"])
        doctors = doctors.rename(columns={"doctor_id":"id", "doctor":"name"})
        dept_cols = [c for c in ["department_id","department"] if c in fact.columns]
        departments = fact[dept_cols].drop_duplicates().rename(columns={"department_id":"id", "department":"name"})
    else:
        billing     = qdf("SELECT * FROM billing")
        admissions  = qdf("SELECT * FROM admissions")
        patients    = qdf("SELECT * FROM patients")
        doctors     = qdf("SELECT * FROM doctors")
        departments = qdf("SELECT * FROM departments")

    billing["bill_date"]      = pd.to_datetime(billing["bill_date"])
    admissions["admit_date"]  = pd.to_datetime(admissions["admit_date"])
    billing["bill_month"]     = billing["bill_date"].dt.to_period("M").astype(str)
    billing["bill_quarter"]   = billing["bill_date"].dt.to_period("Q").astype(str)
    billing["pending"]        = billing["total_amount"] - billing["paid_amount"]

    # Pivot Table: Revenue by Department × Payment Mode
    console.print("\n[bold cyan]── Pivot Table: Revenue by Dept × Quarter[/bold cyan]")
    merged = (billing
              .merge(admissions[["id","department_id"]], left_on="admission_id", right_on="id")
              .merge(departments[["id","name"]], left_on="department_id", right_on="id"))
    pivot = merged.pivot_table(
        values="total_amount", index="name", columns="bill_quarter",
        aggfunc="sum", fill_value=0
    ).round(0)
    show_df(pivot.reset_index().rename(columns={"name":"Department"}), "Revenue Pivot (Dept × Quarter)")

    # GroupBy + agg: Doctor performance
    console.print("\n[bold cyan]── Doctor Multi-Metric GroupBy[/bold cyan]")
    doc_adm = (admissions.rename(columns={"id":"adm_id"})
               .merge(doctors[["id","name","specialization","rating"]], left_on="doctor_id", right_on="id")
               .merge(billing[["admission_id","total_amount"]], left_on="adm_id", right_on="admission_id", how="left")
               .groupby(["name","specialization","rating"])
               .agg(
                   admissions=("adm_id","count"),
                   total_revenue=("total_amount","sum"),
                   avg_bill=("total_amount","mean")
               ).reset_index()
               .sort_values("total_revenue", ascending=False)
               .head(10))
    show_df(doc_adm, "Top 10 Doctors by Revenue Generated")

    # Rolling + cumulative
    console.print("\n[bold cyan]── Monthly Revenue with Rolling Avg & Cumulative[/bold cyan]")
    monthly = (billing.groupby("bill_month")
               .agg(revenue=("total_amount","sum"), bills=("id","count"))
               .reset_index()
               .sort_values("bill_month"))
    monthly["rolling_3m"]   = monthly["revenue"].rolling(3, min_periods=1).mean().round(0)
    monthly["cumulative"]   = monthly["revenue"].cumsum().round(0)
    monthly["mom_growth_%"] = monthly["revenue"].pct_change().mul(100).round(1)
    show_df(monthly.tail(12), "Monthly Revenue Trend (Rolling + Cumulative + MoM%)")

    # Age group × severity cross-tab
    console.print("\n[bold cyan]── Cross-tabulation: Age Group × Severity[/bold cyan]")
    patients["age_group"] = pd.cut(patients["age"], bins=[0,18,35,55,100],
                                    labels=["<18","18-34","35-54","55+"])
    adm_p = admissions.merge(patients[["id","age_group"]], left_on="patient_id", right_on="id")
    xtab  = pd.crosstab(adm_p["age_group"], adm_p["severity"], margins=True)
    show_df(xtab.reset_index(), "Cross-tab: Age Group × Severity")

    # Describe for all numeric billing cols
    console.print("\n[bold cyan]── Full Describe() on Billing Table[/bold cyan]")
    desc = billing[["total_amount","paid_amount","room_charges","medicine_charges",
                    "surgery_charges","lab_charges"]].describe().round(2)
    show_df(desc.reset_index(), "Billing Numeric Summary (describe)")

    # Data quality report
    console.print("\n[bold cyan]── Data Quality Report[/bold cyan]")
    for name, df in [("patients",patients),("admissions",admissions),("billing",billing)]:
        nulls  = df.isnull().sum().sum()
        dups   = df.duplicated().sum()
        console.print(
            f"  [yellow]{name:<14}[/yellow]  rows={len(df):>5}  "
            f"nulls={nulls:>4}  duplicates={dups:>3}  "
            f"memory={df.memory_usage(deep=True).sum()/1024:.1f}KB"
        )


# ══════════════════════════════════════════════════════════════════════════════
# MODULE 4 — BUSINESS INTELLIGENCE REPORTS
# ══════════════════════════════════════════════════════════════════════════════

def bi_reports():
    divider("MODULE 4 — BUSINESS INTELLIGENCE REPORTS")

    # KPI Scorecard
    console.print("\n[bold cyan]── Hospital KPI Scorecard[/bold cyan]")
    if os.path.exists(get_fact_path()):
        fact = load_fact_csv()
        total_patients = int(fact["patient_id"].nunique())
        total_doctors = int(fact["doctor_id"].nunique())
        departments   = int(fact["department"].nunique())
        active_admissions = int(fact["discharge_date"].isna().sum())
        total_revenue_lakhs = round(fact["total_amount"].sum() / 1e5, 2)
        collection_rate_pct = round(fact["paid_amount"].sum() * 100.0 / fact["total_amount"].sum(), 1)
        avg_los_days = round(fact["los_days"].mean(), 2)
        avg_doctor_rating = round(fact["rating"].mean(), 2)
        completed_appointments = 0
        low_stock_items = 0
        kpi = pd.Series({
            "total_patients": total_patients,
            "total_doctors": total_doctors,
            "departments": departments,
            "active_admissions": active_admissions,
            "total_revenue_lakhs": total_revenue_lakhs,
            "collection_rate_pct": collection_rate_pct,
            "avg_los_days": avg_los_days,
            "avg_doctor_rating": avg_doctor_rating,
            "completed_appointments": completed_appointments,
            "low_stock_items": low_stock_items,
        })
    else:
        kpi_sql = """
            SELECT
                (SELECT COUNT(*) FROM patients)      AS total_patients,
                (SELECT COUNT(*) FROM doctors)       AS total_doctors,
                (SELECT COUNT(*) FROM departments)   AS departments,
                (SELECT COUNT(*) FROM admissions WHERE discharge_date IS NULL) AS active_admissions,
                (SELECT ROUND(SUM(total_amount)/1e5,2) FROM billing)           AS total_revenue_lakhs,
                (SELECT ROUND(SUM(paid_amount)*100.0/SUM(total_amount),1) FROM billing) AS collection_rate_pct,
                (SELECT ROUND(AVG(julianday(COALESCE(discharge_date,date('now')))-julianday(admit_date)),2)
                 FROM admissions)                    AS avg_los_days,
                (SELECT ROUND(AVG(rating),2) FROM doctors) AS avg_doctor_rating,
                (SELECT COUNT(*) FROM appointments WHERE status='Completed') AS completed_appointments,
                (SELECT COUNT(*) FROM inventory WHERE quantity<=reorder_level) AS low_stock_items
        """
        kpi = qdf(kpi_sql).iloc[0]
    t = Table(box=box.DOUBLE_EDGE, header_style="bold cyan", show_edge=True, title="🏥 HMS KPI SCORECARD")
    t.add_column("KPI", style="cyan", width=30)
    t.add_column("Value", style="bold white", width=20)
    t.add_column("Status", width=15)
    kpi_rows = [
        ("Total Patients",          f"{kpi['total_patients']:,}",          "✅ Active"),
        ("Total Doctors",           f"{kpi['total_doctors']}",              "✅ Active"),
        ("Departments",             f"{kpi['departments']}",                "✅ Active"),
        ("Active Admissions",       f"{kpi['active_admissions']}",          "🟡 Monitoring"),
        ("Total Revenue (₹L)",      f"₹{kpi['total_revenue_lakhs']}L",      "✅ Target Met"),
        ("Collection Rate",         f"{kpi['collection_rate_pct']}%",       "🟡 Needs Improvement" if float(kpi['collection_rate_pct'])<80 else "✅ Good"),
        ("Avg Length of Stay",      f"{kpi['avg_los_days']} days",          "✅ Normal"),
        ("Avg Doctor Rating",       f"{kpi['avg_doctor_rating']}/5.0",      "✅ Good" if float(kpi['avg_doctor_rating'])>4 else "🟡 Moderate"),
        ("Completed Appointments",  f"{kpi['completed_appointments']:,}",   "✅ Tracked"),
        ("Low Stock Items",         f"{kpi['low_stock_items']}",            "🔴 Action Needed" if kpi['low_stock_items']>0 else "✅ OK"),
    ]
    for k, v, s in kpi_rows: t.add_row(k, v, s)
    console.print(t)


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()
    console.print(Panel(
        "[bold white]HOSPITAL MANAGEMENT SYSTEM[/bold white]\n"
        "[cyan]Data Engineering + NumPy + Pandas + SciPy + ETL Pipeline[/cyan]",
        title="[bold magenta]HMS DATA ENGINE[/bold magenta]",
        border_style="cyan"
    ))

    fact = etl_pipeline()
    numpy_deep_analysis()
    pandas_analysis()
    bi_reports()

    console.print("\n[bold green]✅  All data engineering modules completed![/bold green]\n")
