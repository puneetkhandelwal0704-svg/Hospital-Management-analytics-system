"""
Hospital Management System — Chart Generator
Produces publication-quality charts with matplotlib + seaborn
All charts saved to charts/ for embedding in the HTML dashboard
"""

import os, warnings, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.colors import LinearSegmentedColormap
warnings.filterwarnings("ignore")

# ── Always operate from the project root ─────────────────────────────────────
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

from analytics import (
    revenue_monthly, revenue_by_department, payment_mode_split,
    patient_age_distribution, blood_type_distribution,
    admissions_by_department, admissions_severity, top_diagnoses,
    monthly_admissions, doctor_performance, department_doctor_count,
    appointment_status_split, appointments_by_timeslot,
    inventory_status, lab_test_summary, numpy_stats,
    patient_registrations_trend, has_fact_csv, load_fact_csv, query,
)

CHARTS_DIR = os.path.join(ROOT, "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)

# ─── Design Tokens ────────────────────────────────────────────────────────────
BG       = "#0D1B2A"
CARD     = "#112233"
ACCENT1  = "#00C6FF"   # electric cyan
ACCENT2  = "#E040FB"   # violet
ACCENT3  = "#00E676"   # mint green
ACCENT4  = "#FFB300"   # amber
ACCENT5  = "#FF5252"   # coral
TEXT     = "#E8EFF7"
GRID     = "#1E3050"

PALETTE  = [ACCENT1, ACCENT2, ACCENT3, ACCENT4, ACCENT5,
            "#7C4DFF","#FF6D00","#76FF03","#00B0FF","#FF4081"]

def apply_dark_theme():
    plt.rcParams.update({
        "figure.facecolor":  BG,
        "axes.facecolor":    CARD,
        "axes.edgecolor":    GRID,
        "axes.labelcolor":   TEXT,
        "xtick.color":       TEXT,
        "ytick.color":       TEXT,
        "text.color":        TEXT,
        "grid.color":        GRID,
        "grid.linewidth":    0.6,
        "grid.alpha":        0.5,
        "font.family":       "DejaVu Sans",
        "axes.titlesize":    13,
        "axes.labelsize":    10,
        "figure.dpi":        120,
    })

apply_dark_theme()


def save(name, tight=True):
    path = os.path.join(CHARTS_DIR, f"{name}.png")
    if tight:
        plt.savefig(path, bbox_inches="tight", facecolor=BG)
    else:
        plt.savefig(path, facecolor=BG)
    plt.close("all")
    print(f"  ✔ charts/{name}.png")
    return path


# ── 1. Monthly Revenue ────────────────────────────────────────────────────────
def chart_monthly_revenue():
    df = revenue_monthly().tail(12)
    fig, ax = plt.subplots(figsize=(11, 4))

    x = np.arange(len(df))
    w = 0.35
    ax.bar(x - w/2, df["collected"]/1e5, w, label="Collected",   color=ACCENT3, alpha=0.9)
    ax.bar(x + w/2, df["pending"]/1e5,   w, label="Pending",     color=ACCENT5, alpha=0.9)
    ax.plot(x, df["total"]/1e5, "o-", color=ACCENT1, linewidth=2,
            markersize=5, label="Total Billed", zorder=5)

    ax.fill_between(x, df["total"]/1e5, alpha=0.07, color=ACCENT1)
    ax.set_xticks(x)
    ax.set_xticklabels(df["month"].str[-5:], rotation=45, fontsize=8)
    ax.set_ylabel("Amount (₹ Lakhs)")
    ax.set_title("💰  Monthly Revenue — Billed vs Collected vs Pending")
    ax.legend(facecolor=CARD, edgecolor=GRID)
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("monthly_revenue")


# ── 2. Revenue by Department ──────────────────────────────────────────────────
def chart_dept_revenue():
    df = revenue_by_department()
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = PALETTE[:len(df)]
    bars = ax.barh(df["department"], df["total_revenue"]/1e5, color=colors, edgecolor="none", height=0.6)
    for bar, v in zip(bars, df["total_revenue"]/1e5):
        ax.text(v + 0.5, bar.get_y() + bar.get_height()/2,
                f"₹{v:.1f}L", va="center", fontsize=8, color=TEXT)
    ax.set_xlabel("Revenue (₹ Lakhs)")
    ax.set_title("🏥  Revenue by Department")
    ax.invert_yaxis()
    ax.xaxis.grid(True); ax.set_axisbelow(True)
    save("dept_revenue")


# ── 3. Payment Mode Donut ─────────────────────────────────────────────────────
def chart_payment_mode():
    df = payment_mode_split()
    fig, ax = plt.subplots(figsize=(6, 5))
    wedges, texts, autotexts = ax.pie(
        df["count"], labels=df["payment_mode"],
        autopct="%1.1f%%", startangle=90,
        colors=PALETTE[:len(df)],
        wedgeprops={"width": 0.55, "edgecolor": BG, "linewidth": 2},
        pctdistance=0.8,
    )
    for at in autotexts:
        at.set_color(TEXT); at.set_fontsize(9)
    for t in texts:
        t.set_color(TEXT); t.set_fontsize(9)
    ax.set_title("💳  Payment Mode Distribution", pad=15)
    save("payment_mode")


# ── 4. Patient Age–Gender Pyramid ─────────────────────────────────────────────
def chart_age_pyramid():
    df = patient_age_distribution()
    male   = df[df["gender"] == "Male"].set_index("age_group")["count"]
    female = df[df["gender"] == "Female"].set_index("age_group")["count"]

    groups = ["0-9","10-19","20-29","30-39","40-49","50-59","60-69","70-79","80+"]
    male   = male.reindex(groups, fill_value=0)
    female = female.reindex(groups, fill_value=0)

    fig, ax = plt.subplots(figsize=(8, 5))
    y = np.arange(len(groups))
    ax.barh(y, -male.values,  color=ACCENT1, alpha=0.85, label="Male",   edgecolor="none")
    ax.barh(y,  female.values, color=ACCENT2, alpha=0.85, label="Female", edgecolor="none")
    ax.set_yticks(y); ax.set_yticklabels(groups, fontsize=9)
    ax.set_xlabel("← Male          Female →")
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: str(abs(int(v)))))
    ax.axvline(0, color=TEXT, linewidth=0.8)
    ax.set_title("👥  Patient Age–Gender Pyramid")
    ax.legend(facecolor=CARD, edgecolor=GRID)
    ax.yaxis.grid(False); ax.xaxis.grid(True); ax.set_axisbelow(True)
    save("age_pyramid")


# ── 5. Blood Type ─────────────────────────────────────────────────────────────
def chart_blood_type():
    df = blood_type_distribution()
    fig, ax = plt.subplots(figsize=(7, 4))
    colors = [ACCENT1, ACCENT2, ACCENT3, ACCENT4, ACCENT5, "#7C4DFF", "#FF6D00", "#76FF03"]
    bars = ax.bar(df["blood_type"], df["count"], color=colors, edgecolor=BG, linewidth=1.5, width=0.55)
    for bar, v in zip(bars, df["count"]):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                str(v), ha="center", fontsize=9)
    ax.set_title("🩸  Patient Blood Type Distribution")
    ax.set_ylabel("Patients")
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("blood_type")


# ── 6. Top Diagnoses ──────────────────────────────────────────────────────────
def chart_top_diagnoses():
    df = top_diagnoses()
    fig, ax = plt.subplots(figsize=(9, 5))
    cmap = LinearSegmentedColormap.from_list("hms", [ACCENT2, ACCENT1])
    colors = [cmap(i/len(df)) for i in range(len(df))]
    bars = ax.barh(df["diagnosis"], df["count"], color=colors, edgecolor="none", height=0.65)
    for bar, v in zip(bars, df["count"]):
        ax.text(v + 0.5, bar.get_y() + bar.get_height()/2,
                str(v), va="center", fontsize=8)
    ax.set_xlabel("Admission Count")
    ax.set_title("🔬  Top 10 Diagnoses")
    ax.invert_yaxis()
    ax.xaxis.grid(True); ax.set_axisbelow(True)
    save("top_diagnoses")


# ── 7. Admissions by Department ───────────────────────────────────────────────
def chart_dept_admissions():
    df = admissions_by_department()
    fig, ax1 = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(df))
    ax2 = ax1.twinx()
    ax1.bar(x, df["admissions"], color=ACCENT1, alpha=0.75, label="Admissions", width=0.5)
    ax2.plot(x, df["avg_los"], "D-", color=ACCENT4, linewidth=2,
             markersize=7, label="Avg LOS (days)", zorder=5)
    ax1.set_xticks(x); ax1.set_xticklabels(df["department"], rotation=30, ha="right", fontsize=8)
    ax1.set_ylabel("Admissions",    color=ACCENT1)
    ax2.set_ylabel("Avg LOS (days)", color=ACCENT4)
    ax1.tick_params(axis="y", colors=ACCENT1)
    ax2.tick_params(axis="y", colors=ACCENT4)
    ax2.spines["right"].set_color(ACCENT4)
    ax1.set_title("📊  Admissions & Length of Stay by Department")
    lines1, l1 = ax1.get_legend_handles_labels()
    lines2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1+lines2, l1+l2, facecolor=CARD, edgecolor=GRID, loc="upper right")
    ax1.yaxis.grid(True); ax1.set_axisbelow(True)
    save("dept_admissions")


# ── 8. Monthly Admissions Line ────────────────────────────────────────────────
def chart_monthly_admissions():
    df = monthly_admissions().tail(12)
    fig, ax = plt.subplots(figsize=(11, 4))
    x = range(len(df))
    ax.fill_between(x, df["admissions"], alpha=0.15, color=ACCENT1)
    ax.plot(x, df["admissions"], "o-", color=ACCENT1, linewidth=2.5, markersize=6, label="Total Admitted")
    ax.fill_between(x, df["still_admitted"], alpha=0.2, color=ACCENT5)
    ax.plot(x, df["still_admitted"], "s--", color=ACCENT5, linewidth=2, markersize=5, label="Still Admitted")
    ax.set_xticks(list(x))
    ax.set_xticklabels(df["month"].str[-5:], rotation=45, fontsize=8)
    ax.set_ylabel("Patients"); ax.set_title("📅  Monthly Admissions Trend")
    ax.legend(facecolor=CARD, edgecolor=GRID)
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("monthly_admissions")


# ── 9. Severity Distribution ──────────────────────────────────────────────────
def chart_severity():
    df = admissions_severity()
    order = ["Low","Moderate","High","Critical"]
    colors_s = {
        "Low": ACCENT3, "Moderate": ACCENT4,
        "High": "#FF7043", "Critical": ACCENT5
    }
    df = df.set_index("severity").reindex(order).reset_index().dropna()
    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar(df["severity"], df["count"],
                  color=[colors_s[s] for s in df["severity"]], edgecolor=BG, width=0.5)
    for bar, v in zip(bars, df["count"]):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                str(v), ha="center", fontsize=10, fontweight="bold")
    ax.set_title("⚠️  Admissions by Severity")
    ax.set_ylabel("Count")
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("severity")


# ── 10. Doctor Performance Scatter ────────────────────────────────────────────
def chart_doctor_scatter():
    df = doctor_performance().dropna(subset=["total_admissions","total_revenue_generated"])
    fig, ax = plt.subplots(figsize=(9, 5))
    sc = ax.scatter(
        df["total_admissions"], df["rating"],
        c=df["total_revenue_generated"]/1e5,
        s=df["experience_yrs"] * 12,
        cmap="plasma", alpha=0.8, edgecolors=BG, linewidths=0.5
    )
    cbar = plt.colorbar(sc, ax=ax)
    cbar.set_label("Revenue Generated (₹L)", color=TEXT)
    cbar.ax.yaxis.set_tick_params(color=TEXT)
    ax.set_xlabel("Total Admissions Handled")
    ax.set_ylabel("Doctor Rating")
    ax.set_title("⭐  Doctor Performance  (bubble size = experience)")
    save("doctor_scatter")


# ── 11. Inventory Heatmap ─────────────────────────────────────────────────────
def chart_inventory():
    df = inventory_status()
    fig, ax = plt.subplots(figsize=(9, 4))
    colors_inv = [ACCENT3 if not low else ACCENT5 for low in df["low_stock"]]
    bars = ax.barh(df["item_name"], df["quantity"], color=colors_inv, edgecolor="none", height=0.6)
    for bar, rl in zip(bars, df["reorder_level"]):
        ax.axvline(rl, ymin=bar.get_y()/(ax.get_ylim()[1]+1),
                   ymax=(bar.get_y()+bar.get_height())/(ax.get_ylim()[1]+1),
                   color=ACCENT4, linewidth=1.5, alpha=0.7)

    green_p = mpatches.Patch(color=ACCENT3, label="Normal Stock")
    red_p   = mpatches.Patch(color=ACCENT5, label="Low Stock ⚠")
    ax.legend(handles=[green_p, red_p], facecolor=CARD, edgecolor=GRID)
    ax.set_xlabel("Quantity")
    ax.set_title("📦  Inventory Stock Levels")
    ax.invert_yaxis()
    ax.xaxis.grid(True); ax.set_axisbelow(True)
    save("inventory")


# ── 12. Bill Distribution Histogram ──────────────────────────────────────────
def chart_bill_histogram():
    if has_fact_csv():
        fact = load_fact_csv()
        arr = fact["total_amount"].values
    else:
        df = query("SELECT total_amount FROM billing")
        arr = df["total_amount"].values
    fig, ax = plt.subplots(figsize=(9, 4))
    n, bins, patches = ax.hist(arr/1000, bins=30, color=ACCENT1, edgecolor=BG, alpha=0.85)
    # Color gradient
    for patch, left in zip(patches, bins):
        patch.set_facecolor(plt.cm.plasma(left / bins.max()))
    ax.axvline(np.mean(arr)/1000,   color=ACCENT3, linestyle="--", linewidth=2, label=f"Mean ₹{np.mean(arr)/1000:.1f}K")
    ax.axvline(np.median(arr)/1000, color=ACCENT4, linestyle=":",  linewidth=2, label=f"Median ₹{np.median(arr)/1000:.1f}K")
    ax.set_xlabel("Bill Amount (₹ Thousands)")
    ax.set_ylabel("Frequency")
    ax.set_title("📈  Bill Amount Distribution")
    ax.legend(facecolor=CARD, edgecolor=GRID)
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("bill_histogram")


# ── 13. Lab Tests ─────────────────────────────────────────────────────────────
def chart_lab_tests():
    df = lab_test_summary()
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = PALETTE[:len(df)]
    ax.barh(df["test_name"], df["total"], color=colors, edgecolor="none", height=0.65)
    ax2 = ax.twiny()
    ax2.plot(df["revenue"]/1000, range(len(df)), "D", color=ACCENT4,
             markersize=7, label="Revenue (₹K)", zorder=5)
    ax.set_xlabel("Tests Performed");  ax2.set_xlabel("Revenue (₹K)", color=ACCENT4)
    ax2.tick_params(axis="x", colors=ACCENT4)
    ax.set_title("🧪  Lab Tests — Volume & Revenue")
    ax.invert_yaxis()
    ax.xaxis.grid(True); ax.set_axisbelow(True)
    save("lab_tests")


# ── 14. Appointment Status ────────────────────────────────────────────────────
def chart_appointments():
    df = appointment_status_split()
    fig, ax = plt.subplots(figsize=(5, 5))
    clrs = [ACCENT3, ACCENT1, ACCENT5, ACCENT4][:len(df)]
    wedges, _, autos = ax.pie(df["count"], labels=df["status"], autopct="%1.1f%%",
                              colors=clrs, startangle=140,
                              wedgeprops={"edgecolor": BG, "linewidth": 2})
    for at in autos:
        at.set_color(TEXT); at.set_fontsize(9)
    ax.set_title("📋  Appointment Status")
    save("appointments")


# ── 15. Registration Trend ────────────────────────────────────────────────────
def chart_registration_trend():
    df = patient_registrations_trend().tail(18)
    fig, ax = plt.subplots(figsize=(11, 4))
    x = range(len(df))
    ax.fill_between(x, df["registrations"], color=ACCENT2, alpha=0.25)
    ax.plot(x, df["registrations"], "o-", color=ACCENT2, linewidth=2.5, markersize=6)
    z = np.polyfit(list(x), df["registrations"], 1)
    ax.plot(x, np.poly1d(z)(list(x)), "--", color=ACCENT4, linewidth=1.5, label="Trend")
    ax.set_xticks(list(x))
    ax.set_xticklabels(df["month"].str[-5:], rotation=45, fontsize=8)
    ax.set_ylabel("New Patients"); ax.set_title("📌  Patient Registration Trend")
    ax.legend(facecolor=CARD, edgecolor=GRID)
    ax.yaxis.grid(True); ax.set_axisbelow(True)
    save("registration_trend")


# ─── Run All ──────────────────────────────────────────────────────────────────
def generate_all():
    print("Generating charts…")
    chart_monthly_revenue()
    chart_dept_revenue()
    chart_payment_mode()
    chart_age_pyramid()
    chart_blood_type()
    chart_top_diagnoses()
    chart_dept_admissions()
    chart_monthly_admissions()
    chart_severity()
    chart_doctor_scatter()
    chart_inventory()
    chart_bill_histogram()
    chart_lab_tests()
    chart_appointments()
    chart_registration_trend()
    print("All charts generated ✅")


if __name__ == "__main__":
    generate_all()
