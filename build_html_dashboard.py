"""Builds output/sales_dashboard.html - a self-contained, filterable dark Vertiv-themed dashboard.
Works offline (no external libraries). Usage:  python build_html_dashboard.py [path/to/Raw Data for Dashboard.xlsx]
"""
import json, sys
from pathlib import Path
import pandas as pd
import utils as U

src = sys.argv[1] if len(sys.argv) > 1 else U.DATA_FILE
df = U.load_data(src)
raw = pd.read_excel(src, usecols=["Initial Request Date"])
df["InitialRequestDate"] = raw["Initial Request Date"].values if len(raw) == len(df) else df["InitialRequestDate"]
EPOCH = pd.Timestamp("1970-01-01")


def day(s):
    return ((s - EPOCH).dt.days).where(s.notna(), -1).astype(int).tolist()


def enc(s):
    cats = sorted(s.astype(str).unique())
    m = {c: i for i, c in enumerate(cats)}
    return cats, s.astype(str).map(m).tolist()


L1, l1 = enc(df.L1); L2, l2 = enc(df.L2); SO, so = enc(df.SO); CU, c = enc(df.Customer)
ZO, zone = enc(df.Zone); GT, gtm = enc(df.GTM); LN, ln = enc(df.Line); ML, ml = enc(df.MainLine)
lt = df.LineType.map({"Main": 0, "Sub": 1, "No Line": 2}).tolist()
data = dict(L1=L1, L2=L2, SO=SO, CU=CU, ZO=ZO, GT=GT, LN=LN, ML=ML, l1=l1, l2=l2, so=so, c=c, zone=zone, gtm=gtm, ln=ln, ml=ml, lt=lt,
            d=day(df.InvDate), sd=day(df.SODate), rq=day(df.RequestDate), ir=day(df.InitialRequestDate),
            ss=day(df.ScheduleShipDate), pr=day(df.PromisedDate), du=day(df.DueDate),
            v=df.Value_L.round(4).tolist(), q=df.Qty.round(3).tolist(), iv=df.Invoice_L.round(4).tolist(),
            co=df.Coll_L.round(4).tolist(), ou=df.Out_L.round(4).tolist(), l4m=(df.L4 == "Not Mapped").astype(int).tolist(),
            dmin=min(day(df.InvDate)), dmax=max(day(df.InvDate)))
tpl = (Path(__file__).parent / "dashboard_template.html").read_text(encoding="utf-8")
html = tpl.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
out = Path(__file__).parent / "output" / "sales_dashboard.html"
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding="utf-8")
print("Written", out, f"{out.stat().st_size/1e6:.1f} MB")
