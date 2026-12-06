"""Plotly sales dashboard. Run with --export for the portable interactive snapshot."""
import argparse
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import os
from pathlib import Path

import certifi
from dotenv import dotenv_values
import plotly.graph_objects as go
import psycopg
from psycopg.rows import dict_row

HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#15364a", "#425c68", "#dce6e9"
TEAL, BLUE, GOLD = "#087a75", "#285680", "#aa581a"
KINDS = ["CONDO", "DETACHED", "TOWNHOUSE", "OTHER"]
ALL = "All markets"


def load_sales():
    url = os.getenv("TRE_BI_URL", "")
    if not url and not (os.getenv("PGSERVICE") or os.getenv("PGHOST")):
        url = dotenv_values(HERE.parent / ".env.bi.local").get("TRE_BI_URL") or ""
        if not url:
            raise RuntimeError("Set TRE_BI_URL or configure a dedicated BI service.")
    tls = {"sslmode": "verify-full", "sslrootcert": certifi.where()} if url else {}
    with psycopg.connect(url, row_factory=dict_row, connect_timeout=20, **tls) as db:
        db.execute("SET TRANSACTION READ ONLY")
        if db.execute("SELECT session_user AS login").fetchone()["login"] != "tre_dashboard":
            raise RuntimeError("Dashboard requires the tre_dashboard login.")
        db.execute("SET LOCAL ROLE tre_p4_bi")
        db.execute("SET LOCAL statement_timeout = '15s'")
        return db.execute((HERE / "sales.sql").read_text(encoding="utf-8")).fetchall()


def label(x, y, text, size=14, color=INK, anchor="left"):
    return dict(xref="paper", yref="paper", x=x, y=y, xanchor=anchor, yanchor="middle",
                text=text, showarrow=False, font=dict(size=size, color=color), align="left")


def months_in_scope(rows):
    first = min(r["completed_on"] for r in rows).replace(day=1)
    last = max(r["completed_on"] for r in rows).replace(day=1)
    months = []
    while first <= last:
        months.append(first)
        first = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    return months


def get_view(rows, months, markets):
    total = sum((r["sale_price_cad"] for r in rows), Decimal(0))
    asking = sum((r["asking_price_cad"] for r in rows), Decimal(0))
    below = sum(r["sale_price_cad"] < r["asking_price_cad"] for r in rows)
    equal = sum(r["sale_price_cad"] == r["asking_price_cad"] for r in rows)
    monthly_count = Counter()
    monthly_value = defaultdict(Decimal)
    mix = Counter()
    for row in rows:
        month = row["completed_on"].replace(day=1)
        monthly_count[month] += 1
        monthly_value[month] += row["sale_price_cad"]
        mix[row["municipality"], row["property_type"]] += 1
    labels = [d.strftime("%b %Y") for d in months]
    counts = [monthly_count[m] for m in months]
    amounts = [float(monthly_value[m]) for m in months]
    bands = [below, equal, len(rows) - below - equal]
    heat = [[mix[city, kind] for kind in KINDS] for city in markets]
    traces = [
        go.Bar(x=labels, y=amounts, name="Sale value (CAD)", marker_color=TEAL, xaxis="x", yaxis="y",
               hovertemplate="%{x}<br>Sale value: CAD %{y:,.2f}<extra></extra>"),
        go.Scatter(x=labels, y=counts, name="Completed sales", mode="lines+markers", xaxis="x", yaxis="y2",
                   line=dict(color=GOLD, width=3), marker=dict(size=8),
                   hovertemplate="%{x}<br>%{y} completed sales<extra></extra>"),
        go.Bar(x=["Below ask","At ask","Above ask"], y=bands, text=bands, textposition="outside",
               marker_color=[BLUE,"#77949e","#b1c8c5"], cliponaxis=False, xaxis="x2", yaxis="y3",
               hovertemplate="%{x}: %{y} sales<extra></extra>", showlegend=False),
        go.Heatmap(z=heat, x=["Condo","Detached","Townhouse","Other"], y=markets, text=heat, texttemplate="%{text}",
                   colorscale=[[0,"#e9f3f1"],[1,"#08756f"]], showscale=False, xgap=3, ygap=3,
                   xaxis="x3", yaxis="y4", hovertemplate="%{y} · %{x}<br>%{z} sales<extra></extra>"),
    ]
    annotations = [
        label(.01,.926,"COMPLETED SALES",13,MUTED), label(.01,.861,f"<b>{len(rows):,}</b>",33),
        label(.245,.926,"TOTAL SALE VALUE · CAD",13,MUTED), label(.245,.861,f"<b>${total:,.0f}</b>",33),
        label(.565,.926,"SALES BELOW ASK",13,MUTED), label(.565,.861,f"<b>{below/len(rows):.0%}</b>" if rows else "—",33),
        label(.805,.926,"SALE / ASK VALUE",13,MUTED), label(.805,.861,f"<b>{total/asking:.2%}</b>" if asking else "—",33),
        label(.01,.732,"<b>Monthly sale value and volume</b>",20),
        label(.01,.660,"Sale value (CAD)",12,MUTED),label(.985,.660,"Completed sales",12,MUTED,"right"),
        label(.01,-.033,"Sale / ask value compares total closing prices with total asking prices. The first and last months may be partial.",13,MUTED),
        label(.01,.313,"<b>Where sales closed against asking price</b>",17),
        label(.53,.313,"<b>Completed sales by market and property type</b>",17),
    ]
    return traces, annotations


def sales_figure(rows):
    if not rows:
        return go.Figure().add_annotation(text="No completed sales in the warehouse", showarrow=False)
    months = months_in_scope(rows)
    cities = sorted({r["municipality"] for r in rows})
    fig = go.Figure()
    views = []
    options = [ALL, *cities]
    for i, market in enumerate(options):
        scope = rows if market == ALL else [r for r in rows if r["municipality"] == market]
        traces, annotations = get_view(scope, months, cities if market == ALL else [market])
        for trace in traces:
            trace.visible = i == 0
            fig.add_trace(trace)
        views.append(annotations)
    buttons = []
    for i, market in enumerate(options):
        visible = [j // 4 == i for j in range(len(fig.data))]
        buttons.append(dict(label=market, method="update", args=[{"visible":visible}, {"annotations":views[i]}]))
    axis = dict(showline=False, zeroline=False, gridcolor=GRID, automargin=True)
    month_labels = [d.strftime("%b %Y") for d in months]
    fig.update_layout(
        title=dict(text="<b>Real estate sales performance</b><br><span style='font-size:14px;color:#425c68'>"
                        f"TotallyRealEstate · Completed transactions · {month_labels[0]} – {month_labels[-1]} · Synthetic course data</span>",
                   x=.045,y=.975,xanchor="left",yanchor="top",font=dict(size=26)),
        font=dict(family="Arial, sans-serif", size=13, color=INK), height=840, autosize=True,
        margin=dict(t=102,b=60,l=73,r=68), paper_bgcolor="white",plot_bgcolor="white", bargap=.36,
        annotations=views[0], legend=dict(orientation="h",x=.99,xanchor="right",y=.738,yanchor="middle",font=dict(size=13)),
        xaxis=dict(domain=[.04,.96],anchor="y",type="category",showgrid=False),
        yaxis=dict(**axis,domain=[.435,.631],rangemode="tozero",nticks=4,tickformat="~s"),
        yaxis2=dict(overlaying="y",anchor="x",side="right",rangemode="tozero",showgrid=False,nticks=5,zeroline=False),
        xaxis2=dict(domain=[.035,.43],anchor="y3",showgrid=False),
        yaxis3=dict(**axis,domain=[.068,.237],rangemode="tozero",nticks=4),
        xaxis3=dict(domain=[.63,.99],anchor="y4",type="category",showgrid=False),
        yaxis4=dict(domain=[.066,.24],anchor="x3",type="category",autorange="reversed",showgrid=False),
        shapes=[dict(type="line",xref="paper",yref="paper",x0=0,x1=1,y0=y,y1=y,line=dict(color=GRID,width=1)) for y in (.79,.369)],
        updatemenus=[dict(buttons=buttons,direction="down",x=1,y=1.105,xanchor="right",yanchor="top",showactive=True,
                          bgcolor="white",bordercolor="#a9bfbd",font=dict(size=14))])
    return fig


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--export",action="store_true",help="Export an offline, interactive Plotly snapshot.")
    parser.add_argument("--port",type=int,default=8050)
    args=parser.parse_args()
    if args.export:
        fig=sales_figure(load_sales())
        fig.write_html(HERE/"sales_dashboard.html",include_plotlyjs=True,full_html=True,default_width="100%",
                       config={"displaylogo":False,"responsive":True},div_id="tre-sales-dashboard")
        return
    from dash import Dash, dcc, html
    app=Dash(__name__,title="TRE Sales Performance")
    # A fresh warehouse query is executed on each page load.
    app.layout=lambda: html.Main(dcc.Graph(figure=sales_figure(load_sales()),config={"displaylogo":False}),
                                 style={"maxWidth":"1350px","minWidth":"850px","margin":"0 auto"})
    app.run(host="127.0.0.1",port=args.port,debug=False)


if __name__=="__main__":
    main()
