"""Vertiv Sales Report Dashboard  —  run with:  streamlit run app.py"""
import itertools
from datetime import date

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import utils as U

st.set_page_config(page_title="Vertiv Sales Report Dashboard", page_icon="🟡", layout="wide")

# ------------------------------------------------------------------ styling
st.markdown(f"""
<style>
.stApp {{ background:{U.BG}; color:{U.TEXT}; }}
[data-testid="stSidebar"] {{ background:{U.PANEL}; }}
h1,h2,h3,h4 {{ color:{U.VERTIV_YELLOW} !important; }}
p, label, span, li, div {{ color:{U.TEXT}; }}
.kpi {{ background:{U.PANEL}; border-radius:10px; padding:12px 14px; margin-bottom:10px;
        border-left:5px solid var(--c); box-shadow:0 0 0 1px {U.GRID}; min-height:92px; }}
.kpi .l {{ font-size:12px; color:{U.MUTED}; text-transform:uppercase; letter-spacing:.06em; }}
.kpi .v {{ font-size:25px; font-weight:700; color:var(--c); line-height:1.25; }}
.kpi .s {{ font-size:12px; color:{U.MUTED}; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.note {{ background:{U.PANEL}; border-left:4px solid {U.VERTIV_YELLOW}; padding:10px 14px; border-radius:6px; margin:6px 0; }}

/* ---- filters: black background, visible light text ---- */
[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-baseweb="input"] > div,
[data-testid="stSidebar"] input,
[data-testid="stFileUploaderDropzone"] {{ background:#000 !important; color:#FFFFFF !important; border-color:#555 !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] *,
[data-testid="stSidebar"] input {{ color:#FFFFFF !important; -webkit-text-fill-color:#FFFFFF !important; }}
[data-testid="stSidebar"] input::placeholder {{ color:#A7A8AA !important; -webkit-text-fill-color:#A7A8AA !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] svg {{ fill:#FFFFFF !important; }}
[data-baseweb="tag"] {{ background:{U.VERTIV_YELLOW} !important; }}
[data-baseweb="tag"] * {{ color:#000 !important; -webkit-text-fill-color:#000 !important; }}
[data-baseweb="popover"], [data-baseweb="popover"] > div, [data-baseweb="menu"],
[data-baseweb="popover"] ul, [data-baseweb="popover"] li, div[role="listbox"], ul[role="listbox"] {{ background:#000 !important; color:#FFFFFF !important; }}
[data-baseweb="popover"] li *, [data-baseweb="menu"] *, div[role="option"] *, li[role="option"] * {{ color:#FFFFFF !important; -webkit-text-fill-color:#FFFFFF !important; }}
li[role="option"]:hover, li[role="option"][aria-selected="true"], div[role="option"]:hover {{ background:#2A2A2A !important; }}
[data-testid="stSidebar"] [data-testid="stDateInput"] input {{ background:#000 !important; }}
</style>""", unsafe_allow_html=True)

_keys = itertools.count()


def kpi(col, label, value, sub="", color=U.VERTIV_YELLOW):
    col.markdown(f'<div class="kpi" style="--c:{color}"><div class="l">{label}</div>'
                 f'<div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def show(fig, h=380, legend=True):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=U.TEXT), colorway=U.PALETTE, height=h, showlegend=legend,
                      margin=dict(l=10, r=10, t=45, b=10), title_font=dict(color=U.VERTIV_YELLOW, size=15),
                      legend=dict(font=dict(color=U.TEXT), orientation="h", y=-0.2))
    fig.update_xaxes(gridcolor=U.GRID, tickfont=dict(color=U.TEXT), title_font=dict(color=U.MUTED))
    fig.update_yaxes(gridcolor=U.GRID, tickfont=dict(color=U.TEXT), title_font=dict(color=U.MUTED))
    st.plotly_chart(fig, use_container_width=True, key=f"c{next(_keys)}")


def table(df, **kw):
    st.dataframe(df, use_container_width=True, **kw)


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner="Reading Raw Data for Dashboard …")
def get_data(file_bytes=None):
    return U.load_data(file_bytes if file_bytes is not None else U.DATA_FILE)


st.sidebar.title("🟡 Filters")
up = st.sidebar.file_uploader("Use another raw-data file (optional)", type=["xlsx"])
data = get_data(up if up is not None else None)

# --- business hierarchy (cascading)
f = data
l1 = st.sidebar.multiselect("L1 Business Unit Text ID", sorted(f.L1.unique()))
if l1:
    f = f[f.L1.isin(l1)]
l2 = st.sidebar.multiselect("L2 Product Line Text ID", sorted(f.L2.unique()))
if l2:
    f = f[f.L2.isin(l2)]

# --- SO wise
so = st.sidebar.multiselect("Sales Order (SO) – type to search", sorted(f.SO.unique()))
if so:
    f = f[f.SO.isin(so)]

# --- line hierarchy: main item -> sub items
st.sidebar.markdown("**Line Number hierarchy**")
mode = st.sidebar.radio("Show", ["Main + sub items", "Main items only", "Sub items only"], horizontal=False)
if mode == "Main items only":
    f = f[f.LineType == "Main"]
elif mode == "Sub items only":
    f = f[f.LineType == "Sub"]
mains = st.sidebar.multiselect("Main item line (e.g. 1.1)", sorted(f.MainLine.unique(), key=lambda s: [int(p) if p.isdigit() else 0 for p in s.split(".")]))
if mains:
    f = f[f.MainLine.isin(mains)]
subs = st.sidebar.multiselect("Sub item line (e.g. 1.1.3) under chosen main item",
                              sorted(f.loc[f.LineType == "Sub", "Line"].unique(), key=lambda s: [int(p) for p in s.split(".")]))
if subs:
    f = f[f.Line.isin(subs) | (f.LineType == "Main")] if mode != "Sub items only" else f[f.Line.isin(subs)]

with st.sidebar.expander("More filters"):
    for c, lab in [("Zone", "Zone"), ("GTM", "GTM"), ("Customer", "Customer"), ("SupplyType", "Supply type")]:
        sel = st.multiselect(lab, sorted(f[c].unique()), key=f"x_{c}")
        if sel:
            f = f[f[c].isin(sel)]

base = f                                          # everything except the date window

# --- time controls
st.sidebar.markdown("**Time view (Invoice date)**")
if base.empty:
    st.warning("No data for the selected filters."); st.stop()
dmin, dmax = base.InvDate.min().date(), base.InvDate.max().date()
start, end = dmin, dmax
grain = st.sidebar.selectbox("View by", U.GRAINS, index=2,
                             help="Day / Week (Mon-Sun) / Month / Quarter / Half Year / Year – calendar aligned")
f = base[(base.InvDate >= pd.Timestamp(start)) & (base.InvDate <= pd.Timestamp(end))]
pstart = U.period_start(f.InvDate, grain)
plabels = {p: U.period_label(p, grain) for p in sorted(pstart.unique())}
choice = st.sidebar.selectbox(f"Drill to a {grain.lower()}", ["All periods"] + list(plabels.values()))
if choice != "All periods":
    pick = [k for k, v in plabels.items() if v == choice][0]
    f = f[pstart == pick]
asof = st.sidebar.date_input("As-of date for due / overdue", date.today())

st.sidebar.markdown("---")
st.sidebar.markdown("**Current selection**")
st.sidebar.metric("Value (₹ Lakhs)", U.fmt(f.Value_L.sum()))
st.sidebar.metric("Quantity", U.fmt(f.Qty.sum(), 0))
st.sidebar.caption(f"{len(f):,} lines · {f.SO.nunique():,} SOs · {choice}")

if f.empty:
    st.warning("No data for the selected filters."); st.stop()
F = U.add_flags(f, asof)
FB = U.add_flags(base, asof)

st.markdown(f'<div style="border-bottom:4px solid {U.VERTIV_YELLOW};padding-bottom:6px;margin-bottom:8px"><span style="background:{U.VERTIV_YELLOW};color:#000;font-weight:800;padding:4px 10px;letter-spacing:.12em">VERTIV</span> <span style="color:{U.VERTIV_YELLOW};font-size:26px;font-weight:700;margin-left:10px">Sales Report Dashboard</span></div>', unsafe_allow_html=True)
st.caption(f"{start:%d-%b-%Y} → {end:%d-%b-%Y} · {grain} view · Source: Raw Data for Dashboard · Values in ₹ Lakhs, quantities in units")

tabs = st.tabs(["Executive View", "Demand", "Supply", "Dependencies & Actions",
                "Collection vs Outstanding", "Pivots & Line Hierarchy", "Data"])

# ================================================================== EXECUTIVE
with tabs[0]:
    c = st.columns(6)
    kpi(c[0], "Sales value (₹ L)", U.fmt(f.Value_L.sum()))
    kpi(c[1], "Quantity", U.fmt(f.Qty.sum(), 0), color="#00E5FF")
    kpi(c[2], "Invoice incl. tax (₹ L)", U.fmt(f.Invoice_L.sum()), color="#76FF03")
    kpi(c[3], "Collected (₹ L)", U.fmt(f.Coll_L.sum()), color="#00E676")
    kpi(c[4], "Outstanding (₹ L)", U.fmt(f.Out_L.sum()), color="#FF3D81")
    kpi(c[5], "Sales orders", f"{f.SO.nunique():,}", f"{len(f):,} lines · {f.Customer.nunique():,} customers", "#FF9100")

    st.subheader("Top value and top quantity")
    dims = [("Customer", "Customer"), ("SO", "Sales order"), ("L2", "Product line"), ("Zone", "Zone")]
    c = st.columns(4)
    for i, (d, lab) in enumerate(dims):
        g = f.groupby(d)[["Value_L", "Qty"]].sum()
        kpi(c[i], f"Top value · {lab}", g.Value_L.idxmax(), f"₹ {U.fmt(g.Value_L.max())} L", U.PALETTE[i])
    c = st.columns(4)
    for i, (d, lab) in enumerate(dims):
        g = f.groupby(d)[["Value_L", "Qty"]].sum()
        kpi(c[i], f"Top quantity · {lab}", g.Qty.idxmax(), f"{U.fmt(g.Qty.max(), 0)} units", U.PALETTE[i + 4])

    ts = U.series(f, "InvDate", grain, ["Value_L", "Qty"], start, end)
    fig = go.Figure()
    fig.add_bar(x=ts.Label, y=ts.Value_L, name="Value (₹ L)", marker_color="#FF7A00")
    fig.add_scatter(x=ts.Label, y=ts.Qty, name="Quantity", yaxis="y2", mode="lines+markers",
                    line=dict(color="#00E5FF", width=3))
    fig.update_layout(title=f"Value and quantity by {grain.lower()}", xaxis=dict(type="category"),
                      yaxis=dict(title="₹ Lakhs"), yaxis2=dict(title="Quantity", overlaying="y", side="right", showgrid=False))
    show(fig)

    if grain in ("Day", "Week"):      # calendar aligned view
        ts = U.series(f, "InvDate", "Day", ["Value_L", "Qty"], start, end)
        ts["wk"] = U.period_start(ts.Period, "Week")
        ts["dow"] = ts.Period.dt.weekday
        z = ts.pivot(index="dow", columns="wk", values="Value_L")
        txt = ts.pivot(index="dow", columns="wk", values="Period").apply(lambda s: s.dt.strftime("%d-%b"))
        hm = go.Figure(go.Heatmap(z=z.values, x=[U.period_label(w, "Week") for w in z.columns],
                                  y=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], text=txt.values,
                                  texttemplate="%{text}<br>%{z:.1f}", colorscale=[[0, "#1B2430"], [.4, "#00E5FF"], [.7, "#FF7A00"], [1, "#FF3D81"]]))
        hm.update_layout(title="Calendar view – value (₹ L) per day", yaxis=dict(autorange="reversed"))
        show(hm, 360, False)

    c1, c2, c3 = st.columns(3)
    with c1:
        g = f.groupby("L1")["Value_L"].sum().reset_index()
        show(px.pie(g, names="L1", values="Value_L", hole=0.55, title="Value share by business unit"), 340)
    with c2:
        g = f.groupby("L2")["Qty"].sum().nlargest(8).reset_index()
        show(px.pie(g, names="L2", values="Qty", title="Quantity share by product line"), 340)
    with c3:
        g = f.groupby("GTM")["Value_L"].sum().sort_values(ascending=False).reset_index()
        show(px.bar(g, x="GTM", y="Value_L", color="GTM", title="Value by go-to-market (₹ L)"), 340, False)
    c1, c2 = st.columns(2)
    with c1:
        g = U.top_n(f, "Customer", "Value_L")
        show(px.bar(g, x="Value_L", y="Customer", orientation="h", color="Value_L",
                    color_continuous_scale=["#00E5FF", "#FF7A00", "#FF3D81"], title="Top 10 customers by value (₹ L)"), 420, False)
    with c2:
        g = U.top_n(f, "Customer", "Qty")
        show(px.bar(g, x="Qty", y="Customer", orientation="h", color="Qty",
                    color_continuous_scale=["#76FF03", "#FF9100", "#F50057"], title="Top 10 customers by quantity"), 420, False)
    st.subheader("Business unit × product line")
    pv = U.pivot(f, ["L1", "L2"], None, ["Value_L", "Qty"])
    table(pv.rename(columns={"Value_L": "Value (₹ L)"}).style.format("{:,.2f}"))

# ================================================================== DEMAND
with tabs[1]:
    st.subheader("Demand – what customers ordered and when they want it")
    B = base
    c = st.columns(5)
    kpi(c[0], "Order value (₹ L)", U.fmt(f.Value_L.sum()), "invoiced lines in selection")
    kpi(c[1], "Order quantity", U.fmt(f.Qty.sum(), 0), color="#00E5FF")
    kpi(c[2], "Avg order age at invoice (days)", U.fmt((f.InvDate - f.SODate).dt.days.mean(), 0), "SO date → invoice", "#76FF03")
    kpi(c[3], "Lines with request date pushed", f"{F.F_RequestPushed.sum():,}", f"₹ {U.fmt(F.loc[F.F_RequestPushed, 'Value_L'].sum())} L", "#FF3D81")
    push = (f.RequestDate - f.InitialRequestDate).dt.days
    kpi(c[4], "Avg push-out (days)", U.fmt(push[push > 0].mean() if (push > 0).any() else 0, 0), "request vs initial request", "#FF9100")
    lo, hi = pd.Timestamp(start) - pd.Timedelta(days=180), pd.Timestamp(end) + pd.Timedelta(days=365)
    ts = {}
    for lab, col in [("Orders booked (SO date)", "SODate"), ("Customer request date", "RequestDate"),
                     ("Initial request date", "InitialRequestDate")]:
        s = U.series(B, col, grain if grain != "Day" else "Week", ["Value_L"], lo - pd.Timedelta(days=700), hi)
        s["Series"] = lab; ts[lab] = s
    d = pd.concat(ts.values())
    d = d[d.Value_L != 0]
    show(px.bar(d, x="Label", y="Value_L", color="Series", barmode="group", title=f"Demand timeline by {'week' if grain=='Day' else grain.lower()} (₹ L)",
                category_orders={"Label": list(dict.fromkeys(d.sort_values("Period").Label))}), 420)
    c1, c2, c3 = st.columns(3)
    with c1:
        g = f.groupby("Zone")["Value_L"].sum().reset_index()
        show(px.pie(g, names="Zone", values="Value_L", hole=0.55, title="Demand value by zone"), 340)
    with c2:
        g = f.groupby("Vertical")["Qty"].sum().sort_values(ascending=False).head(10).reset_index()
        show(px.bar(g, x="Vertical", y="Qty", color="Vertical", title="Demand quantity by vertical"), 340, False)
    with c3:
        g = U.top_n(f, "L2", "Value_L", 10)
        show(px.bar(g, x="Value_L", y="L2", orientation="h", color="L2", title="Demand value by product line (₹ L)"), 340, False)
    st.markdown("**Pivot – Zone × Business unit (₹ Lakhs)**")
    table(U.pivot(f, "Zone", "L1", "Value_L").style.format("{:,.2f}"))
    st.markdown("**Pivot – Zone × Business unit (Quantity)**")
    table(U.pivot(f, "Zone", "L1", "Qty").style.format("{:,.0f}"))

# ================================================================== SUPPLY
with tabs[2]:
    st.subheader("Supply – what has been planned, shipped and invoiced")
    inv_ok = (f.InvDate <= f.RequestDate) & f.RequestDate.notna()
    c = st.columns(5)
    kpi(c[0], "Supplied (invoiced) value ₹ L", U.fmt(f.Value_L.sum()))
    kpi(c[1], "Supplied quantity", U.fmt(f.Qty.sum(), 0), color="#00E5FF")
    kpi(c[2], "Invoiced on / before request date", f"{f.loc[inv_ok,'Value_L'].sum()/max(f.Value_L.sum(),1e-9):.1%}", "by value", "#76FF03")
    kpi(c[3], "Schedule later than request", f"{F.F_ScheduleSlip.sum():,} lines", f"₹ {U.fmt(F.loc[F.F_ScheduleSlip,'Value_L'].sum())} L", "#FF3D81")
    kpi(c[4], "No schedule ship date", f"{F.F_NoSchedule.sum():,} lines", f"₹ {U.fmt(F.loc[F.F_NoSchedule,'Value_L'].sum())} L", "#FF9100")
    ts = U.series(base, "InvDate", grain, ["Value_L", "Qty"], start, end)
    fig = go.Figure()
    fig.add_bar(x=ts.Label, y=ts.Value_L, name="Supplied value (₹ L)", marker_color="#00E676")
    fig.add_scatter(x=ts.Label, y=ts.Qty, name="Supplied quantity", yaxis="y2", line=dict(color="#FF9100", width=3), mode="lines+markers")
    fig.update_layout(title=f"Supply (invoicing) by {grain.lower()}", xaxis=dict(type="category"),
                      yaxis2=dict(overlaying="y", side="right", showgrid=False, title="Quantity"))
    show(fig)
    gg = grain if grain != "Day" else "Week"
    parts = []
    for lab, col in [("Customer request date", "RequestDate"), ("Schedule ship date", "ScheduleShipDate"),
                     ("Promised date", "PromisedDate"), ("Invoiced", "InvDate")]:
        s = U.series(base, col, gg, ["Value_L"], lo - pd.Timedelta(days=700), hi); s["Series"] = lab; parts.append(s)
    d = pd.concat(parts); d = d[d.Value_L != 0]
    show(px.bar(d, x="Label", y="Value_L", color="Series", barmode="group",
                title=f"Demand vs supply plan by {gg.lower()} (₹ L)",
                category_orders={"Label": list(dict.fromkeys(d.sort_values("Period").Label))}), 430)
    c1, c2, c3 = st.columns(3)
    with c1:
        g = f.groupby("SupplyType")["Value_L"].sum().reset_index()
        show(px.pie(g, names="SupplyType", values="Value_L", hole=0.55, title="Supply type mix (value)"), 340)
    with c2:
        g = f.groupby("SubInv")["Qty"].sum().sort_values(ascending=False).head(8).reset_index()
        show(px.bar(g, x="SubInv", y="Qty", color="SubInv", title="Quantity by dispatch inventory"), 340, False)
    with c3:
        g = U.top_n(f, "SalesOrigin", "Value_L", 10)
        show(px.bar(g, x="Value_L", y="SalesOrigin", orientation="h", color="SalesOrigin", title="Supply value by sales origin (₹ L)"), 340, False)
    st.markdown("**Pivot – Product line × Supply type (₹ Lakhs)**")
    table(U.pivot(f, "L2", "SupplyType", "Value_L").style.format("{:,.2f}"))

# ================================================================== DEPENDENCIES & ACTIONS
with tabs[3]:
    st.subheader("Dependencies and planned actions")
    st.caption(f"Due date = invoice date + payment-term days · as-of {asof:%d-%b-%Y}")
    A = U.action_summary(F)
    show_a = A.drop(columns="_flag").rename(columns={"Value_L": "Value (₹ L)", "Outstanding_L": "Outstanding (₹ L)", "PlannedAction": "Planned action"})
    c1, c2 = st.columns([1.2, 1])
    with c1:
        table(show_a.style.format({"Value (₹ L)": "{:,.2f}", "Outstanding (₹ L)": "{:,.2f}", "Qty": "{:,.0f}"}))
    with c2:
        show(px.bar(A.sort_values("Lines"), x="Lines", y="Issue", color="Area", orientation="h", title="Open items by issue"), 380)
    st.markdown("**Collection plan – outstanding by due week (₹ L)**")
    o = F[F.Out_L > 0].copy()
    o["DueWeek"] = U.period_start(o.DueDate, "Week")
    g = o.groupby("DueWeek")["Out_L"].sum().reset_index()
    g["Label"] = [U.period_label(t, "Week") for t in g.DueWeek]
    g["Status"] = np.where(g.DueWeek < pd.Timestamp(asof), "Overdue", "Upcoming")
    show(px.bar(g, x="Label", y="Out_L", color="Status", color_discrete_map={"Overdue": "#FF3D81", "Upcoming": "#76FF03"},
                title="Weekly collection plan"), 360)
    st.markdown("**SO dependency – main items and their sub items**")
    dep = U.so_dependency(F)
    table(dep.head(300).style.format({"Value_L": "{:,.2f}", "Qty": "{:,.0f}", "Sub-item value_L": "{:,.2f}",
                                      "Outstanding_L": "{:,.2f}", "Sub-item share %": "{:.1f}"}), height=330)
    st.markdown("**Action list (line level)**")
    sel = st.selectbox("Issue", A.Issue.tolist())
    flag = A.loc[A.Issue == sel, "_flag"].iloc[0]
    cols = ["SO", "Line", "Customer", "ItemDesc", "L2", "Qty", "Value_L", "Out_L", "InvDate", "DueDate", "RequestDate",
            "ScheduleShipDate", "PromisedDate", "DaysPastDue", "SalesPerson"]
    lst = F[F[flag]].sort_values("Out_L" if flag in ("F_Overdue", "F_DueIn7") else "Value_L", ascending=False)[cols]
    table(lst.head(500), height=330)
    st.download_button("Download action list (CSV)", lst.to_csv(index=False).encode(), f"actions_{flag}.csv")

# ================================================================== COLLECTION VS OUTSTANDING
with tabs[4]:
    st.subheader("Collection against invoice vs Outstanding against invoice")
    inv, col, out = F.Invoice_L.sum(), F.Coll_L.sum(), F.Out_L.sum()
    other = inv - col - out
    c = st.columns(5)
    kpi(c[0], "Invoiced incl. tax (₹ L)", U.fmt(inv))
    kpi(c[1], "Collection (₹ L)", U.fmt(col), f"{col/inv:.1%} of invoiced" if inv else "", "#00E676")
    kpi(c[2], "Outstanding (₹ L)", U.fmt(out), f"{out/inv:.1%} of invoiced" if inv else "", "#FF3D81")
    kpi(c[3], "Not tracked (₹ L)", U.fmt(other), "invoice − collection − outstanding", "#FF9100")
    kpi(c[4], "Overdue (₹ L)", U.fmt(F.loc[F.F_Overdue, "Out_L"].sum()), "past payment terms", "#B388FF")
    st.markdown("**Analysis**")
    od = F.loc[F.F_Overdue, "Out_L"].sum()
    g1, g2, g3 = st.columns(3)
    for cc, val, ttl, clr in [(g1, col / inv * 100 if inv else 0, "Collected % of invoiced", "#00E676"),
                              (g2, out / inv * 100 if inv else 0, "Outstanding % of invoiced", "#FF3D81"),
                              (g3, od / out * 100 if out > 0 else 0, "Overdue % of outstanding", "#FF9100")]:
        with cc:
            gf = go.Figure(go.Indicator(mode="gauge+number", value=val, number=dict(suffix="%", font=dict(color=clr)),
                                        title=dict(text=ttl, font=dict(color=U.TEXT, size=14)),
                                        gauge=dict(axis=dict(range=[0, 100], tickcolor=U.TEXT), bar=dict(color=clr),
                                                   bgcolor=U.GRID)))
            show(gf, 250, False)
    w1, w2 = st.columns([1.3, 1])
    with w1:
        wf = go.Figure(go.Waterfall(x=["Invoiced", "Collected", "Outstanding", "Not tracked"],
                                    measure=["absolute", "relative", "relative", "total"],
                                    y=[inv, -col, -out, 0], text=[U.fmt(v, 0) for v in [inv, col, out, other]],
                                    increasing=dict(marker=dict(color="#00E676")), decreasing=dict(marker=dict(color="#FF3D81")),
                                    totals=dict(marker=dict(color="#FF9100")), connector=dict(line=dict(color=U.MUTED))))
        wf.update_layout(title="Invoice bridge – invoiced to collected, outstanding and not tracked (₹ L)")
        show(wf, 380, False)
    with w2:
        cs = F.groupby("Customer")["Out_L"].sum().sort_values(ascending=False)
        conc = pd.DataFrame({"Group": ["Top 1", "Next 4", "All others"],
                             "Out_L": [cs.head(1).sum(), cs.iloc[1:5].sum(), cs.iloc[5:].sum()]})
        conc = conc[conc.Out_L > 0]
        show(px.pie(conc, names="Group", values="Out_L", hole=0.55, title="Outstanding concentration by customer"), 380)
    r = F.groupby("L2")[["Invoice_L", "Coll_L", "Out_L"]].sum()
    r = r[r.Invoice_L > 0].assign(Collected_pct=lambda x: x.Coll_L / x.Invoice_L * 100,
                                   Outstanding_pct=lambda x: x.Out_L / x.Invoice_L * 100).reset_index()
    show(px.bar(r.melt("L2", ["Collected_pct", "Outstanding_pct"]), x="L2", y="value", color="variable", barmode="group",
                color_discrete_map={"Collected_pct": "#00E676", "Outstanding_pct": "#FF3D81"},
                title="Collected % vs outstanding % of invoiced, by product line"), 380)
    c1, c2 = st.columns(2)
    with c1:
        d = pd.DataFrame({"Status": ["Collected", "Outstanding", "Not tracked"], "₹ L": [max(col, 0), max(out, 0), max(other, 0)]})
        show(px.pie(d, names="Status", values="₹ L", hole=0.55, color="Status",
                    color_discrete_map={"Collected": "#00E676", "Outstanding": "#FF3D81", "Not tracked": "#FF9100"},
                    title="Invoice position"), 360)
    with c2:
        a = U.ageing(F)
        show(px.bar(a, x="Bucket", y="Out_L", color="Bucket", title="Outstanding ageing vs due date (₹ L)"), 360, False)
    ts = U.series(F, "InvDate", grain, ["Coll_L", "Out_L"], start, end)
    show(px.bar(ts.melt(["Period", "Label"], ["Coll_L", "Out_L"]), x="Label", y="value", color="variable", barmode="group",
                color_discrete_map={"Coll_L": "#00E676", "Out_L": "#FF3D81"},
                title=f"Collection vs outstanding by {grain.lower()} (₹ L)").update_xaxes(type="category"), 380)
    c1, c2 = st.columns(2)
    with c1:
        g = F.groupby("Customer")[["Coll_L", "Out_L"]].sum().sort_values("Out_L", ascending=False).head(10).reset_index().iloc[::-1]
        show(px.bar(g.melt("Customer"), x="value", y="Customer", color="variable", orientation="h", barmode="group",
                    color_discrete_map={"Coll_L": "#00E676", "Out_L": "#FF3D81"}, title="Top 10 customers by outstanding (₹ L)"), 430)
    with c2:
        g = F.groupby("L2")[["Coll_L", "Out_L"]].sum().reset_index()
        show(px.bar(g.melt("L2"), x="L2", y="value", color="variable", barmode="stack",
                    color_discrete_map={"Coll_L": "#00E676", "Out_L": "#FF3D81"}, title="By product line (₹ L)"), 430)
    st.markdown("**Pivot – Product line × (Collection, Outstanding)**")
    table(U.pivot(F, ["L1", "L2"], None, ["Invoice_L", "Coll_L", "Out_L"]).style.format("{:,.2f}"))

# ================================================================== PIVOTS & LINE HIERARCHY
with tabs[5]:
    st.subheader("Pivot builder")
    dim_opts = ["L1", "L2", "L3", "L4", "Zone", "GTM", "Customer", "SO", "Vertical", "SupplyType", "SalesPerson", "MainLine", "LineType", "PaymentTerms"]
    c = st.columns(3)
    rws = c[0].multiselect("Rows", dim_opts, ["L1", "L2"])
    cl = c[1].selectbox("Columns", ["(none)"] + dim_opts, 0)
    vals = c[2].multiselect("Values", list(U.MEASURES), ["Value (₹ Lakhs)", "Quantity"])
    if rws and vals:
        pv = U.pivot(f, rws, None if cl == "(none)" else cl, [U.MEASURES[v] for v in vals])
        table(pv.style.format("{:,.2f}"), height=420)
        st.download_button("Download pivot (CSV)", pv.to_csv().encode(), "pivot.csv")
    st.subheader("Line hierarchy – SO ▸ main item ▸ sub items")
    hier = f.groupby(["SO", "MainLine", "Line", "LineType"])[["Value_L", "Qty", "Out_L"]].sum().reset_index()
    hier["Item"] = np.where(hier.LineType == "Sub", "      ↳ " + hier.Line, hier.Line)
    hier = hier.sort_values(["SO", "MainLine", "Line"])
    table(hier[["SO", "MainLine", "Item", "LineType", "Value_L", "Qty", "Out_L"]].rename(
        columns={"Value_L": "Value (₹ L)", "Out_L": "Outstanding (₹ L)"}).head(2000).style.format(
        {"Value (₹ L)": "{:,.2f}", "Qty": "{:,.0f}", "Outstanding (₹ L)": "{:,.2f}"}), height=420)

# ================================================================== DATA
with tabs[6]:
    st.subheader("Filtered data")
    cols = ["Invoice", "InvDate", "SO", "SODate", "Customer", "Line", "ItemNo", "ItemDesc", "L1", "L2", "Qty", "Value_L",
            "Invoice_L", "Coll_L", "Out_L", "Zone", "GTM", "PaymentTerms", "RequestDate", "ScheduleShipDate", "PromisedDate"]
    table(f[cols].head(5000), height=500)
    st.download_button("Download filtered data (CSV)", f[cols].to_csv(index=False).encode(), "filtered_sales.csv")
