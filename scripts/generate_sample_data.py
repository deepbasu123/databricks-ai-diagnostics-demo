"""Generate synthetic EV charging-station diagnostics data: structured CSVs + unstructured PDFs.
Generic, no customer names. Reproducible (fixed seed)."""
import os, csv, random, textwrap
from datetime import date, timedelta
import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt

random.seed(42)
BASE = "/tmp/charger_demo/data"
S = os.path.join(BASE, "structured")
U = os.path.join(BASE, "unstructured")
os.makedirs(S, exist_ok=True)
os.makedirs(U, exist_ok=True)

MODELS = ["VoltEdge DC-150", "VoltEdge DC-350", "AmpRapid 60", "AmpRapid 180", "PulseCharge AC-22"]
SITES = ["Northgate Plaza", "Harbour Point", "Westfield Depot", "Airport P3", "Riverside Mall",
         "Central Station", "Lakeview Service Centre", "Highway 1 Rest Stop"]
FIRMWARES = ["2.4.1", "2.5.0", "2.5.3", "3.0.0", "3.1.2"]

# Error catalogue: code -> (description, severity, category, recommended_action)
ERRORS = {
    "E-1001": ("Ground fault detected on output", "Critical", "electrical", "Isolate unit, inspect cabling and RCD"),
    "E-1010": ("Overcurrent on charging port", "Critical", "electrical", "Check connector and power module"),
    "E-2003": ("Module over-temperature, derating active", "High", "thermal", "Clean air filters, check fans"),
    "E-2008": ("Coolant pump fault", "High", "thermal", "Inspect coolant loop and pump"),
    "E-3002": ("CAN bus communication timeout", "Medium", "firmware", "Restart controller, update firmware"),
    "E-3015": ("OCPP backend disconnected", "Medium", "firmware", "Verify network and OCPP endpoint"),
    "E-4001": ("Connector lock actuator jammed", "Medium", "mechanical", "Inspect and lubricate lock actuator"),
    "E-4007": ("Cable insulation resistance low", "High", "electrical", "Replace charging cable assembly"),
    "E-5004": ("Payment terminal unresponsive", "Low", "firmware", "Reboot payment module"),
    "E-5010": ("Display backlight failure", "Low", "mechanical", "Replace HMI display unit"),
}

# ---------- structured: error_codes.csv ----------
with open(os.path.join(S, "error_codes.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["error_code", "description", "severity", "category", "recommended_action"])
    for code, (desc, sev, cat, act) in ERRORS.items():
        w.writerow([code, desc, sev, cat, act])

# ---------- structured: devices.csv ----------
devices = []
with open(os.path.join(S, "devices.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["device_id", "model", "site", "install_date", "firmware_version"])
    for i in range(1, 41):
        did = f"CHG-{1000+i}"
        model = random.choice(MODELS)
        site = random.choice(SITES)
        install = date(2023, 1, 1) + timedelta(days=random.randint(0, 700))
        fw = random.choice(FIRMWARES)
        devices.append((did, model, site))
        w.writerow([did, model, site, install.isoformat(), fw])

# ---------- structured: fault_events.csv ----------
with open(os.path.join(S, "fault_events.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["event_id", "device_id", "error_code", "reported_at", "status", "resolution_hours"])
    codes = list(ERRORS.keys())
    for i in range(1, 501):
        did, model, site = random.choice(devices)
        code = random.choice(codes)
        ts = date(2025, 1, 1) + timedelta(days=random.randint(0, 360))
        status = random.choice(["resolved", "resolved", "resolved", "open", "in_progress"])
        hours = round(random.uniform(0.5, 72), 1) if status == "resolved" else ""
        w.writerow([f"EV-{20000+i}", did, code, ts.isoformat(), status, hours])

# ---------- unstructured: field service report PDFs ----------
def make_report_pdf(path, report_no, model, site, code, parsed):
    desc, sev, cat, act = ERRORS[code]
    d = date(2025, random.randint(1, 12), random.randint(1, 28))
    tech = random.choice(["A. Patel", "M. Nguyen", "S. O'Brien", "K. Schmidt", "L. Rossi"])
    lines = [
        ("FIELD SERVICE REPORT", 16, "bold"),
        (f"Report No: FSR-{report_no}", 11, "normal"),
        (f"Date: {d.isoformat()}        Technician: {tech}", 11, "normal"),
        ("", 6, "normal"),
        (f"Charger model: {model}", 11, "normal"),
        (f"Site: {site}", 11, "normal"),
        (f"Fault code reported: {code}", 11, "bold"),
        ("", 6, "normal"),
        ("Symptom observed:", 11, "bold"),
        (f"  {desc}. The unit halted the active charging session and displayed", 10, "normal"),
        (f"  the fault code on the HMI. Severity assessed as {sev.lower()} ({cat}).", 10, "normal"),
        ("", 6, "normal"),
        ("Root cause:", 11, "bold"),
        (f"  {parsed['cause']}", 10, "normal"),
        ("", 6, "normal"),
        ("Resolution / action taken:", 11, "bold"),
        (f"  {act}. {parsed['extra']}", 10, "normal"),
        ("", 6, "normal"),
        (f"Outcome: {parsed['outcome']}", 10, "normal"),
    ]
    with PdfPages(path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))  # A4
        y = 0.95
        for text, size, weight in lines:
            fig.text(0.1, y, text, fontsize=size, fontweight=weight, va="top", family="DejaVu Sans")
            y -= 0.030 + (size / 900.0)
        plt.axis("off")
        pdf.savefig(fig)
        plt.close(fig)

CAUSES = {
    "electrical": ("Insulation breakdown traced to a chafed conductor in the cable gland.",
                   "Replaced the affected cable assembly and re-tested insulation resistance.",
                   "Unit returned to service, all self-tests passed."),
    "thermal": ("Air intake filters were heavily clogged, restricting airflow to the power modules.",
                "Cleaned filters and verified fan operation across all modules.",
                "Derating cleared, output restored to full rating."),
    "firmware": ("Controller lost heartbeat with the backend after a network switch reboot.",
                 "Re-established connectivity and applied the latest firmware build.",
                 "Communication restored, OCPP transactions confirmed."),
    "mechanical": ("The connector lock actuator was obstructed by debris and corrosion.",
                   "Cleaned, lubricated and cycle-tested the actuator.",
                   "Lock operation normal after service."),
}
reports = []
for n in range(1, 9):
    did, model, site = random.choice(devices)
    code = random.choice(list(ERRORS.keys()))
    cat = ERRORS[code][2]
    cause, extra, outcome = CAUSES[cat]
    parsed = {"cause": cause, "extra": extra, "outcome": outcome}
    fname = f"field_service_report_{n:03d}.pdf"
    make_report_pdf(os.path.join(U, fname), f"{4500+n}", model, site, code, parsed)
    reports.append(fname)

print("structured files:", sorted(os.listdir(S)))
print("unstructured files:", sorted(os.listdir(U)))
print("OK")
