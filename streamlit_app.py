"""Who keeps the spread? An interactive tour of our Kalshi market-making research.

Team Bad Fills Only, CUNY Tech Prep. Every number on this page is read from the
small files in data/, which prepare_data.py builds from results/.
"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
ASSETS = HERE / "assets"
REPO_URL = "https://github.com/sams222/Kalshi-Liquidity-Project"
DATA_URL = "https://github.com/sams222/kalshi-data/releases"

# Keep the same ink, rust and muted green across figures.
BLUE, ORANGE, AQUA = "#235b70", "#ae4c2c", "#71855b"
GREY, GREY_DARK = "#c6c9c8", "#656b6b"
GOOD, BAD = BLUE, ORANGE
INK, INK_2, GRID, AXIS = "#20201e", "#565956", "#e6e6e2", "#a4a6a2"
STRATEGY_COLOURS = {"Naive (join best)": BLUE, "Avellaneda-Stoikov": ORANGE, "Model-guided": AQUA}
HORIZONS = {"5 seconds": 5, "30 seconds": 30, "5 minutes": 300}
WINDOW_ORDER = ["train", "holdout", "fresh"]

st.set_page_config(page_title="Who keeps the spread on Kalshi? | CUNY Tech Prep", layout="wide")
st.html(ASSETS / "editorial.css")


# ---------------------------------------------------------------- data
@st.cache_data
def load():
    d = {name: pd.read_csv(DATA / f"{name}.csv") for name in
         ["periods", "markets", "daily", "model_curve", "model_rmse", "pin_tests", "pin_scatter",
          "backtest_scenarios", "backtest_per_market", "example_path", "example_trades"]}
    for name in ["meta", "model_summary", "pin_summary", "example_events"]:
        d[name] = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    return d


D = load()
META = D["meta"]


def cents(v: float, digits: int = 2, sign: bool = True) -> str:
    s = f"{v:+.{digits}f}" if sign else f"{v:.{digits}f}"
    return s.replace("-", "−") + "¢"


def dollars(v: float) -> str:
    return ("−$" if v < 0 else "+$") + f"{abs(v):,.0f}"


def style(fig: go.Figure, height: int = 380, title: str | None = None, xtitle: str | None = None,
          ytitle: str | None = None, legend: bool = False) -> go.Figure:
    # Let long titles wrap in the page flow, independently of Plotly's canvas.
    if title:
        st.html(f'<div class="figure-title">{escape(title)}</div>')
    fig.update_layout(
        template="none", height=height, margin=dict(l=8, r=12, t=24, b=8),
        paper_bgcolor="white", plot_bgcolor="white", font=dict(family="Arial, sans-serif", color=INK_2, size=12),
        showlegend=legend, legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0, title=None),
        hoverlabel=dict(bgcolor="white", font_color=INK, bordercolor=GREY),
    )
    fig.update_xaxes(title=xtitle, showgrid=False, zerolinecolor=AXIS, ticks="", ticklabelstandoff=6, automargin=True)
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zerolinecolor=AXIS, ticks="", ticklabelstandoff=5, automargin=True)
    return fig


def show(fig: go.Figure):
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def market_options():
    m = D["markets"]
    present = m[m.horizon_s == 30].drop_duplicates("code")[["code", "name", "group"]]
    order = ["Crypto, 15-minute", "Commodities and FX", "Weather", "Crypto, long-dated", "Politics and companies", "Other"]
    present["g"] = present.group.map(lambda g: order.index(g) if g in order else len(order))
    return present.sort_values(["g", "name"])


# ---------------------------------------------------------------- header
periods = D["periods"]
p30 = periods[periods.horizon_s == 30].set_index("window")
base = D["backtest_scenarios"]
main_case = base[base.scenario_order == 1].set_index("strategy_key")
ms = D["model_summary"]
real = ms["real_makers_net_cw_c"]
strategy_names = {"naive": "Match the best prices", "avellaneda_stoikov": "Adjust for inventory",
                  "model_guided": "Follow the model"}


def chapter(title):
    st.html(f'<h2 class="chapter">{escape(title)}</h2>')


def comparison(title, headings, rows):
    """Keep estimates, units and their context together, including on small screens."""
    columns = "".join(f'<th scope="col">{escape(label)}</th>' for label in headings)
    body = ""
    for name, *values in rows:
        cells = "".join(f"<td>{escape(value)}</td>" for value in values)
        body += f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>'
    st.html(f'<table class="comparison"><caption>{escape(title)}</caption>'
            f'<thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table>')


def interval(lo, hi):
    return f"{cents(lo)} to {cents(hi)}"


def period_estimates():
    rows = p30.loc[WINDOW_ORDER]
    labels = [row.window_dates.replace(" - ", "–") for row in rows.itertuples()]
    fig = go.Figure(go.Scatter(
        x=rows.net_edge, y=labels, mode="markers+text", marker=dict(color=BLUE, size=11),
        text=[cents(v) for v in rows.net_edge], textposition="top center", textfont=dict(color=INK, size=14),
        error_x=dict(type="data", symmetric=False, array=rows.net_hi - rows.net_edge,
                     arrayminus=rows.net_edge - rows.net_lo, color=BLUE, thickness=2, width=4),
        customdata=rows[["net_lo", "net_hi"]],
        hovertemplate="%{y}<br>Estimate %{x:.2f}¢<br>95% interval %{customdata[0]:.2f}¢ to %{customdata[1]:.2f}¢<extra></extra>"))
    fig.add_vline(x=0, line_color=AXIS, line_dash="dot", layer="below")
    style(fig, height=245, title="The estimated gain changed sign twice")
    fig.update_xaxes(ticksuffix="¢", zeroline=False, nticks=5)
    fig.update_yaxes(range=[2.45, -0.65], showgrid=False)
    show(fig)
    st.caption("Recorded trades · Estimated cents per contract after 30 seconds and fees. "
               "Each line shows a 95% confidence interval. All three cross zero, so each period is consistent with a gain or a loss.")


def show_test_results():
    rows = [("Observed · Existing makers", cents(real), "Unknown")]
    for key, name in strategy_names.items():
        row = main_case.loc[key]
        rows.append((f"Simulated · {name}", cents(row.net_edge_c), dollars(row.net_pnl_usd)))
    comparison("Recorded and simulated trades, Nov. 15–22",
               ["Trades", "Per contract after 30s", "Eight-day total"], rows)
    st.caption("Both measures include fees. The first compares each trade with the midpoint 30 seconds later, "
               "weighting larger trades more heavily. The dollar total values remaining contracts at settlement "
               "or at the last available midpoint. "
               "Public trades don’t reveal individual makers’ holdings or total profits.")



st.html(f"""
<header class="report">
  <div class="masthead">
    <span><strong>CUNY Tech Prep</strong> <span class="section-name">Research</span></span>
    <time datetime="2026-12">December 2026</time>
  </div>
  <h1>Who keeps the spread on Kalshi?</h1>
  <p class="standfirst">We replayed {META['trades'] / 1e6:.2f} million trades to see what market makers earn.
  All three strategies we tested lost money in our main simulation.</p>
  <div class="byline">
    By <strong>Team Bad Fills Only</strong>
    <div class="authors">Aly&nbsp;Hegazy, Arsh&nbsp;Anand, Sam&nbsp;Strugger, Selina&nbsp;Zhu and&nbsp;Sophia&nbsp;Scharf</div>
  </div>
</header>
""")


research, markets, prediction, simulation, methods = st.tabs(
    ["The research", "The markets", "Predicting losses", "The simulation", "Data & methodology"]
)


def trade_detail(events):
    st.markdown("The **order book** lists waiting offers to buy (bids) and sell (asks). "
                "Compare the trade price with the midpoint 30 seconds later to see what the maker kept before fees.")
    choice = st.segmented_control("Look inside the order book at", ["Calm trade, 11:33:39", "Picked-off trade, 11:43:01"],
                                  default="Calm trade, 11:33:39", key="moment")
    e = events["calm"] if (choice or "Calm").startswith("Calm") else events["picked"]
    left, right = st.columns([3, 2], gap="large")
    with left:
        bids = pd.DataFrame(e["depth"]["bids"], columns=["price", "size"]).head(5)
        asks = pd.DataFrame(e["depth"]["asks"], columns=["price", "size"]).head(5)
        book = go.Figure()
        book.add_trace(go.Bar(y=[f"{p * 100:.0f}¢" for p in asks.price], x=asks["size"], orientation="h", marker_color=ORANGE,
                              name="Asks: offers to sell YES", hovertemplate="ask %{y}: %{x:,.0f} contracts<extra></extra>"))
        book.add_trace(go.Bar(y=[f"{p * 100:.0f}¢" for p in bids.price], x=bids["size"], orientation="h", marker_color=BLUE,
                              name="Bids: offers to buy YES", hovertemplate="bid %{y}: %{x:,.0f} contracts<extra></extra>"))
        order = [f"{p * 100:.0f}¢" for p in sorted(list(bids.price) + list(asks.price))]
        style(book, height=340, title="The five best bids and asks before the trade", xtitle="Contracts at each price", legend=True)
        book.update_yaxes(categoryorder="array", categoryarray=order)
        show(book)
    with right:
        buys = e["taker_buys_yes"]
        st.html(f'<div class="figure-title">The trade at {e["time_et"]} ET</div>')
        sweep = " and ".join(f"{s['count']:,.0f} contracts at {s['price'] * 100:.0f}¢" for s in e["same_millisecond"])
        action = "A buyer took" if buys else "Traders sold"
        st.markdown(f"{action} **{sweep}**. The calculation follows the maker at **{e['price'] * 100:.0f}¢**.")
        st.html(f"""
        <table class="ledger">
          <tbody>
            <tr><th>Midpoint before the trade</th><td>{e['mid_before'] * 100:.2f}¢</td></tr>
            <tr><th>Midpoint 30 seconds later</th><td>{e['mid_30s'] * 100:.2f}¢</td></tr>
            <tr><th>Spread captured</th><td>{cents(e['spread_captured_c'])}</td></tr>
            <tr><th>Effect of the price move</th><td>{cents(-e['adverse_move_c']) if e['adverse_move_c'] else "0.00¢"}</td></tr>
          </tbody>
          <tfoot><tr><th>Maker’s return per contract, before fees</th><td>{cents(e['maker_kept_c'])}</td></tr></tfoot>
        </table>
        """)


with research:
    ex = D["example_events"]
    events = {e["slug"]: e for e in ex["events"]}
    with st.container(key="opening"):
        story, photo = st.columns([4, 6], gap="large")
        with story:
            st.html("""
            <article class="opening-copy">
              <h2>The two-cent spread</h2>
              <p>Will Bitcoin finish the next 15 minutes above a target price? On Kalshi, you can trade
              the answer. The winning contract pays $1. The other pays nothing.</p>
              <p>Imagine a market maker offers to buy a “yes” contract for <b>49¢</b> and sell it for
              <b>51¢</b>. If both orders trade, the maker earns the two-cent gap, or <em>spread</em>,
              before fees.</p>
              <p>But what if someone sells to the maker at 49¢ just as the price starts to fall?</p>
            </article>
            """)
        with photo:
            st.image(str(ASSETS / "kalshi-bitcoin.jpg"), width="stretch",
                     caption="A 15-minute Bitcoin market on Kalshi. With three minutes left, “Up” cost 98.4¢ and “Down” cost 1.7¢. "
                             "Screenshot from Kalshi, Dec. 11, 2026, at 11:27 a.m. ET.")

    chapter("A half-cent gain, then a 56-cent loss")
    st.markdown(
        "In a different Bitcoin market on November 3, a buyer paid 56¢ at 11:33 a.m. The midpoint between "
        "the best buy and sell prices was 55.5¢. Thirty seconds later it was back at 55.5¢. The maker kept half a cent. "
        "Less than ten minutes later, sellers filled every buy order at 64¢. Within 30 seconds, "
        "the midpoint had fallen to just over 8¢.")

    path = D["example_path"]
    fig = go.Figure()
    # Use elapsed seconds so missing quotes and subsecond trade times retain their place.
    for side in ("ask", "bid"):
        fig.add_trace(go.Scatter(x=path.second, y=path[side] * 100, mode="lines", line=dict(width=0),
                                 fill="tonexty" if side == "bid" else None, fillcolor="rgba(35,91,112,.19)",
                                 hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=path.second, y=path.mid * 100, customdata=path.time_et, mode="lines",
                             line=dict(color=BLUE, width=2), name="Midpoint",
                             hovertemplate="%{customdata} ET<br>Midpoint %{y:.1f}¢<extra></extra>"))
    for slug, colour, label in [("calm", INK, "Calm trade"), ("picked", ORANGE, "Sell-off")]:
        event = events[slug]
        x, y = event["second"], event["price"] * 100
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers",
                                 marker=dict(size=11, color=colour, line=dict(color="white", width=1.5)),
                                 hovertemplate=f"{label}, {event['time_et']} ET<br>Price {y:.0f}¢<extra></extra>"))
        fig.add_annotation(x=x, y=y, text=f"<b>{label}</b><br>{event['time_et']}", showarrow=True,
                           ax=0, ay=-72, arrowhead=0, arrowcolor=colour,
                           font=dict(color=colour, size=12), bgcolor="white", borderpad=3)
    after = events["picked"]
    fig.add_trace(go.Scatter(x=[after["second"], after["second"] + 30],
                             y=[after["price"] * 100, after["mid_30s"] * 100], mode="lines+markers",
                             line=dict(color=ORANGE, dash="dot", width=2), marker=dict(size=[0, 8], color=ORANGE),
                             hovertemplate=["Trade price: %{y:.0f}¢<extra></extra>",
                                            "Midpoint after 30 seconds: %{y:.2f}¢<extra></extra>"]))
    style(fig, height=350, title="The midpoint fell from 64.5¢ to 8.35¢ in 30 seconds")
    fig.update_layout(margin_r=26)
    fig.update_xaxes(range=[0, 900], tickvals=[0, 300, 600, 900],
                     ticktext=["11:30 a.m.", "11:35", "11:40", "11:45"])
    fig.update_yaxes(range=[0, 100], dtick=20, ticksuffix="¢")
    show(fig)
    st.caption(f"Nov. 3, 2026 · The line tracks the midpoint of the “yes” contract. The shaded band spans the best bid and ask. "
               f"We recorded {ex['trades']:,} trades in this market, {ex['ticker']}. All times Eastern.")

    trades = D["example_trades"]
    equivalent = abs(after["maker_kept_c"] / events["calm"]["maker_kept_c"])
    st.markdown(
        f"The maker who bought at 64¢ was down **{abs(after['maker_kept_c']):.2f}¢ per contract**. "
        f"One loss that size cancels out roughly **{round(equivalent, -1):.0f} half-cent gains**. "
        "That’s the risk of *adverse selection*. Someone eager to sell at your price may have spotted "
        "a change you haven’t seen yet.")
    with st.expander("How we calculated the gain and loss on each trade"):
        trade_detail(events)
        st.markdown(
            f"Of the {len(trades):,} trades we could follow for 30 seconds, "
            f"{(trades.maker_kept_c < 0).mean():.0%} went against the maker. Giving each trade equal weight, "
            f"the average result was {cents(trades.maker_kept_c.mean())} per contract before fees.")

    chapter("What did makers keep across all markets?")
    st.markdown(
        f"To see how often that happened, we recorded **{META['trades'] / 1e6:.2f} million trades over "
        f"{META['daily_files']} days**. We rebuilt the list of buy and sell orders one update at a time. "
        f"Our best prices matched Kalshi’s own quotes in {META['feed_matches'] / META['feed_checks']:.1%} of checks.")
    st.markdown(
        "We measured the change in the midpoint after each trade, called the *markout*. "
        "Subtracting the move against the maker and the estimated fee from the spread captured gives us "
        "the *net edge*. We averaged that amount across contracts, so a 100-contract trade counted "
        "ten times as much as a 10-contract trade.")
    period_estimates()

    chapter("Could we spot the costly trades in advance?")
    model = ms["rules"]["Markout model"]
    spread = ms["rules"]["Widest spread first"]
    st.markdown(
        "Markets that appeared to have more informed traders initially showed smaller losses to price moves. "
        "That pattern reversed on later data. We also tested a more direct approach. Could a model use the "
        "buy and sell orders visible at the time to pick trades more successfully than a simple rule?")
    st.markdown(
        f"Each approach picked **{ms['trades_kept']:,} trades** from November 15–22. "
        f"The model’s picks averaged **{cents(model['edge_c'])}** per trade before fees. Taking the widest spreads "
        f"averaged **{cents(spread['edge_c'])}**. The difference was too small to distinguish reliably "
        "with eight days of data.")

    chapter("A promising trade can go to someone else")
    st.markdown(
        "A list of past trades tells us what prices people accepted. It can’t tell us whether they would "
        "have traded with us. An order already waiting at the same price usually goes first. "
        "That place in line is called *queue position*.")
    st.markdown(
        "We replayed the same eight days with our own orders joining the line after a tenth of a second. "
        "We tried matching the best prices, adjusting them as our holdings changed, and letting the model "
        "decide when to quote. All three approaches lost money.")
    show_test_results()
    naive = base[base.strategy_key == "naive"].set_index("scenario_order")
    st.markdown(
        f"On recorded trades, makers kept an estimated **{cents(real)}** per contract after 30 seconds. "
        f"Matching the best prices in the simulation gave us **{cents(naive.loc[1, 'net_edge_c'])}**. "
        "Both estimates cover the same dates, but our simulated orders caught a different mix of trades.")
    st.markdown(
        f"Changing only our assumption about the queue moved that strategy’s eight-day result "
        f"from **{dollars(naive.loc[0, 'net_pnl_usd'])}** when we were last in line to "
        f"**{dollars(naive.loc[2, 'net_pnl_usd'])}** when every trade at our price reached us. "
        "The public data can’t tell us exactly where our orders would have stood.")
    chapter("What the spread leaves out")
    st.markdown(
        "A wide spread helped us find trades that looked profitable afterward. Earning it required getting "
        "those particular trades. A small order could be gone before it reached us, while a wave of selling "
        "could reach us just as the price fell. In this test, none of our strategies overcame that problem "
        "under our main assumptions. A longer test on new weeks would show how often the result holds.")


def market_overview():
    c1, c2, c3 = st.columns([2, 2, 3])
    window_names = {"train": "Training, Oct 13 – Nov 6", "holdout": "Validation + test, Nov 7–22", "fresh": "New data, Nov 23 – Dec 2", "full": "Oct 13 – Nov 22"}
    w = c1.selectbox("Period", list(window_names), format_func=window_names.get)
    hz_label = c2.segmented_control("Measured after", list(HORIZONS), default="30 seconds", key="hz_all") or "30 seconds"
    hz = HORIZONS[hz_label]
    groups = sorted(D["markets"].group.unique())
    chosen = c3.multiselect("Market types", groups, default=groups)
    df = D["markets"][(D["markets"].window == w) & (D["markets"].horizon_s == hz) & (D["markets"].group.isin(chosen))].sort_values("net_edge")
    allrow = periods[(periods.window == w) & (periods.horizon_s == hz)].iloc[0]
    if df.empty:
        st.caption("Choose a market type with qualifying trades to see the comparison.")
        return
    n_pos, n_clear_up, n_clear_down = (df.net_edge > 0).sum(), (df.net_lo > 0).sum(), (df.net_hi < 0).sum()
    st.markdown(
        f"**{n_pos} of {len(df)}** selected series had a positive estimate. The 95% interval fell entirely "
        f"below zero for **{n_clear_down}**. Across all market types, the estimated net edge was "
        f"**{cents(allrow.net_edge)}** per contract (95% interval {interval(allrow.net_lo, allrow.net_hi)}).")
    st.caption("Each line spans a 95% interval. Blue marks gains, rust marks losses and gray means the interval "
               "includes zero. The dashed line shows the overall estimate across all types, even when you filter the list.")
    colours = [BLUE if r.net_lo > 0 else BAD if r.net_hi < 0 else GREY_DARK for r in df.itertuples()]
    fig = go.Figure(go.Scatter(
        x=df.net_edge, y=df.name, mode="markers", marker=dict(size=10, color=colours),
        error_x=dict(type="data", symmetric=False, array=df.net_hi - df.net_edge, arrayminus=df.net_edge - df.net_lo, color=GREY, thickness=1.5, width=0),
        customdata=df[["code", "group", "n_trades", "net_lo", "net_hi"]],
        hovertemplate="<b>%{y}</b> (%{customdata[0]})<br>%{customdata[1]}<br>net edge %{x:.2f}¢, interval %{customdata[3]:.2f} to %{customdata[4]:.2f}<br>%{customdata[2]:,} trades<extra></extra>"))
    fig.add_vline(x=0, line_color=AXIS)
    fig.add_vline(x=allrow.net_edge, line_color=GREY_DARK, line_dash="dash", annotation_text=f"all markets {cents(allrow.net_edge)}",
                  annotation_font_color=INK_2, annotation_position="top")
    style(fig, height=max(360, 24 * len(df) + 120), title=f"{n_clear_up} of {len(df)} estimates have a 95% interval entirely above zero",
          xtitle="Cents per contract")
    show(fig)
    with st.expander("Compare trade counts, fees and price movements in the full table"):
        table = df.sort_values("net_edge", ascending=False)[["name", "code", "group", "n_trades", "n_days", "spread_captured", "adverse_move", "maker_fee", "net_edge", "net_lo", "net_hi"]]
        st.dataframe(table.rename(columns={"name": "Market", "code": "Kalshi code", "group": "Type", "n_trades": "Trades", "n_days": "Days",
                                           "spread_captured": "Spread captured (¢)", "adverse_move": "Lost to price moves (¢)",
                                           "maker_fee": "Fee (¢)", "net_edge": "Net edge (¢)", "net_lo": "Interval low", "net_hi": "Interval high"}),
                     hide_index=True, column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                                                     ["Spread captured (¢)", "Lost to price moves (¢)", "Fee (¢)", "Net edge (¢)", "Interval low", "Interval high"]})


with markets:
    st.subheader("Where did makers keep the spread?", anchor=False)
    st.markdown(
        "We grouped related markets into series. For example, each 15-minute Bitcoin question has its own "
        "deadline, but all belong to the same series. Each dot below estimates what makers kept per contract "
        "after price changes and fees. We include series with at least 500 usable trades over five or more days.")
    market_overview()

    chapter("How did one series change over time?")
    st.markdown(
        "Compare a single series with the market as a whole in three successive periods. "
        "The dots show the series and the vertical ticks show all markets. This comparison uses its own time setting.")
    opts = market_options()
    labels = [f"{r.name}  ·  {r.group}" for r in opts.itertuples()]
    default = int(opts.reset_index(drop=True).index[opts.reset_index(drop=True).code == "KXBTC15M"][0])
    c1, c2 = st.columns([3, 2])
    pick = c1.selectbox("Market", labels, index=default)
    code = opts.iloc[labels.index(pick)].code
    hz_label = c2.segmented_control("Measured after", list(HORIZONS), default="30 seconds", key="hz_explorer") or "30 seconds"
    hz = HORIZONS[hz_label]
    m = D["markets"]
    rows = m[(m.code == code) & (m.horizon_s == hz) & (m.window.isin(WINDOW_ORDER))].copy()
    pooled = periods[(periods.horizon_s == hz) & (periods.window.isin(WINDOW_ORDER))].copy()
    nm = opts.iloc[labels.index(pick)]["name"]
    st.caption(f"{nm} · Kalshi code {code}")
    if rows.empty:
        st.warning("Not enough clean trades in this market at this horizon (we require 500 trades over 5 or more days).")
    else:
        rows["order"] = rows.window.map(WINDOW_ORDER.index)
        rows = rows.sort_values("order")
        cols = st.columns(len(rows))
        for col, r in zip(cols, rows.itertuples()):
            col.metric(r.window_dates, cents(r.net_edge), help=f"{r.n_trades:,} trades over {r.n_days} days")
            col.caption(f"95% interval {interval(r.net_lo, r.net_hi)}")
        fig = go.Figure()
        ylab = [f"{r.window_label}<br>{r.window_dates}" for r in rows.itertuples()]
        pooled["order"] = pooled.window.map(WINDOW_ORDER.index)
        pooled = pooled.sort_values("order")
        pooled = pooled[pooled.window.isin(rows.window)]
        fig.add_trace(go.Scatter(x=pooled.net_edge, y=[f"{r.window_label}<br>{r.window_dates}" for r in pooled.itertuples()], mode="markers",
                                 marker=dict(symbol="line-ns", size=18, line=dict(color=GREY_DARK, width=3)), name="All markets",
                                 hovertemplate="All markets: %{x:.2f}¢<extra></extra>"))
        colours = [BLUE if r.net_lo > 0 else BAD if r.net_hi < 0 else GREY_DARK for r in rows.itertuples()]
        fig.add_trace(go.Scatter(x=rows.net_edge, y=ylab, mode="markers", name=nm,
                                 error_x=dict(type="data", symmetric=False, array=rows.net_hi - rows.net_edge, arrayminus=rows.net_edge - rows.net_lo, color=GREY_DARK, thickness=2, width=0),
                                 marker=dict(size=13, color=colours), customdata=rows[["net_lo", "net_hi", "n_trades"]],
                                 hovertemplate="%{x:.2f}¢ per contract<br>95% interval %{customdata[0]:.2f} to %{customdata[1]:.2f}¢<br>%{customdata[2]:,} trades<extra></extra>"))
        fig.add_vline(x=0, line_color=AXIS)
        style(fig, height=320, title=f"How this series compared with all markets after {hz_label}", xtitle="cents per contract", legend=True)
        fig.update_yaxes(autorange="reversed")
        show(fig)

        parts = go.Figure()
        for col_name, label, colour in [("spread_captured", "Spread captured", BLUE), ("adverse_move", "Lost to price moves", ORANGE), ("maker_fee", "Kalshi maker fee", GREY_DARK)]:
            parts.add_trace(go.Bar(x=ylab, y=rows[col_name], name=label, marker_color=colour,
                                   hovertemplate=f"{label}: %{{y:.2f}}¢<extra></extra>"))
        style(parts, height=320, title="How much of the spread survived price moves and fees?", ytitle="cents per contract", legend=True)
        parts.update_layout(barmode="group", bargap=0.35)
        show(parts)
        st.caption("Net edge = spread captured − lost to price moves − fee (+ incentives, counted as zero). Contract-weighted averages; "
                   "intervals resample whole day-and-market blocks.")
        per = D["backtest_per_market"]
        mine = per[per.code == code]
        if not mine.empty:
            st.markdown("**Simulated results for this series, November 15–22**")
            st.caption("Base case only. The net edge uses 30 seconds regardless of the time selected above.")
            mine = mine.assign(o=mine.strategy.map(list(STRATEGY_COLOURS).index)).sort_values("o")
            show_cols = mine[["strategy", "net_pnl_usd", "n_fills", "contracts", "net_edge_c"]].rename(columns={
                "strategy": "Strategy", "net_pnl_usd": "Net P&L ($)", "n_fills": "Fills", "contracts": "Contracts", "net_edge_c": "Net edge (¢ per contract)"})
            st.dataframe(show_cols, hide_index=True, column_config={
                "Net P&L ($)": st.column_config.NumberColumn(format="dollar"), "Fills": st.column_config.NumberColumn(format="%d"),
                "Contracts": st.column_config.NumberColumn(format="%.0f"), "Net edge (¢ per contract)": st.column_config.NumberColumn(format="%.2f")})


with prediction:
    ps = D["pin_summary"]
    st.subheader("Could trading patterns warn us of losses?", anchor=False)
    st.markdown(
        "If traders with better information act first, the price may move against a maker just after a trade. "
        "We tested whether the mix of buys and sells could flag markets where that risk was highest. "
        "The **probability of informed trading**, or PIN, estimates the share of trades made by people "
        "with an information advantage. A burst of activity can also push the estimate up.")
    sc = D["pin_scatter"]
    fig = go.Figure(go.Scatter(x=sc.pin, y=sc.adverse_move, mode="markers", marker=dict(size=11, color=GREY_DARK, line=dict(color="white", width=1)),
                               customdata=sc[["name", "code", "n_trades"]],
                               hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>PIN %{x:.2f}<br>lost to price moves %{y:.2f}¢<extra></extra>"))
    fig.add_hline(y=0, line_color=AXIS)
    style(fig, height=420, title="In the training period, higher PIN tended to coincide with smaller losses",
          xtitle="PIN (estimated share of informed order flow)", ytitle="price move against makers after 30 s (¢)")
    show(fig)
    tests = D["pin_tests"]
    key = tests.set_index("test").loc[["in-sample 30s, all series: Spearman", "in-sample 30s, excluding weather: Spearman",
                                 "PRIMARY fresh holdout Nov 23-Dec 2, 30s: Spearman (one-sided, negative)"]].copy()
    st.caption(f"The chart shows {len(sc)} series with a PIN estimate and enough trades for the market explorer. "
               f"The full training test below included {int(key.iloc[0].n_series)} series.")
    st.markdown(
        "The relationship weakened when we removed weather markets. On November 23–December 2, "
        "it reversed. We left PIN out of our quoting decisions.")
    key["Test"] = ["Training, all series", "Training, excluding weather", "New data, Nov. 23–Dec. 2"]
    st.dataframe(key[["Test", "n_series", "estimate", "p", "p_holm"]].rename(columns={
        "n_series": "Series", "estimate": "Correlation (Spearman)", "p": "p-value", "p_holm": "p-value after correcting for all tests"}), hide_index=True,
        column_config={"Correlation (Spearman)": st.column_config.NumberColumn(format="%.2f"), "p-value": st.column_config.NumberColumn(format="%.3f"),
                       "p-value after correcting for all tests": st.column_config.NumberColumn(format="%.2f")})
    st.caption("A negative correlation means higher PIN went with smaller losses to price moves. "
               "The later test checked the negative relationship we had specified in advance.")
    o = ps["outcome"]
    with st.expander(f"All {ps['n_tests']} tests and the settlement check"):
        st.markdown(f"We also checked whether the signal helped predict how {o['markets']} markets settled. "
                    f"Adding it to the opening price changed the Brier score from {o['brier_open_price']:.4f} "
                    f"to {o['brier_open_price_plus_news']:.4f}. A lower score means a more accurate forecast.")
        st.dataframe(tests.rename(columns={"test": "Test", "n_series": "Series", "estimate": "Estimate", "p": "p-value", "p_holm": "Holm-adjusted p"}), hide_index=True)

    chapter("A simple spread rule kept pace with the model")
    st.markdown(
        "We next looked at individual trades. We trained a gradient-boosting model to predict the *markout*, "
        "the price move after a trade. It used only information available then, including the spread, "
        "orders waiting on each side, recent trades and price swings.")
    st.markdown(
        f"We set the cutoff before testing. The model kept trades with a predicted gain above "
        f"{ms['threshold_c']:.1f}¢, or **{ms['trades_kept']:,} of {ms['test_trades']:,}** trades on November 15–22. "
        "We let each competing rule pick the same number of trades. These are historical trades, "
        "and each counts equally, regardless of size.")
    comparison("Estimated gain before fees at 30 seconds",
               ["Selection rule", "Per trade", "95% interval"],
               [(rule, cents(v["edge_c"]), interval(v["ci_low"], v["ci_high"])) for rule, v in ms["rules"].items()])
    diff = ms["model_minus"]["Widest spread first"]
    st.markdown(
        f"Keeping every trade would have averaged **{cents(ms['keep_all_edge_c'])}**. The difference "
        f"between the model and the widest-spread rule was **{cents(diff['diff_c'])}**. Its 95% interval ran from "
        f"{interval(diff['ci_low'], diff['ci_high'])}, so either rule could have come out ahead.")
    curve = D["model_curve"]
    fig = go.Figure()
    styles = {"Markout model": (BLUE, "solid"), "Widest spread first": (ORANGE, "solid"), "Most lopsided book first": (AQUA, "solid"), "Random": (GREY_DARK, "dash")}
    for rule, (colour, dash) in styles.items():
        c = curve[curve.rule == rule].sort_values("share_kept")
        fig.add_trace(go.Scatter(x=c.share_kept * 100, y=c.edge_c, mode="lines+markers", name=rule, line=dict(color=colour, dash=dash, width=2),
                                 marker=dict(size=7), hovertemplate=f"{rule}<br>keep %{{x:.0f}}% of trades: %{{y:.2f}}¢ per trade<extra></extra>"))
    fig.add_vline(x=ms["share_kept"] * 100, line_color=AXIS, line_dash="dot", annotation_text=f"Selected share {ms['share_kept']:.1%}",
                  annotation_font_color=INK_2, annotation_position="top right")
    style(fig, height=420, title="The model and the widest spreads both beat random selection at the chosen cutoff",
          xtitle="share of trades kept (%)", ytitle="cents per trade", legend=True)
    fig.update_yaxes(rangemode="tozero")
    show(fig)
    with st.expander("How accurately did the model predict individual price moves?"):
        st.markdown("The model’s typical error was close to that of predicting each series’ average. "
                    "Root mean squared error (RMSE) gives extra weight to large misses. Lower is better for both measures.")
        st.dataframe(D["model_rmse"].rename(columns={"model": "Model", "rmse_c": "RMSE (¢)", "mae_c": "Mean absolute error (¢)"}), hide_index=True,
                     column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ["RMSE (¢)", "Mean absolute error (¢)"]})

    st.markdown("Selecting trades from a recording leaves one question open. If we had placed orders at those "
                "prices, which trades would actually have reached us?")


with simulation:
    st.subheader("Would our orders have earned the spread?", anchor=False)
    st.markdown(
        "We replayed November 15–22 with orders for ten contracts at a time. Our orders took 100 milliseconds "
        "to reach the market and joined the queue behind earlier orders at the same price. "
        "When orders disappeared, we assumed cancellations were spread proportionally through the line.")
    st.markdown(
        "**Naive** matched the best bid and ask. **Avellaneda–Stoikov** adjusted prices for the contracts "
        "we held and for volatility. **Model-guided** used our forecasts of price moves to choose when to quote.")
    show_test_results()
    nb = main_case.loc["naive"]
    st.markdown(
        f"Existing makers’ estimated edge was **{cents(real)}** per contract. Our simulated orders matching "
        f"the best prices averaged **{cents(nb.net_edge_c)}**. In **{nb.sweep_fill_share:.0%}** of those fills, "
        "traders went straight through our price, taking orders at worse prices too. "
        "That can happen when the market is already moving against the maker.")
    st.caption("The recorded and simulated trades cover the same dates, but the orders that filled differ. "
               "This comparison cannot isolate the effect of queue position.")

    chapter("What if we were closer to the front?")
    st.markdown(
        "We can see how much was waiting at a price, but we can’t reconstruct every order’s place in line. "
        "We varied that assumption and the delay separately. The outlined bars show the selected scenario.")
    scen_names = base.sort_values("scenario_order").scenario.unique().tolist()
    scen = st.segmented_control("Queue and delay assumption", scen_names, default=scen_names[1], key="scenario") or scen_names[1]
    sel = base[base.scenario == scen]
    comparison("Simulated profit or loss under the selected assumption",
               ["Strategy", "Eight days", "Daily mean", "95% interval for daily mean"],
               [(r.strategy, dollars(r.net_pnl_usd), dollars(r.daily_mean_usd),
                 f"{dollars(r.daily_ci_low)} to {dollars(r.daily_ci_high)}") for r in sel.itertuples()])
    st.caption(" · ".join(f"{r.strategy} took {r.fills:,} fills covering {r.contracts:,.0f} contracts "
                          f"in {r.markets} markets" for r in sel.itertuples()))
    fig = go.Figure()
    for strat, colour in STRATEGY_COLOURS.items():
        s = base[base.strategy == strat].sort_values("scenario_order")
        fig.add_trace(go.Bar(x=s.scenario, y=s.net_pnl_usd, name=strat, marker_color=colour,
                             marker_line=dict(color=[INK if sc == scen else colour for sc in s.scenario], width=[2 if sc == scen else 0 for sc in s.scenario]),
                             hovertemplate=f"{strat}<br>%{{x}}: %{{y:$,.0f}}<extra></extra>"))
    fig.add_hline(y=0, line_color=AXIS)
    style(fig, height=420, title="The queue assumption changed the outcome for matching the best prices", ytitle="dollars", legend=True)
    fig.update_layout(barmode="group", bargap=0.25)
    show(fig)
    selected = sel[sel.strategy_key == "naive"].iloc[0]
    st.markdown(
        f"Under this assumption, matching the best prices produced a 30-second edge of "
        f"**{cents(selected.net_edge_c)}** per contract. Trades went through our price on "
        f"**{selected.sweep_fill_share:.0%}** of fills.")
    chapter("Which markets contributed to the result?")
    st.caption("This breakdown uses the base case regardless of the scenario selected above.")
    strat = st.selectbox("Strategy", list(STRATEGY_COLOURS), index=0)
    per = D["backtest_per_market"]
    ps_ = per[per.strategy == strat].sort_values("net_pnl_usd")
    fig = go.Figure(go.Bar(x=ps_.net_pnl_usd, y=ps_.name, orientation="h", marker_color=[GOOD if v > 0 else BAD for v in ps_.net_pnl_usd],
                           marker_opacity=0.6, customdata=ps_[["code", "n_fills", "net_edge_c"]],
                           hovertemplate="<b>%{y}</b> (%{customdata[0]})<br>%{x:$,.2f}, %{customdata[1]:,} fills, %{customdata[2]:.2f}¢ per contract<extra></extra>"))
    style(fig, height=max(360, 22 * len(ps_) + 100), title=f"{strat}, base case, test week Nov 15–22", xtitle="net P&L ($)")
    show(fig)


with methods:
    st.subheader("How we rebuilt the order book", anchor=False)
    st.markdown(
        "We recorded a pilot on October 3 and followed the study markets from October 13 through December 2. "
        "The totals include the pilot. The charts below cover the 51 study days.")
    c = st.columns(4)
    c[0].metric("Daily recordings", f"{META['daily_files']}", help="One pilot day (Oct 3) and 51 study days (Oct 13 – Dec 2); every SHA-256 checksum verified")
    c[1].metric("Raw messages replayed", f"{META['raw_messages'] / 1e6:.0f} million", help=f"including {META['book_updates'] / 1e6:.1f} million book updates; {META['raw_bytes'] / 1e9:.2f} GB compressed")
    c[2].metric("Public trades", f"{META['trades'] / 1e6:.2f} million", help=f"{META['trades_valid_30s']:,} with a valid 30-second label")
    c[3].metric("Match with Kalshi's quote feed", f"{META['feed_matches'] / META['feed_checks']:.1%}", help=f"{META['feed_checks']:,} checks; {META['sequence_gaps']} sequence gaps")
    st.markdown(
        "We saved each market’s starting order book, every update, the trades and Kalshi’s own quotes. "
        "We published the recordings in daily files with checksums so others could verify their copies.")
    st.markdown(
        "We replayed the updates and compared our best prices with Kalshi’s quotes. For each trade, "
        "we checked the midpoint again after 5 seconds, 30 seconds and 5 minutes. The daily tables "
        "pair those price changes, called *markouts*, with the trades and quotes behind them.")
    days = D["daily"]
    study = days[~days.pilot]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=study.date, y=study.trades_valid_30s, name="with a valid 30-s label", marker_color=GREY_DARK,
                         hovertemplate="%{x}: %{y:,} labelled<extra></extra>"))
    fig.add_trace(go.Bar(x=study.date, y=study.trades - study.trades_valid_30s, name="no valid label (book broke or market closed)", marker_color=GREY,
                         hovertemplate="%{x}: %{y:,} without a label<extra></extra>"))
    style(fig, height=340, title="How many trades could we follow for 30 seconds?", ytitle="trades", legend=True)
    fig.update_layout(barmode="stack", bargap=0.15)
    show(fig)
    rate = META["feed_matches"] / META["feed_checks"]
    fig = go.Figure(go.Scatter(x=study.date, y=study.match_rate * 100, mode="lines+markers", line=dict(color=BLUE, width=2), marker=dict(size=6),
                               customdata=study[["feed_checks"]], hovertemplate="%{x}: %{y:.1f}% of %{customdata[0]:,} checks<extra></extra>"))
    fig.add_hline(y=rate * 100, line_color=GREY_DARK, line_dash="dash", annotation_text=f"all days {rate:.1%}", annotation_font_color=INK_2)
    style(fig, height=320, title="How closely did the reconstructed prices match Kalshi’s feed?", ytitle="% matched")
    fig.update_yaxes(range=[95, 100])
    show(fig)
    st.markdown(
        "**Which trades qualified?**\n"
        "1. Replay messages in the order our server received them, never by Kalshi's timestamps, so no feature can see the future.\n"
        "2. Treat a book as unknown after any reconnect or refresh until a fresh snapshot arrives.\n"
        "3. Count a trade's markout only if the book stayed valid from the trade to the horizon.")
    with st.expander("Daily table"):
        st.dataframe(days, hide_index=True)

    chapter("What eight days of testing can tell us")
    st.markdown(
        "We used the first 25 study days to fit the model, eight to choose settings and eight to test them. "
        "The final ten days supplied a separate check on the market averages and informed trading. "
        "For the market estimates, we resampled whole blocks of trades by day and market. "
        "For the model comparison we resampled days, keeping the rules paired on each day.")
    split = pd.DataFrame([
        ("Training: fit models", "2026-10-13", "2026-11-07", "Oct 13 to Nov 6: fit models, build cost tables", GREY_DARK),
        ("Validation: choose, then freeze", "2026-11-07", "2026-11-15", "Nov 7 to 14: choose the model and its cutoff, then freeze them", GREY),
        ("Test: score once frozen", "2026-11-15", "2026-11-23", "Nov 15 to 22: score the frozen model and the strategies", BLUE),
        ("New data: pre-registered checks", "2026-11-23", "2026-12-03", "Nov 23 to Dec 2: checks written down in advance (PIN, pooled edge)", AQUA),
    ], columns=["part", "start", "end", "use", "colour"])
    fig = go.Figure()
    for r in split.itertuples():
        fig.add_trace(go.Bar(y=[r.part], x=[(pd.Timestamp(r.end) - pd.Timestamp(r.start)).days * 86400000], base=[r.start], orientation="h",
                             marker_color=r.colour, hovertemplate=f"{r.use}<extra></extra>", showlegend=False))
    style(fig, height=260, title="How we divided the study period")
    fig.update_xaxes(type="date")
    fig.update_yaxes(autorange="reversed")
    show(fig)
    st.markdown(
        "**We tested the strategies on one stretch of eight days.** We looked at the validation and test weeks more than once while "
        "fixing the pipeline, and the pooled edge changed sign between periods. The next step is **walk-forward evaluation**: "
        "refit each week on all earlier weeks, test on the week that follows, and report the average and spread across weeks.")
    folds = []
    weeks = pd.date_range("2026-10-13", periods=7, freq="7D")
    for i in range(3, 7):
        folds.append((f"Step {i - 2}", weeks[0], weeks[i - 1] + pd.Timedelta(days=7), "train"))
        folds.append((f"Step {i - 2}", weeks[i - 1] + pd.Timedelta(days=7), weeks[i - 1] + pd.Timedelta(days=14), "test"))
    fig = go.Figure()
    for name_, start, end, kind in folds:
        fig.add_trace(go.Bar(y=[name_], x=[(end - start).days * 86400000], base=[start], orientation="h",
                             marker_color=GREY if kind == "train" else BLUE, hovertemplate=f"{kind}: {start:%b %d} to {end:%b %d}<extra></extra>", showlegend=False))
    style(fig, height=240, title="Proposed weekly tests with training in gray and testing in blue")
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(type="date")
    fig.update_yaxes(autorange="reversed")
    show(fig)
    st.markdown(
        "**Other limits**\n"
        "- Payments from Kalshi's Liquidity Incentive Program count as zero, and public prints do not show each order's exact fee rounding.\n"
        "- The simulator cannot see real queue position, so we bound it with optimistic and pessimistic cases; it also ignores how our own orders would move prices.\n"
        "- Our collector follows about 150 markets and refreshes its list hourly, so short-lived markets like 15-minute Bitcoin are only partly covered.\n"
        "- Event timing (data releases, weather reports, game ends) is not joined yet, so we cannot say whether makers lose most right after news.")
    st.markdown("The evidence supports a narrow conclusion. In this eight-day replay, identifying attractive "
                "trades was easier than earning the spread on orders that reached us.")
    st.markdown(f"Code and results: [{REPO_URL.split('github.com/')[1]}]({REPO_URL}) · raw daily recordings: [kalshi-data releases]({DATA_URL})")

st.divider()
st.caption(f"Results regenerated {META['results_regenerated_utc'][:10]} (commit {META['commit']}) "
           "· historical research, not trading advice.")
