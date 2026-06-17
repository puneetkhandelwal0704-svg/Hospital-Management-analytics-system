"""
Hospital Management System — Dynamic Dashboard Builder
Generates HTML dashboard with live KPI values from database
"""

import os
import base64
from analytics import get_kpis

os.makedirs("reports", exist_ok=True)


def encode_chart(chart_path):
    """Encode PNG chart as base64 for embedding in HTML"""
    if not os.path.exists(chart_path):
        return ""
    with open(chart_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def build_dashboard():
    """Build the HTML dashboard with live KPI data and embedded charts"""
    
    # Fetch live KPIs from database
    kpis = get_kpis()
    
    # Format KPI values
    total_patients = kpis["total_patients"]
    total_doctors = kpis["total_doctors"]
    active_admissions = kpis["active_admissions"]
    total_revenue = kpis["total_revenue"]
    collected_revenue = kpis["collected_revenue"]
    collection_rate = kpis["collection_rate"]
    avg_doctor_rating = kpis["avg_doctor_rating"]
    today_appointments = kpis["today_appointments"]
    inventory_alerts = kpis["inventory_alerts"]
    pending_bills = kpis["pending_bills"]
    
    # Format revenue for display (convert to lakhs)
    total_revenue_display = f"₹{total_revenue/100000:.1f}L"
    collected_revenue_display = f"₹{collected_revenue/100000:.1f}L"
    
    # Encode charts as base64
    charts = {
        "monthly_revenue": encode_chart("charts/monthly_revenue.png"),
        "dept_revenue": encode_chart("charts/dept_revenue.png"),
        "payment_mode": encode_chart("charts/payment_mode.png"),
        "age_pyramid": encode_chart("charts/age_pyramid.png"),
        "blood_type": encode_chart("charts/blood_type.png"),
        "top_diagnoses": encode_chart("charts/top_diagnoses.png"),
        "dept_admissions": encode_chart("charts/dept_admissions.png"),
        "monthly_admissions": encode_chart("charts/monthly_admissions.png"),
        "severity": encode_chart("charts/severity.png"),
        "doctor_scatter": encode_chart("charts/doctor_scatter.png"),
        "inventory": encode_chart("charts/inventory.png"),
        "bill_histogram": encode_chart("charts/bill_histogram.png"),
        "lab_tests": encode_chart("charts/lab_tests.png"),
        "appointments": encode_chart("charts/appointments.png"),
        "registration_trend": encode_chart("charts/registration_trend.png"),
    }
    
    # Build HTML
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Hospital Management System — Analytics Dashboard</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet"/>
<style>
  :root {{
    --bg:      #0A1628;
    --surface: #0F1E33;
    --card:    #132340;
    --border:  #1E3A5F;
    --c1:      #00C6FF;
    --c2:      #E040FB;
    --c3:      #00E676;
    --c4:      #FFB300;
    --c5:      #FF5252;
    --text:    #DDE8F4;
    --muted:   #7A95B4;
    --radius:  12px;
  }}
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg);
    color: var(--text);
    font-family: "Inter", sans-serif;
    font-size: 14px;
    line-height: 1.6;
  }}
  /* ─── Header ─────────────────────────────────────────── */
  .header {{
    background: linear-gradient(135deg, #0D1B2A 0%, #14304F 50%, #0A1628 100%);
    border-bottom: 1px solid var(--border);
    padding: 28px 40px;
    display: flex; align-items: center; justify-content: space-between;
    position: sticky; top: 0; z-index: 100;
    backdrop-filter: blur(10px);
  }}
  .header-left h1 {{
    font-size: 26px; font-weight: 900;
    background: linear-gradient(90deg, var(--c1), var(--c2));
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    letter-spacing: -0.5px;
  }}
  .header-left p {{ color: var(--muted); font-size: 12px; margin-top: 2px; }}
  .header-badge {{
    background: rgba(0,198,255,0.1); border: 1px solid var(--c1);
    color: var(--c1); padding: 6px 14px; border-radius: 20px;
    font-size: 12px; font-weight: 600;
  }}
  /* ─── Layout ──────────────────────────────────────────── */
  .main {{ max-width: 1400px; margin: 0 auto; padding: 32px 40px; }}
  .section-title {{
    font-size: 18px; font-weight: 700; margin-bottom: 18px; margin-top: 36px;
    color: var(--text); display: flex; align-items: center; gap: 8px;
  }}
  .section-title::after {{
    content: ""; flex: 1; height: 1px; background: var(--border); margin-left: 8px;
  }}
  /* ─── KPI Grid ────────────────────────────────────────── */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 16px;
  }}
  .kpi-card {{
    background: var(--card); border-radius: var(--radius);
    border: 1px solid var(--border);
    padding: 20px 18px; transition: transform .2s;
  }}
  .kpi-card:hover {{ transform: translateY(-3px); }}
  .kpi-icon {{ font-size: 22px; margin-bottom: 8px; }}
  .kpi-value {{ font-size: 26px; font-weight: 900; font-family: "JetBrains Mono", monospace; }}
  .kpi-label {{ font-size: 11px; color: var(--muted); margin-top: 4px; text-transform: uppercase; letter-spacing: .5px; }}
  /* ─── Chart Grid ──────────────────────────────────────── */
  .chart-grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .chart-grid-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 20px; }}
  .chart-full   {{ width: 100%; }}
  .chart-card {{
    background: var(--card); border-radius: var(--radius);
    border: 1px solid var(--border); padding: 4px; overflow: hidden;
  }}
  .chart-img {{ width: 100%; display: block; border-radius: 8px; }}
  /* ─── Tables ──────────────────────────────────────────── */
  .table-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .table-card {{
    background: var(--card); border-radius: var(--radius);
    border: 1px solid var(--border); overflow: hidden;
  }}
  .table-header {{
    padding: 14px 18px; font-weight: 700; font-size: 13px;
    background: rgba(0,198,255,0.06); border-bottom: 1px solid var(--border);
    color: var(--c1);
  }}
  table {{ width: 100%; border-collapse: collapse; }}
  th {{ padding: 10px 14px; text-align: left; font-size: 11px; color: var(--muted);
        text-transform: uppercase; letter-spacing: .4px;
        border-bottom: 1px solid var(--border); background: rgba(255,255,255,.02); }}
  td {{ padding: 9px 14px; border-bottom: 1px solid rgba(30,58,95,.5); font-size: 13px; }}
  tr:hover td {{ background: rgba(0,198,255,.04); }}
  .stat-key {{ color: var(--muted); font-size: 12px; }}
  .stat-val {{ font-family: "JetBrains Mono", monospace; color: var(--c3); font-weight: 600; }}
  /* ─── Stats Panel ─────────────────────────────────────── */
  .stats-panel {{
    background: var(--card); border-radius: var(--radius);
    border: 1px solid var(--border); overflow: hidden;
  }}
  .stats-title {{
    padding: 14px 18px; font-weight: 700; font-size: 13px;
    background: rgba(224,64,251,0.06); border-bottom: 1px solid var(--border);
    color: var(--c2);
  }}
  /* ─── Footer ──────────────────────────────────────────── */
  .footer {{
    margin-top: 48px; padding: 24px 40px;
    border-top: 1px solid var(--border);
    color: var(--muted); font-size: 11px; text-align: center;
  }}
  @media (max-width: 900px) {{
    .chart-grid-2, .chart-grid-3, .table-grid {{ grid-template-columns: 1fr; }}
    .main {{ padding: 20px; }}
    .header {{ padding: 16px 20px; }}
  }}
</style>
</head>
<body>

<!-- ── Header ──────────────────────────────────────────────────── -->
<div class="header">
  <div class="header-left">
    <h1>🏥 Hospital Management Analysis</h1>
    <p>Analytics Dashboard &nbsp;|&nbsp; Data Engineering Report &nbsp;|&nbsp; Python · SQL · NumPy · Matplotlib · Seaborn</p>
  </div>
  <div class="header-badge">Live Analytics ✦ 2025-26</div>
</div>

<div class="main">

  <!-- ── KPI Overview ────────────────────────────────────────────── -->
  <div class="section-title">📊 Key Performance Indicators</div>
  <div class="kpi-grid">
        <div class="kpi-card" style="border-top:3px solid #00C6FF">
          <div class="kpi-icon" style="color:#00C6FF">🏥</div>
          <div class="kpi-value" style="color:#00C6FF">{total_patients}</div>
          <div class="kpi-label">Total Patients</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #E040FB">
          <div class="kpi-icon" style="color:#E040FB">👨‍⚕️</div>
          <div class="kpi-value" style="color:#E040FB">{total_doctors}</div>
          <div class="kpi-label">Doctors</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #FF5252">
          <div class="kpi-icon" style="color:#FF5252">🛏️</div>
          <div class="kpi-value" style="color:#FF5252">{active_admissions}</div>
          <div class="kpi-label">Active Admissions</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #00E676">
          <div class="kpi-icon" style="color:#00E676">💰</div>
          <div class="kpi-value" style="color:#00E676">{total_revenue_display}</div>
          <div class="kpi-label">Total Revenue</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #76FF03">
          <div class="kpi-icon" style="color:#76FF03">✅</div>
          <div class="kpi-value" style="color:#76FF03">{collected_revenue_display}</div>
          <div class="kpi-label">Collected</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #FFB300">
          <div class="kpi-icon" style="color:#FFB300">📊</div>
          <div class="kpi-value" style="color:#FFB300">{collection_rate}%</div>
          <div class="kpi-label">Collection Rate</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #FF9800">
          <div class="kpi-icon" style="color:#FF9800">⭐</div>
          <div class="kpi-value" style="color:#FF9800">{avg_doctor_rating}/5</div>
          <div class="kpi-label">Avg Doctor Rating</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #00B0FF">
          <div class="kpi-icon" style="color:#00B0FF">📅</div>
          <div class="kpi-value" style="color:#00B0FF">{today_appointments}</div>
          <div class="kpi-label">Today's Appts</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #FF4081">
          <div class="kpi-icon" style="color:#FF4081">⚠️</div>
          <div class="kpi-value" style="color:#FF4081">{inventory_alerts}</div>
          <div class="kpi-label">Inventory Alerts</div>
        </div>
        <div class="kpi-card" style="border-top:3px solid #F06292">
          <div class="kpi-icon" style="color:#F06292">🧾</div>
          <div class="kpi-value" style="color:#F06292">{pending_bills}</div>
          <div class="kpi-label">Pending Bills</div>
        </div></div>

  <!-- ── Revenue Analysis ───────────────────────────────────────── -->
  <div class="section-title">💰 Revenue Analysis</div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['monthly_revenue']}" class="chart-img"/></div>
  <div style="height:16px"></div>
  <div class="chart-grid-2">
    <div class="chart-card"><img src="data:image/png;base64,{charts['dept_revenue']}" class="chart-img"/></div>
    <div class="chart-card"><img src="data:image/png;base64,{charts['payment_mode']}" class="chart-img"/></div>
  </div>

  <!-- ── Patient Analytics ──────────────────────────────────────── -->
  <div class="section-title">👥 Patient Analytics</div>
  <div class="chart-grid-2">
    <div class="chart-card"><img src="data:image/png;base64,{charts['age_pyramid']}" class="chart-img"/></div>
    <div class="chart-card"><img src="data:image/png;base64,{charts['blood_type']}" class="chart-img"/></div>
  </div>
  <div style="height:16px"></div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['registration_trend']}" class="chart-img"/></div>

  <!-- ── Admissions & Clinical ──────────────────────────────────── -->
  <div class="section-title">🛏️ Admissions &amp; Clinical Data</div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['top_diagnoses']}" class="chart-img"/></div>
  <div style="height:16px"></div>
  <div class="chart-grid-2">
    <div class="chart-card"><img src="data:image/png;base64,{charts['dept_admissions']}" class="chart-img"/></div>
    <div class="chart-card"><img src="data:image/png;base64,{charts['severity']}" class="chart-img"/></div>
  </div>
  <div style="height:16px"></div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['monthly_admissions']}" class="chart-img"/></div>

  <!-- ── Doctor Performance ─────────────────────────────────────── -->
  <div class="section-title">⭐ Doctor Performance</div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['doctor_scatter']}" class="chart-img"/></div>

  <!-- ── Appointments & Lab ─────────────────────────────────────── -->
  <div class="section-title">📅 Appointments &amp; Laboratory</div>
  <div class="chart-grid-2">
    <div class="chart-card"><img src="data:image/png;base64,{charts['appointments']}" class="chart-img"/></div>
    <div class="chart-card"><img src="data:image/png;base64,{charts['lab_tests']}" class="chart-img"/></div>
  </div>

  <!-- ── Inventory ──────────────────────────────────────────────── -->
  <div class="section-title">📦 Inventory Management</div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['inventory']}" class="chart-img"/></div>

  <!-- ── Billing Analysis ───────────────────────────────────────── -->
  <div class="section-title">💳 Billing Distribution</div>
  <div class="chart-card chart-full"><img src="data:image/png;base64,{charts['bill_histogram']}" class="chart-img"/></div>

  <div class="footer">
    <p>Hospital Management System — Analytics Dashboard</p>
    <p>Generated with Python · SQLite · NumPy · Pandas · Matplotlib · Seaborn</p>
    <p style="margin-top: 8px; font-size: 10px;">Data is live and updates when <code>python run_all.py</code> is executed</p>
  </div>

</div>

</body>
</html>
"""
    
    # Write HTML file to both locations
    output_paths = [
        "reports/hospital_dashboard.html",
        "hospital_dashboard.html"
    ]
    
    for output_path in output_paths:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
    
    print(f"✅ Dashboard generated → {output_paths[0]} and {output_paths[1]}")
    return output_paths[0]


if __name__ == "__main__":
    build_dashboard()
