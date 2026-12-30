"""Shared data + analytics helpers for the Vertiv Sales Report Dashboard."""
from __future__ import annotations
import re
from pathlib import Path
import numpy as np
import pandas as pd

LAKH = 1e5
DATA_FILE = Path(__file__).parent / "data" / "Raw Data for Dashboard.xlsx"

# ---- Theme: dark background, Vertiv-yellow / white fonts, vibrant chart colours
BG, PANEL, GRID = "#0A0A0A", "#171717", "#333333"
VERTIV_YELLOW, TEXT, MUTED = "#FF7A00", "#FFFFFF", "#A7A8AA"
PALETTE = ["#FF7A00", "#00E5FF", "#FF3D81", "#76FF03", "#FF9100", "#B388FF",
           "#00E676", "#FF5252", "#40C4FF", "#F50057", "#EEFF41", "#18FFFF"]

GRAINS = ["Day", "Week", "Month", "Quarter", "Half Year", "Year"]

RENAME = {
    "AR Invoice": "Invoice", "Inv Date": "InvDate", "SO/Contract No": "SO", "SO Date": "SODate",
    "Customer": "Customer", "Quantity": "Qty", "Qty * Price(INR)": "ValueINR",
    "Total Invoice(INR)": "InvoiceINR", "Collection Against Invoice": "CollINR",
    "Outstanding Against Invoice": "OutINR", "Line": "Line", "Item No": "ItemNo",
    "Item Description": "ItemDesc", "L1 Business Unit Text ID": "L1",
    "L2 Product Line Text ID": "L2", "L3 Product Category Text ID": "L3",
    "L4 Product Family Text ID": "L4", "Zone(based on Sales Origin)": "Zone", "GTM": "GTM",
    "Supply Type": "SupplyType", "Request Date": "RequestDate",
    "Initial Request Date": "InitialRequestDate", "Schedule Ship Date": "ScheduleShipDate",
    "Promised Date": "PromisedDate", "First Promise Date": "FirstPromiseDate",
    "Payment Terms": "PaymentTerms", "Vertical": "Vertical", "Sales Person1": "SalesPerson",
    "Sales Origin": "SalesOrigin", "Sub Inventory Org": "SubInv", "LR Date": "LRDate",
    "Channel Description": "Channel",
}
MEASURES = {"Value (₹ Lakhs)": "Value_L", "Quantity": "Qty", "Invoice incl. tax (₹ Lakhs)": "Invoice_L",
            "Collection (₹ Lakhs)": "Coll_L", "Outstanding (₹ Lakhs)": "Out_L"}


def load_data(src=DATA_FILE) -> pd.DataFrame:
    raw = pd.read_excel(src, usecols=lambda c: c in RENAME)
    df = raw.rename(columns=RENAME)
    for c in ["L1", "L2", "L3", "L4", "Customer", "Zone", "GTM", "SupplyType", "Vertical",
              "SalesPerson", "SubInv", "PaymentTerms", "ItemDesc", "ItemNo", "Channel", "SalesOrigin"]:
        if c in df:
            df[c] = df[c].astype("string").str.strip().fillna("Not Mapped").astype(object)
    df["SO"] = df["SO"].map(lambda v: "No SO" if pd.isna(v) else str(int(v)))
    df["Invoice"] = df["Invoice"].astype(str)
    df["Qty"] = df["Qty"].fillna(0.0)
    df["Value_L"] = df["ValueINR"].fillna(0) / LAKH
    df["Invoice_L"] = df["InvoiceINR"].fillna(0) / LAKH
    df["Coll_L"] = df["CollINR"].fillna(0) / LAKH
    df["Out_L"] = df["OutINR"].fillna(0) / LAKH
    # Line hierarchy: "1.1" = main item, "1.1.3" = sub item of 1.1
    line = df["Line"].astype(str).str.strip()
    ok = line.str.match(r"^\d+(\.\d+)*$")
    parts = line.str.split(".")
    df["Line"] = np.where(ok, line, "No Line")
    df["MainLine"] = np.where(ok, parts.str[:2].str.join("."), "No Line")
    df["LineType"] = np.where(~ok, "No Line", np.where(parts.str.len() <= 2, "Main", "Sub"))
    # payment term days (last sensible number in the term text, 0 for Advance)
    def _days(s):
        nums = [int(n) for n in re.findall(r"\d+", str(s)) if int(n) <= 365]
        return nums[-1] if nums else 0
    df["TermDays"] = df["PaymentTerms"].map(_days)
    df["DueDate"] = df["InvDate"] + pd.to_timedelta(df["TermDays"], unit="D")
    return df


# ---------------------------------------------------------------- calendar logic
def period_start(s: pd.Series, grain: str) -> pd.Series:
    s = pd.to_datetime(s)
    if grain == "Day":
        return s.dt.normalize()
    if grain == "Week":                       # calendar week, Monday start
        return (s - pd.to_timedelta(s.dt.weekday, unit="D")).dt.normalize()
    if grain == "Month":
        return s.dt.to_period("M").dt.start_time
    if grain == "Quarter":
        return s.dt.to_period("Q").dt.start_time
    if grain == "Half Year":
        return pd.to_datetime(dict(year=s.dt.year, month=np.where(s.dt.month <= 6, 1, 7), day=1))
    return pd.to_datetime(dict(year=s.dt.year, month=1, day=1))


def period_start_scalar(ts, grain):
    return period_start(pd.Series([pd.Timestamp(ts)]), grain).iloc[0]


def calendar_index(start, end, grain) -> pd.DatetimeIndex:
    step = {"Day": pd.DateOffset(days=1), "Week": pd.DateOffset(weeks=1), "Month": pd.DateOffset(months=1),
            "Quarter": pd.DateOffset(months=3), "Half Year": pd.DateOffset(months=6),
            "Year": pd.DateOffset(years=1)}[grain]
    out, cur = [], period_start_scalar(start, grain)
    last = period_start_scalar(end, grain)
    while cur <= last:
        out.append(cur)
        cur = cur + step
    return pd.DatetimeIndex(out)


def period_label(ts, grain) -> str:
    ts = pd.Timestamp(ts)
    if grain == "Day":
        return ts.strftime("%a %d-%b-%Y")
    if grain == "Week":
        return f"W{ts.isocalendar()[1]:02d} · {ts:%d-%b-%y}"
    if grain == "Month":
        return ts.strftime("%b-%Y")
    if grain == "Quarter":
        return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"
    if grain == "Half Year":
        return f"H{1 if ts.month <= 6 else 2} {ts.year}"
    return str(ts.year)


def series(df, date_col, grain, cols, start=None, end=None) -> pd.DataFrame:
    """Calendar-complete time series (empty days/weeks/... are shown as zero)."""
    d = df.dropna(subset=[date_col])
    if start is not None:
        d = d[(d[date_col] >= pd.Timestamp(start)) & (d[date_col] <= pd.Timestamp(end))]
    if d.empty:
        return pd.DataFrame(columns=["Period", "Label"] + list(cols))
    d = d.assign(Period=period_start(d[date_col], grain))
    g = d.groupby("Period")[list(cols)].sum()
    lo = pd.Timestamp(start) if start is not None else d[date_col].min()
    hi = pd.Timestamp(end) if end is not None else d[date_col].max()
    g = g.reindex(calendar_index(lo, hi, grain), fill_value=0.0)
    g.index.name = "Period"
    g = g.reset_index()
    g["Label"] = [period_label(t, grain) for t in g["Period"]]
    return g


# ---------------------------------------------------------------- aggregations
def summarise(df, by, cols=("Value_L", "Qty", "Invoice_L", "Coll_L", "Out_L")) -> pd.DataFrame:
    g = df.groupby(by, dropna=False)[list(cols)].sum()
    g["Lines"] = df.groupby(by, dropna=False).size()
    return g.reset_index()


def top_n(df, by, measure, n=10) -> pd.DataFrame:
    g = df.groupby(by)[measure].sum().sort_values(ascending=False).head(n).reset_index()
    return g.iloc[::-1]          # reversed so the biggest bar is at the top of a horizontal chart


def pivot(df, rows, cols, value, aggfunc="sum") -> pd.DataFrame:
    return pd.pivot_table(df, index=rows, columns=cols if cols else None, values=value,
                          aggfunc=aggfunc, margins=True, margins_name="Total", fill_value=0)


def fmt(x, d=2) -> str:
    return f"{x:,.{d}f}"


# ---------------------------------------------------------------- planned actions
def add_flags(df: pd.DataFrame, asof) -> pd.DataFrame:
    asof = pd.Timestamp(asof)
    d = df.copy()
    d["DaysPastDue"] = (asof - d["DueDate"]).dt.days
    d["F_NoSchedule"] = d["ScheduleShipDate"].isna()
    d["F_ScheduleSlip"] = (d["ScheduleShipDate"] > d["RequestDate"]) & d["RequestDate"].notna()
    d["F_RequestPushed"] = (d["RequestDate"] > d["InitialRequestDate"]) & d["InitialRequestDate"].notna()
    d["F_NoPromise"] = d["PromisedDate"].isna()
    d["F_NoSO"] = d["SO"].eq("No SO")
    d["F_NoMapping"] = d["L4"].eq("Not Mapped")
    d["F_Overdue"] = (d["Out_L"] > 0) & (d["DaysPastDue"] > 0)
    d["F_DueIn7"] = (d["Out_L"] > 0) & (d["DaysPastDue"] <= 0) & (d["DaysPastDue"] >= -7)
    return d


ACTIONS = [  # flag, area, issue, planned action, value measure
    ("F_Overdue", "Collection", "Outstanding past due date", "Escalate to customer / sales owner; commit payment date", "Out_L"),
    ("F_DueIn7", "Collection", "Outstanding falling due in 7 days", "Send payment reminder; confirm payment plan", "Out_L"),
    ("F_ScheduleSlip", "Supply", "Schedule ship date later than request date", "Expedite with factory / re-negotiate date with customer", "Value_L"),
    ("F_NoSchedule", "Supply", "No schedule ship date", "Planning to confirm and publish ship date", "Value_L"),
    ("F_NoPromise", "Supply", "No promised date", "Sales ops to commit promise date to customer", "Value_L"),
    ("F_RequestPushed", "Demand", "Request date pushed vs initial request", "Confirm customer re-baseline in writing / update SO", "Value_L"),
    ("F_NoSO", "Dependency", "Invoice line without SO reference", "Link to SO / contract in Oracle", "Value_L"),
    ("F_NoMapping", "Dependency", "Product hierarchy (L4) not mapped", "Master data to map item to EPH hierarchy", "Value_L"),
]


def action_summary(df_flagged) -> pd.DataFrame:
    rows = []
    for flag, area, issue, action, meas in ACTIONS:
        m = df_flagged[flag]
        rows.append(dict(Area=area, Issue=issue, Lines=int(m.sum()),
                         SOs=df_flagged.loc[m, "SO"].nunique(),
                         Value_L=df_flagged.loc[m, "Value_L"].sum(),
                         Outstanding_L=df_flagged.loc[m, "Out_L"].sum(),
                         Qty=df_flagged.loc[m, "Qty"].sum(), PlannedAction=action, _flag=flag))
    return pd.DataFrame(rows)


def ageing(df_flagged) -> pd.DataFrame:
    o = df_flagged[df_flagged["Out_L"] > 0].copy()
    o["Bucket"] = pd.cut(o["DaysPastDue"], [-10**6, 0, 30, 60, 90, 10**6],
                         labels=["Not yet due", "1-30 days", "31-60 days", "61-90 days", ">90 days"])
    return o.groupby("Bucket", observed=False)["Out_L"].sum().reset_index()


def so_dependency(df_flagged) -> pd.DataFrame:
    g = df_flagged.groupby("SO")
    t = pd.DataFrame({
        "Customer": g["Customer"].first(),
        "Main lines": g.apply(lambda x: x.loc[x.LineType == "Main", "MainLine"].nunique()),
        "Sub lines": g.apply(lambda x: (x.LineType == "Sub").sum()),
        "Value_L": g["Value_L"].sum(), "Qty": g["Qty"].sum(),
        "Sub-item value_L": g.apply(lambda x: x.loc[x.LineType == "Sub", "Value_L"].sum()),
        "Outstanding_L": g["Out_L"].sum(),
        "Overdue lines": g["F_Overdue"].sum(), "Late-schedule lines": g["F_ScheduleSlip"].sum(),
        "No-schedule lines": g["F_NoSchedule"].sum(),
    })
    t["Sub-item share %"] = np.where(t["Value_L"] != 0, t["Sub-item value_L"] / t["Value_L"] * 100, 0)
    t["Open actions"] = t[["Overdue lines", "Late-schedule lines", "No-schedule lines"]].sum(axis=1)
    return t.reset_index().sort_values("Open actions", ascending=False)


def collection_insights(d) -> list[str]:
    inv, col, out = d.Invoice_L.sum(), d.Coll_L.sum(), d.Out_L.sum()
    if inv == 0:
        return ["No invoices in the current selection."]
    other = inv - col - out
    s = [f"Of ₹{inv:,.2f} L invoiced (incl. tax), ₹{col:,.2f} L ({col/inv:.1%}) is recorded as collected and ₹{out:,.2f} L ({out/inv:.1%}) is outstanding."]
    if abs(other) > 0.005 * abs(inv):
        s.append(f"₹{other:,.2f} L ({other/inv:.1%}) is neither collected nor outstanding in the data (credit notes, advances, adjustments or cleared receipts not tagged to the invoice) — reconcile in Oracle AR.")
    neg = d[d.Coll_L < 0]
    if len(neg):
        s.append(f"{len(neg)} lines carry negative collections (₹{neg.Coll_L.sum():,.2f} L) — reversals / refunds to be validated.")
    c = d.groupby("Customer")["Out_L"].sum().sort_values(ascending=False)
    if len(c) and c.iloc[0] > 0:
        s.append(f"Largest outstanding customer: {c.index[0]} — ₹{c.iloc[0]:,.2f} L ({c.iloc[0]/out:.1%} of outstanding); top 5 hold {c.head(5).sum()/out:.1%}.")
    l2 = d.groupby("L2")[["Invoice_L", "Out_L"]].sum()
    l2 = l2[l2.Invoice_L > 0].assign(p=lambda x: x.Out_L / x.Invoice_L).sort_values("p", ascending=False)
    if len(l2):
        s.append(f"Highest outstanding ratio by product line: {l2.index[0]} at {l2.p.iloc[0]:.1%} of its invoices.")
    od = d[(d.Out_L > 0) & (d.DaysPastDue > 0)].Out_L.sum() if "DaysPastDue" in d else 0
    if out > 0:
        s.append(f"Overdue as per payment terms (as-of date): ₹{od:,.2f} L ({od/out:.1%} of outstanding); the balance is not yet due.")
    return s
