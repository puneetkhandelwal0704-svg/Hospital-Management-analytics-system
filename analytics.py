"""
Hospital Management System — Analytics Engine
All SQL queries, pandas transformations, and numpy computations
"""

import os
import sqlite3
import numpy as np
import pandas as pd
from database import get_connection, get_fact_csv_path as db_get_fact_csv_path, has_fact_csv as db_has_fact_csv


def get_fact_csv_path():
    return db_get_fact_csv_path()


def has_fact_csv():
    return db_has_fact_csv()


def load_fact_csv():
    path = get_fact_csv_path()
    if not os.path.exists(path):
        raise FileNotFoundError(f"Fact dataset not found at {path}")
    sample = pd.read_csv(path, nrows=0)
    parse_dates = [c for c in ["admit_date", "discharge_date", "bill_date", "registered_on"] if c in sample.columns]
    df = pd.read_csv(path, parse_dates=parse_dates)
    if "los_days" not in df.columns and "admit_date" in df.columns:
        df["los_days"] = (df["discharge_date"].fillna(pd.Timestamp.today()) - df["admit_date"]).dt.days
    if "age_group" not in df.columns and "age" in df.columns:
        df["age_group"] = pd.cut(
            df["age"],
            bins=[0,18,30,45,60,75,100],
            labels=["<18","18-29","30-44","45-59","60-74","75+"],
        )
    for col in ["room_charges", "medicine_charges", "surgery_charges", "lab_charges"]:
        if col not in df.columns:
            df[col] = 0.0
    if "bill_date" not in df.columns and "bill_month" in df.columns:
        df["bill_date"] = pd.to_datetime(df["bill_month"].astype(str) + "-01", errors="coerce")
    if "bill_quarter" not in df.columns and "bill_month" in df.columns:
        df["bill_quarter"] = df["bill_month"].astype(str).str[:4] + "Q" + df["bill_month"].astype(str).str[-1]
    if "registered_on" not in df.columns and "admit_date" in df.columns:
        df["registered_on"] = df["admit_date"]
    if "payment_mode" not in df.columns:
        df["payment_mode"] = "Unknown"
    if "status" not in df.columns:
        df["status"] = "Unknown"
    return df


# ─── Helper ───────────────────────────────────────────────────────────────────

def query(sql, params=()):
    conn = get_connection()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


# ─── KPI Summary ──────────────────────────────────────────────────────────────

def get_kpis():
    # Always read total_patients and total_doctors directly from the DB —
    # the fact CSV only contains patients linked to admissions, so newly
    # registered patients without admissions would be missed otherwise.
    conn = get_connection()
    total_patients = int(pd.read_sql("SELECT COUNT(*) AS n FROM patients", conn).iloc[0, 0])
    total_doctors  = int(pd.read_sql("SELECT COUNT(*) AS n FROM doctors",  conn).iloc[0, 0])
    conn.close()

    if has_fact_csv():
        fact = load_fact_csv()
        active_admits = int(fact["discharge_date"].isna().sum())
        total_revenue = float(fact["total_amount"].sum())
        collected = float(fact["paid_amount"].sum())
        pending_bills = int((fact["status"] == "Pending").sum())
        avg_rating = float(fact["rating"].mean())
    else:
        conn = get_connection()
        active_admits    = pd.read_sql("SELECT COUNT(*) AS n FROM admissions WHERE discharge_date IS NULL", conn).iloc[0,0]
        revenue_row      = pd.read_sql("SELECT SUM(total_amount) AS t, SUM(paid_amount) AS p FROM billing", conn).iloc[0]
        total_revenue    = revenue_row["t"] or 0
        collected        = revenue_row["p"] or 0
        pending_bills    = pd.read_sql("SELECT COUNT(*) AS n FROM billing WHERE status='Pending'", conn).iloc[0,0]
        avg_rating       = pd.read_sql("SELECT AVG(rating) AS r FROM doctors", conn).iloc[0,0]
        conn.close()

    today_appts = 0
    inventory_alerts = 0
    try:
        conn = get_connection()
        today_appts = pd.read_sql("SELECT COUNT(*) AS n FROM appointments WHERE appt_date=date('now')", conn).iloc[0,0]
        inventory_alerts = pd.read_sql("SELECT COUNT(*) AS n FROM inventory WHERE quantity<=reorder_level", conn).iloc[0,0]
        conn.close()
    except Exception:
        pass

    collection_rate = (collected / total_revenue * 100) if total_revenue else 0

    return {
        "total_patients":    int(total_patients),
        "total_doctors":     int(total_doctors),
        "active_admissions": int(active_admits),
        "total_revenue":     round(float(total_revenue),    2),
        "collected_revenue": round(float(collected),        2),
        "pending_bills":     int(pending_bills),
        "collection_rate":   round(collection_rate,         1),
        "avg_doctor_rating": round(float(avg_rating),       2),
        "today_appointments":int(today_appts),
        "inventory_alerts":  int(inventory_alerts),
    }


# ─── Revenue Analysis ─────────────────────────────────────────────────────────

def revenue_monthly():
    if has_fact_csv():
        fact = load_fact_csv()
        agg_dict = {
            "total":   ("total_amount","sum"),
            "collected": ("paid_amount","sum"),
        }
        for field in ["room_charges", "medicine_charges", "surgery_charges", "lab_charges"]:
            if field in fact.columns:
                agg_dict[field.replace("_charges", "")] = (field, "sum")
        df = (
            fact.groupby("bill_month", observed=True)
                .agg(**agg_dict)
                .reset_index()
                .sort_values("bill_month")
        )
        # Always rename to 'month' so charts_gen.py can use df["month"] consistently
        df = df.rename(columns={"bill_month": "month"})
        for col in ["room", "medicine", "surgery", "lab"]:
            if col not in df.columns:
                df[col] = 0.0
    else:
        df = query("""
            SELECT strftime('%Y-%m', bill_date) AS month,
                   SUM(total_amount)  AS total,
                   SUM(paid_amount)   AS collected,
                   SUM(room_charges)  AS room,
                   SUM(medicine_charges) AS medicine,
                   SUM(surgery_charges)  AS surgery,
                   SUM(lab_charges)      AS lab
            FROM billing
            GROUP BY month
            ORDER BY month
        """)
    df["pending"] = df["total"] - df["collected"]
    return df


def revenue_by_department():
    if has_fact_csv():
        fact = load_fact_csv()
        return (
            fact.groupby("department", observed=True)
                .agg(total_revenue=("total_amount","sum"),
                     collected=("paid_amount","sum"),
                     bill_count=("id","count"))
                .reset_index()
                .sort_values("total_revenue", ascending=False)
        )
    return query("""
        SELECT d.name AS department,
               SUM(b.total_amount)  AS total_revenue,
               SUM(b.paid_amount)   AS collected,
               COUNT(b.id)          AS bill_count
        FROM billing b
        JOIN admissions a ON b.admission_id = a.id
        JOIN departments d ON a.department_id = d.id
        GROUP BY d.name
        ORDER BY total_revenue DESC
    """)


def payment_mode_split():
    if has_fact_csv():
        fact = load_fact_csv()
        return (
            fact.groupby("payment_mode", observed=True)
                .agg(count=("payment_mode","size"), amount=("paid_amount","sum"))
                .reset_index()
                .sort_values("amount", ascending=False)
        )
    return query("""
        SELECT payment_mode, COUNT(*) AS count, SUM(paid_amount) AS amount
        FROM billing
        GROUP BY payment_mode
        ORDER BY amount DESC
    """)


# ─── Patient Analysis ─────────────────────────────────────────────────────────

def patient_age_distribution():
    if has_fact_csv():
        fact = load_fact_csv()
        df = fact[["age","gender"]].copy()
    else:
        df = query("SELECT age, gender FROM patients")
    bins = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
    labels = ["0-9","10-19","20-29","30-39","40-49","50-59","60-69","70-79","80+"]
    df["age_group"] = pd.cut(df["age"], bins=bins, labels=labels, right=False)
    return df.groupby(["age_group","gender"], observed=True).size().reset_index(name="count")


def patient_registrations_trend():
    if has_fact_csv():
        fact = load_fact_csv()
        if "registered_on" in fact.columns:
            df = fact.groupby(pd.to_datetime(fact["registered_on"]).dt.to_period("M")).size().reset_index(name="registrations")
            df["month"] = df["registered_on"].astype(str)
            return df[["month","registrations"]].sort_values("month")
    return query("""
        SELECT strftime('%Y-%m', registered_on) AS month, COUNT(*) AS registrations
        FROM patients
        GROUP BY month ORDER BY month
    """)


def blood_type_distribution():
    if has_fact_csv():
        fact = load_fact_csv()
        return (
            fact.groupby("blood_type", observed=True)
                .size()
                .reset_index(name="count")
                .sort_values("count", ascending=False)
        )
    return query("SELECT blood_type, COUNT(*) AS count FROM patients GROUP BY blood_type ORDER BY count DESC")


# ─── Admission Analysis ───────────────────────────────────────────────────────

def admissions_by_department():
    if has_fact_csv():
        fact = load_fact_csv()
        if "los_days" not in fact.columns:
            fact["los_days"] = (fact["discharge_date"].fillna(pd.Timestamp.today()) - fact["admit_date"]).dt.days
        return (
            fact.groupby("department", observed=True)
                .agg(admissions=("id","count"),
                     avg_los=("los_days","mean"))
                .reset_index()
                .sort_values("admissions", ascending=False)
        )
    return query("""
        SELECT d.name AS department, COUNT(a.id) AS admissions,
               AVG(julianday(COALESCE(a.discharge_date, date('now'))) - julianday(a.admit_date)) AS avg_los
        FROM admissions a
        JOIN departments d ON a.department_id = d.id
        GROUP BY d.name ORDER BY admissions DESC
    """)


def admissions_severity():
    if has_fact_csv():
        fact = load_fact_csv()
        if "los_days" not in fact.columns:
            fact["los_days"] = (fact["discharge_date"].fillna(pd.Timestamp.today()) - fact["admit_date"]).dt.days
        return (
            fact.groupby("severity", observed=True)
                .agg(count=("id","count"), avg_los=("los_days","mean"))
                .reset_index()
        )
    return query("""
        SELECT severity, COUNT(*) AS count,
               AVG(julianday(COALESCE(discharge_date, date('now'))) - julianday(admit_date)) AS avg_los
        FROM admissions GROUP BY severity
    """)


def top_diagnoses():
    if has_fact_csv():
        fact = load_fact_csv()
        if "los_days" not in fact.columns:
            fact["los_days"] = (fact["discharge_date"].fillna(pd.Timestamp.today()) - fact["admit_date"]).dt.days
        return (
            fact.groupby("diagnosis", observed=True)
                .agg(count=("id","count"), avg_los=("los_days","mean"))
                .reset_index()
                .sort_values("count", ascending=False)
                .head(10)
        )
    return query("""
        SELECT diagnosis, COUNT(*) AS count,
               AVG(julianday(COALESCE(discharge_date, date('now'))) - julianday(admit_date)) AS avg_los
        FROM admissions GROUP BY diagnosis ORDER BY count DESC LIMIT 10
    """)


def monthly_admissions():
    if has_fact_csv():
        fact = load_fact_csv()
        fact["month"] = fact["admit_date"].dt.to_period("M").astype(str)
        fact["still_admitted"] = fact["discharge_date"].isna().astype(int)
        return (
            fact.groupby("month", observed=True)
                .agg(admissions=("id","count"), still_admitted=("still_admitted","sum"))
                .reset_index()
                .sort_values("month")
        )
    return query("""
        SELECT strftime('%Y-%m', admit_date) AS month,
               COUNT(*) AS admissions,
               SUM(CASE WHEN discharge_date IS NULL THEN 1 ELSE 0 END) AS still_admitted
        FROM admissions GROUP BY month ORDER BY month
    """)


# ─── Doctor Performance ───────────────────────────────────────────────────────

def doctor_performance():
    if has_fact_csv():
        fact = load_fact_csv()
        return (
            fact.groupby(["doctor","department","specialization","rating","experience_yrs"], observed=True)
                .agg(total_admissions=("id","count"), total_revenue_generated=("total_amount","sum"))
                .reset_index()
                .sort_values("total_admissions", ascending=False)
                .head(15)
        )
    df = query("""
        SELECT doc.name, doc.specialization, doc.rating, doc.experience_yrs,
               d.name AS department,
               COUNT(a.id) AS total_admissions,
               SUM(b.total_amount) AS total_revenue_generated
        FROM doctors doc
        LEFT JOIN departments d ON doc.department_id = d.id
        LEFT JOIN admissions a  ON a.doctor_id = doc.id
        LEFT JOIN billing b     ON b.admission_id = a.id
        GROUP BY doc.id ORDER BY total_admissions DESC LIMIT 15
    """)
    return df


def department_doctor_count():
    if has_fact_csv():
        fact = load_fact_csv()
        return (
            fact.groupby("department", observed=True)
                .agg(doctors=("doctor","nunique"),
                     avg_rating=("rating","mean"),
                     avg_exp=("experience_yrs","mean"))
                .reset_index()
                .sort_values("doctors", ascending=False)
        )
    return query("""
        SELECT d.name AS department, COUNT(doc.id) AS doctors,
               AVG(doc.rating) AS avg_rating, AVG(doc.experience_yrs) AS avg_exp
        FROM departments d
        LEFT JOIN doctors doc ON doc.department_id = d.id
        GROUP BY d.name ORDER BY doctors DESC
    """)


# ─── Appointments ─────────────────────────────────────────────────────────────

def appointment_status_split():
    return query("SELECT status, COUNT(*) AS count FROM appointments GROUP BY status")


def appointments_by_day():
    return query("""
        SELECT strftime('%w', appt_date) AS weekday, COUNT(*) AS count
        FROM appointments GROUP BY weekday ORDER BY weekday
    """)


def appointments_by_timeslot():
    return query("""
        SELECT time_slot, COUNT(*) AS count FROM appointments
        WHERE status != 'Cancelled'
        GROUP BY time_slot ORDER BY time_slot
    """)


# ─── Inventory ────────────────────────────────────────────────────────────────

def inventory_status():
    df = query("SELECT item_name, category, quantity, reorder_level, unit_price FROM inventory")
    df["stock_value"]  = df["quantity"] * df["unit_price"]
    df["low_stock"]    = df["quantity"] <= df["reorder_level"]
    return df


# ─── Lab Tests ────────────────────────────────────────────────────────────────

def lab_test_summary():
    return query("""
        SELECT test_name, COUNT(*) AS total, SUM(cost) AS revenue,
               SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) AS completed
        FROM lab_tests GROUP BY test_name ORDER BY total DESC
    """)


# ─── NumPy Statistics ─────────────────────────────────────────────────────────

def numpy_stats():
    """Deep numerical analysis using NumPy"""
    if has_fact_csv():
        fact = load_fact_csv()
        arr = fact["total_amount"].values
        if "los_days" not in fact.columns:
            fact["los_days"] = (fact["discharge_date"].fillna(pd.Timestamp.today()) - fact["admit_date"]).dt.days
        los = fact["los_days"].values
        merged_total = arr
        merged_los = los
    else:
        bills = query("SELECT total_amount, paid_amount, room_charges, surgery_charges FROM billing")
        arr = bills["total_amount"].values
        los = query("""
            SELECT julianday(COALESCE(discharge_date, date('now'))) - julianday(admit_date) AS los
            FROM admissions
        """)["los"].values
        merged = query("""
            SELECT b.total_amount,
                   julianday(COALESCE(a.discharge_date, date('now'))) - julianday(a.admit_date) AS los
            FROM billing b JOIN admissions a ON b.admission_id = a.id
        """)
        merged_total = merged["total_amount"].values
        merged_los = merged["los"].values

    percentiles = np.percentile(arr, [25, 50, 75, 90, 95])
    stats = {
        "mean":    round(float(np.mean(arr)),   2),
        "median":  round(float(np.median(arr)), 2),
        "std":     round(float(np.std(arr)),    2),
        "min":     round(float(np.min(arr)),    2),
        "max":     round(float(np.max(arr)),    2),
        "p25":     round(float(percentiles[0]), 2),
        "p50":     round(float(percentiles[1]), 2),
        "p75":     round(float(percentiles[2]), 2),
        "p90":     round(float(percentiles[3]), 2),
        "p95":     round(float(percentiles[4]), 2),
        "skewness":round(float(
            np.mean(((arr - np.mean(arr)) / np.std(arr)) ** 3)
        ), 3),
    }

    stats["avg_los_days"]    = round(float(np.mean(los)), 2)
    stats["median_los_days"] = round(float(np.median(los)), 2)

    corr = np.corrcoef(merged_total, merged_los)[0, 1]
    stats["bill_los_correlation"] = round(float(corr), 3)

    return stats


if __name__ == "__main__":
    import json
    kpis = get_kpis()
    print("=== KPIs ===")
    for k, v in kpis.items():
        print(f"  {k}: {v}")
    print("\n=== NumPy Stats ===")
    ns = numpy_stats()
    for k, v in ns.items():
        print(f"  {k}: {v}")
