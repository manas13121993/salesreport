"""Standalone script - builds a static dark-theme HTML report (no Streamlit / no internet needed).
Usage:  python export_report.py [path/to/Raw Data for Dashboard.xlsx] [Day|Week|Month|Quarter|Half Year|Year]
"""
import base64, io, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import utils as U

src = sys.argv[1] if len(sys.argv) > 1 else U.DATA_FILE
grain = sys.argv[2] if len(sys.argv) > 2 else "Day"
df = U.load_data(src)
F = U.add_flags(df, pd.Timestamp.today())
start, end = df.InvDate.min(), df.InvDate.max()
P = U.PALETTE

plt.rcParams.update({"figure.facecolor": U.BG, "axes.facecolor": U.BG, "savefig.facecolor": U.BG,
                     "text.color": U.TEXT, "axes.labelcolor": U.TEXT, "xtick.color": U.TEXT, "ytick.color": U.TEXT,
                     "axes.edgecolor": U.GRID, "axes.titlecolor": U.VERTIV_YELLOW, "axes.titlesize": 14,
                     "grid.color": U.GRID, "axes.grid": True, "axes.axisbelow": True})


def img(fig):
    b = io.BytesIO(); fig.savefig(b, format="png", dpi=110, bbox_inches="tight"); plt.close(fig)
    return '<img style="max-width:100%;margin:10px 0" src="data:image/png;base64,' + base64.b64encode(b.getvalue()).decode() + '">'


charts = []
ts = U.series(df, "InvDate", grain, ["Value_L", "Qty"], start, end)
fig, ax = plt.subplots(figsize=(13, 4.5))
ax.bar(ts.Label, ts.Value_L, color=P[0], label="Value (Rs L)")
ax.tick_params(axis="x", rotation=60)
ax2 = ax.twinx(); ax2.plot(ts.Label, ts.Qty, color=P[1], marker="o", lw=2.5, label="Quantity"); ax2.grid(False)
ax.set_title(f"Value and quantity by {grain.lower()}"); fig.legend(loc="upper right")
charts.append(img(fig))

fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
g = df.groupby("L1")["Value_L"].sum()
axs[0].pie(g, labels=g.index, colors=P, autopct="%1.0f%%", wedgeprops=dict(width=.45, edgecolor=U.BG), textprops={"color": U.TEXT})
axs[0].set_title("Value by business unit")
g = df.groupby("L2")["Qty"].sum().nlargest(8)
axs[1].pie(g, labels=g.index, colors=P, autopct="%1.0f%%", wedgeprops=dict(edgecolor=U.BG), textprops={"color": U.TEXT, "fontsize": 8})
axs[1].set_title("Quantity by product line")
charts.append(img(fig))

fig, axs = plt.subplots(1, 2, figsize=(13, 5))
for ax, m, c, t in [(axs[0], "Value_L", P[0], "Top 10 customers - value (Rs L)"), (axs[1], "Qty", P[3], "Top 10 customers - quantity")]:
    g = U.top_n(df, "Customer", m); ax.barh(g.Customer.str[:28], g[m], color=c); ax.set_title(t)
charts.append(img(fig))

g = df.groupby("L2")[["Coll_L", "Out_L"]].sum()
fig, ax = plt.subplots(figsize=(13, 4.5)); x = range(len(g))
ax.bar([i - .2 for i in x], g.Coll_L, .4, color="#00E676", label="Collection"); ax.bar([i + .2 for i in x], g.Out_L, .4, color="#FF3D81", label="Outstanding")
ax.set_xticks(list(x)); ax.set_xticklabels(g.index, rotation=60, ha="right"); ax.legend(); ax.set_title("Collection vs outstanding by product line (Rs L)")
charts.append(img(fig))

# ---- Collection vs outstanding: graphical analysis
inv, col, out = df.Invoice_L.sum(), df.Coll_L.sum(), df.Out_L.sum()
other = inv - col - out
od = F.loc[F.F_Overdue, "Out_L"].sum()
fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
for ax, v, t, c in [(axs[0], col / inv * 100, "Collected % of invoiced", "#00E676"), (axs[1], out / inv * 100, "Outstanding % of invoiced", "#FF3D81"),
                    (axs[2], od / out * 100 if out else 0, "Overdue % of outstanding", "#FF9100")]:
    vv = max(min(v, 100), 0)
    ax.pie([vv, 100 - vv], colors=[c, U.GRID], startangle=90, counterclock=False, wedgeprops=dict(width=.28, edgecolor=U.BG))
    ax.text(0, 0, f"{v:.1f}%", ha="center", va="center", fontsize=22, color=c, weight="bold"); ax.set_title(t)
charts.append(img(fig))
fig, ax = plt.subplots(figsize=(13, 4.2))
ax.bar(["Invoiced", "Collected", "Outstanding", "Not tracked"], [inv, col, out, other], color=["#FF7A00", "#00E676", "#FF3D81", "#FF9100"])
for i, v in enumerate([inv, col, out, other]): ax.text(i, v, f"{v:,.0f}", ha="center", va="bottom", color=U.TEXT)
ax.set_title("Invoice position (Rs L): invoiced vs collected, outstanding and not tracked")
charts.append(img(fig))
cs = df.groupby("Customer")["Out_L"].sum().sort_values(ascending=False)
fig, axs = plt.subplots(1, 2, figsize=(13, 4.6))
t5 = cs.head(10).iloc[::-1]; axs[0].barh(t5.index.str[:28], t5.values, color=P[2]); axs[0].set_title("Top 10 customers by outstanding (Rs L)")
r = df.groupby("L2")[["Invoice_L", "Coll_L", "Out_L"]].sum(); r = r[r.Invoice_L > 0]
x = range(len(r)); axs[1].bar([i - .2 for i in x], r.Coll_L / r.Invoice_L * 100, .4, color="#00E676", label="Collected %")
axs[1].bar([i + .2 for i in x], r.Out_L / r.Invoice_L * 100, .4, color="#FF3D81", label="Outstanding %")
axs[1].set_xticks(list(x)); axs[1].set_xticklabels(r.index.str.replace("L2_", ""), rotation=70, ha="right", fontsize=8); axs[1].legend(); axs[1].set_title("% of invoiced by product line")
charts.append(img(fig))

kp = [("Value (Rs L)", df.Value_L.sum()), ("Quantity", df.Qty.sum()), ("Invoiced (Rs L)", df.Invoice_L.sum()),
      ("Collected (Rs L)", df.Coll_L.sum()), ("Outstanding (Rs L)", df.Out_L.sum())]
cards = "".join(f'<div style="background:{U.PANEL};border-left:5px solid {U.VERTIV_YELLOW};padding:12px 18px;border-radius:8px">'
                f'<div style="color:{U.MUTED};font-size:12px">{k}</div><div style="color:{U.VERTIV_YELLOW};font-size:26px;font-weight:700">{v:,.2f}</div></div>' for k, v in kp)
html = (f'<html><head><meta charset="utf-8"></head><body style="background:{U.BG};color:{U.TEXT};font-family:Segoe UI,Arial;margin:24px">'
        f'<h1 style="color:{U.VERTIV_YELLOW}">Vertiv Sales Report</h1>'
        f'<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:12px">{cards}</div>'
        f'<h2 style="color:{U.VERTIV_YELLOW}">Collection vs outstanding - analysis</h2>' + "".join(charts) + "</body></html>")
out = Path(__file__).parent / "output" / "sales_report.html"
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding="utf-8")
print("Written", out)
