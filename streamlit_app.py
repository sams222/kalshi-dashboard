"""Who keeps the spread? An interactive tour of our Kalshi market-making research.

Team Bad Fills Only, CUNY Tech Prep. Every number on this page is read from the
small files in dashboard/data/, which prepare_data.py builds from results/.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
ASSETS = HERE / "assets"
REPO_URL = "https://github.com/sams222/Kalshi-Liquidity-Project"
DATA_URL = "https://github.com/sams222/kalshi-data/releases"

# Chart colours: grey for context, one blue accent, fixed slots for categories.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GREY, GREY_DARK = "#b4b4b4", "#8a8a8a"
GOOD, BAD = "#0aac23", "#dc3c3d"
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
STRATEGY_COLOURS = {"Naive (join best)": BLUE, "Avellaneda-Stoikov": ORANGE, "Model-guided": AQUA}
HORIZONS = {"5 seconds": 5, "30 seconds": 30, "5 minutes": 300}
WINDOW_ORDER = ["train", "holdout", "fresh"]

st.set_page_config(page_title="Who keeps the spread? Kalshi market making", page_icon="📈", layout="wide")


# ---------------------------------------------------------------- data
@st.cache_data
def load():
    d = {name: pd.read_csv(DATA / f"{name}.csv") for name in
         ["periods", "markets", "daily", "model_curve", "model_rmse", "pin_tests", "pin_scatter",
          "backtest_scenarios", "backtest_per_market", "example_path", "example_trades"]}
    for name in ["meta", "model_summary", "pin_summary", "example_events"]:
        d[name] = json.loads((DATA / f"{name}.json").read_text())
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
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=60 if title else 20, b=10),
        title=dict(text=title, x=0, xanchor="left", font=dict(size=16, color=INK)) if title else None,
        paper_bgcolor="white", plot_bgcolor="white", font=dict(color=INK_2, size=13),
        showlegend=legend, legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None),
        hoverlabel=dict(bgcolor="white", font_color=INK),
    )
    fig.update_xaxes(title=xtitle, gridcolor=GRID, linecolor=AXIS, zerolinecolor=AXIS, ticks="")
    fig.update_yaxes(title=ytitle, gridcolor=GRID, linecolor=AXIS, zerolinecolor=AXIS, ticks="")
    return fig


def show(fig: go.Figure):
    st.plotly_chart(fig, config={"displayModeBar": False})


def market_options():
    m = D["markets"]
    present = m[m.horizon_s == 30].drop_duplicates("code")[["code", "name", "group"]]
    order = ["Crypto, 15-minute", "Commodities and FX", "Weather", "Crypto, long-dated", "Politics and companies", "Other"]
    present["g"] = present.group.map(lambda g: order.index(g) if g in order else len(order))
    return present.sort_values(["g", "name"])


# ---------------------------------------------------------------- header
st.title("Who keeps the spread on Kalshi?")
st.caption(f"Team Bad Fills Only · CUNY Tech Prep · {META['trades'] / 1e6:.2f} million Kalshi trades we recorded "
           f"ourselves over {META['daily_files']} days in Oct–Dec 2026 · results as of commit {META['commit']}")

periods = D["periods"]
p30 = periods[periods.horizon_s == 30].set_index("window")
base = D["backtest_scenarios"]
naive_base = base[(base.scenario_order == 1) & (base.strategy_key == "naive")].iloc[0]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Real makers kept, training", cents(p30.loc["train", "net_edge"]), help="Net edge per contract 30 s after each trade, after fees, Oct 13 – Nov 6. 95% interval "
          f"{cents(p30.loc['train', 'net_lo'])} to {cents(p30.loc['train', 'net_hi'])}.", border=True)
k2.metric("Real makers kept, new data", cents(p30.loc["fresh", "net_edge"]), help="Same measure on Nov 23 – Dec 2, data processed after the main analysis. 95% interval "
          f"{cents(p30.loc['fresh', 'net_lo'])} to {cents(p30.loc['fresh', 'net_hi'])}.", border=True)
k3.metric("A newcomer quoting naively", dollars(naive_base.net_pnl_usd), help="Simulated net P&L in the Nov 15–22 test week, joining the best bid and ask in 36 markets.", border=True)
k4.metric("Our books vs Kalshi's feed", f"{META['feed_matches'] / META['feed_checks']:.1%}", help=f"{META['feed_matches']:,} of {META['feed_checks']:,} checks matched.", border=True)

tabs = st.tabs(["How Kalshi works", "Market explorer", "All markets", "Spotting toxic trades",
                "Informed-trading test", "Could a newcomer profit?", "Our data", "Method and limits"])

# ---------------------------------------------------------------- 1. how Kalshi works
with tabs[0]:
    ex = D["example_events"]
    events = {e["slug"]: e for e in ex["events"]}
    st.subheader("One real market, second by second")
    st.markdown(
        "Every Kalshi contract pays **$1** if its event happens and **$0** if not, so a price in cents reads as a "
        "probability. Traders who want to buy post **bids**, traders who want to sell post **asks**, and the gap "
        "between the best of each is the **spread**. The people whose orders rest in the book are the **market makers**.")
    shot = ASSETS / "kalshi_screenshot.png"
    if shot.exists():
        st.image(str(shot), caption="The same kind of market in Kalshi's app", width=520)

    path = D["example_path"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=path.time_et, y=path.ask * 100, mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=path.time_et, y=path.bid * 100, mode="lines", line=dict(width=0), fill="tonexty",
                             fillcolor="rgba(180,180,180,0.35)", hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=path.time_et, y=path.mid * 100, mode="lines", line=dict(color=GREY_DARK, width=2), name="Midpoint",
                             hovertemplate="%{x} ET<br>midpoint %{y:.1f}¢<extra></extra>"))
    for slug, colour, label in [("calm", INK, "Calm trade"), ("picked", BLUE, "Picked-off trade")]:
        e = events[slug]
        fig.add_trace(go.Scatter(x=[e["time_et"]], y=[e["price"] * 100], mode="markers", marker=dict(size=13, color=colour, line=dict(color="white", width=2)),
                                 name=label, hovertemplate=f"{label}, {e['time_et']} ET<br>price {e['price'] * 100:.0f}¢<extra></extra>"))
    after = events["picked"]
    t30 = path.loc[(path.second - after["second"] - 30).abs().idxmin(), "time_et"]
    fig.add_trace(go.Scatter(x=[after["time_et"], t30], y=[after["price"] * 100, after["mid_30s"] * 100], mode="lines+markers",
                             line=dict(color=BLUE, dash="dot", width=2), marker=dict(size=[0, 9], color=BLUE), showlegend=False,
                             hovertemplate="30 s later: midpoint %{y:.1f}¢<extra></extra>"))
    style(fig, height=400, title="YES price of “Bitcoin up or down, 11:30–11:45 a.m. ET, Nov 3, 2026” (grey band = bid to ask)",
          ytitle="cents", legend=True)
    fig.update_xaxes(nticks=8)
    fig.update_yaxes(range=[0, 100])
    show(fig)
    st.caption(f"Rebuilt from our recording of {ex['ticker']}: {ex['trades']:,} public trades in 15 minutes. "
               "YES pays $1 if Bitcoin finishes the window above the target price set when it opened.")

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
        style(book, height=360, title=f"Order book just before {e['time_et']} ET, five best prices each side", xtitle="contracts resting at that price", legend=True)
        book.update_yaxes(categoryorder="array", categoryarray=order)
        show(book)
    with right:
        buys = e["taker_buys_yes"]
        st.markdown(f"#### What happened at {e['time_et']}")
        sweep = ", ".join(f"{s['count']:,.0f} at {s['price'] * 100:.0f}¢" for s in e["same_millisecond"])
        who = "A buyer took" if buys else "Sellers took"
        st.markdown(f"{who} **{sweep}** {'from the resting sellers' if buys else 'from the resting buyers'} in the same millisecond.")
        c1, c2 = st.columns(2)
        c1.metric("Midpoint just before", f"{round(e['mid_before'] * 100 + 1e-9, 1):.1f}¢", border=True)
        c2.metric("Midpoint 30 s later", f"{round(e['mid_30s'] * 100 + 1e-9, 1):.1f}¢", border=True)
        c3, c4 = st.columns(2)
        c3.metric("Spread the maker captured", cents(e["spread_captured_c"]), border=True)
        c4.metric("Price move against the maker", cents(e["adverse_move_c"]), border=True)
        kept = e["maker_kept_c"]
        st.metric("Maker kept per contract after 30 s", cents(kept), delta="kept the spread" if kept > 0 else "picked off",
                  delta_color="normal" if kept > 0 else "inverse", border=True)
    trades = D["example_trades"]
    lost = (trades.maker_kept_c < 0).mean()
    st.info(f"Across the {len(trades):,} trades in this market with a clean 30-second window, makers kept "
            f"{cents(trades.maker_kept_c.mean())} per trade on average and lost money on {lost:.0%} of trades. "
            f"One fill like the 11:43 sale ({cents(events['picked']['maker_kept_c'])}) erases the half cent earned on about "
            f"{abs(events['picked']['maker_kept_c']) / 0.5:.0f} calm trades. That is **adverse selection**: the traders most eager "
            "to take your quote often know something you don't.")

# ---------------------------------------------------------------- 2. market explorer
with tabs[1]:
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
    st.markdown(f"### {nm}  \n<span style='color:{INK_2}'>Kalshi code {code}</span>", unsafe_allow_html=True)
    if rows.empty:
        st.warning("Not enough clean trades in this market at this horizon (we require 500 trades over 5 or more days).")
    else:
        rows["order"] = rows.window.map(WINDOW_ORDER.index)
        rows = rows.sort_values("order")
        cols = st.columns(len(rows))
        for col, r in zip(cols, rows.itertuples()):
            col.metric(f"{r.window_label}, {r.window_dates}", cents(r.net_edge),
                       help=f"95% interval {cents(r.net_lo)} to {cents(r.net_hi)}; {r.n_trades:,} trades over {r.n_days} days", border=True)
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
        style(fig, height=320, title=f"Net edge per contract after {hz_label} and fees: dot = this market, bar = all markets", xtitle="cents per contract", legend=True)
        fig.update_yaxes(autorange="reversed")
        show(fig)

        parts = go.Figure()
        for col_name, label, colour in [("spread_captured", "Spread captured", BLUE), ("adverse_move", "Lost to price moves", ORANGE), ("maker_fee", "Kalshi maker fee", GREY_DARK)]:
            parts.add_trace(go.Bar(x=ylab, y=rows[col_name], name=label, marker_color=colour,
                                   hovertemplate=f"{label}: %{{y:.2f}}¢<extra></extra>"))
        style(parts, height=320, title="Where the edge goes: what makers captured and what they lost", ytitle="cents per contract", legend=True)
        parts.update_layout(barmode="group", bargap=0.35)
        show(parts)
        st.caption("Net edge = spread captured − lost to price moves − fee (+ incentives, counted as zero). Contract-weighted averages; "
                   "intervals resample whole day-and-market blocks.")
        per = D["backtest_per_market"]
        mine = per[per.code == code]
        if not mine.empty:
            st.markdown("**If a newcomer had quoted this market in the test week (Nov 15–22)**")
            mine = mine.assign(o=mine.strategy.map(list(STRATEGY_COLOURS).index)).sort_values("o")
            show_cols = mine[["strategy", "net_pnl_usd", "n_fills", "contracts", "net_edge_c"]].rename(columns={
                "strategy": "Strategy", "net_pnl_usd": "Net P&L ($)", "n_fills": "Fills", "contracts": "Contracts", "net_edge_c": "Net edge (¢ per contract)"})
            st.dataframe(show_cols, hide_index=True, column_config={
                "Net P&L ($)": st.column_config.NumberColumn(format="dollar"), "Fills": st.column_config.NumberColumn(format="%d"),
                "Contracts": st.column_config.NumberColumn(format="%.0f"), "Net edge (¢ per contract)": st.column_config.NumberColumn(format="%.2f")})

# ---------------------------------------------------------------- 3. all markets
with tabs[2]:
    c1, c2, c3 = st.columns([2, 2, 3])
    window_names = {"train": "Training, Oct 13 – Nov 6", "holdout": "Validation + test, Nov 7–22", "fresh": "New data, Nov 23 – Dec 2", "full": "Oct 13 – Nov 22"}
    w = c1.selectbox("Period", list(window_names), format_func=window_names.get)
    hz_label = c2.segmented_control("Measured after", list(HORIZONS), default="30 seconds", key="hz_all") or "30 seconds"
    hz = HORIZONS[hz_label]
    groups = sorted(D["markets"].group.unique())
    chosen = c3.multiselect("Market types", groups, default=groups)
    df = D["markets"][(D["markets"].window == w) & (D["markets"].horizon_s == hz) & (D["markets"].group.isin(chosen))].sort_values("net_edge")
    allrow = periods[(periods.window == w) & (periods.horizon_s == hz)].iloc[0]
    n_pos, n_clear_up, n_clear_down = (df.net_edge > 0).sum(), (df.net_lo > 0).sum(), (df.net_hi < 0).sum()
    st.markdown(f"**{n_pos} of {len(df)} markets** have a positive estimate; **{n_clear_up}** have their whole 95% interval above zero "
                f"and **{n_clear_down}** below. All markets together: **{cents(allrow.net_edge)}** "
                f"({cents(allrow.net_lo)} to {cents(allrow.net_hi)}).")
    colours = [BLUE if r.net_lo > 0 else BAD if r.net_hi < 0 else GREY_DARK for r in df.itertuples()]
    fig = go.Figure(go.Scatter(
        x=df.net_edge, y=df.name, mode="markers", marker=dict(size=10, color=colours),
        error_x=dict(type="data", symmetric=False, array=df.net_hi - df.net_edge, arrayminus=df.net_edge - df.net_lo, color=GREY, thickness=1.5, width=0),
        customdata=df[["code", "group", "n_trades", "net_lo", "net_hi"]],
        hovertemplate="<b>%{y}</b> (%{customdata[0]})<br>%{customdata[1]}<br>net edge %{x:.2f}¢, interval %{customdata[3]:.2f} to %{customdata[4]:.2f}<br>%{customdata[2]:,} trades<extra></extra>"))
    fig.add_vline(x=0, line_color=AXIS)
    fig.add_vline(x=allrow.net_edge, line_color=GREY_DARK, line_dash="dash", annotation_text=f"all markets {cents(allrow.net_edge)}",
                  annotation_font_color=INK_2, annotation_position="top")
    style(fig, height=max(360, 24 * len(df) + 120), title=f"Net edge per contract after {hz_label} and fees, with 95% intervals",
          xtitle="cents per contract (blue: interval above zero, red: below, grey: includes zero)")
    show(fig)
    table = df.sort_values("net_edge", ascending=False)[["name", "code", "group", "n_trades", "n_days", "spread_captured", "adverse_move", "maker_fee", "net_edge", "net_lo", "net_hi"]]
    st.dataframe(table.rename(columns={"name": "Market", "code": "Kalshi code", "group": "Type", "n_trades": "Trades", "n_days": "Days",
                                       "spread_captured": "Spread captured (¢)", "adverse_move": "Lost to price moves (¢)",
                                       "maker_fee": "Fee (¢)", "net_edge": "Net edge (¢)", "net_lo": "Interval low", "net_hi": "Interval high"}),
                 hide_index=True, column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                                                 ["Spread captured (¢)", "Lost to price moves (¢)", "Fee (¢)", "Net edge (¢)", "Interval low", "Interval high"]})
    st.caption("Markets need at least 500 clean trades over 5 or more days to appear. Values are contract-weighted cents per contract.")

# ---------------------------------------------------------------- 4. model
with tabs[3]:
    ms = D["model_summary"]
    st.subheader("A model helps, but ranking trades by their spread helps just as much")
    st.markdown(
        f"We trained a {ms['model'].replace('hist_gbdt', 'gradient-boosting')} model to predict each trade's 30-second price move against "
        "the maker from what the book showed at that moment: spread, depth, imbalance, recent price moves, volatility and recent "
        f"trading. It was frozen on the validation week and scored on the test week, {pd.Timestamp(ms['test_window'][0]):%b %-d} to {pd.Timestamp(ms['test_window'][1]):%b %-d} "
        f"({ms['test_trades']:,} trades). Each rule below keeps the same share of trades, so the comparison is fair.")
    curve = D["model_curve"]
    fig = go.Figure()
    styles = {"Markout model": (BLUE, "solid"), "Widest spread first": (ORANGE, "solid"), "Most lopsided book first": (AQUA, "solid"), "Random": (GREY_DARK, "dash")}
    for rule, (colour, dash) in styles.items():
        c = curve[curve.rule == rule].sort_values("share_kept")
        fig.add_trace(go.Scatter(x=c.share_kept * 100, y=c.edge_c, mode="lines+markers", name=rule, line=dict(color=colour, dash=dash, width=2),
                                 marker=dict(size=7), hovertemplate=f"{rule}<br>keep %{{x:.0f}}% of trades: %{{y:.2f}}¢ per trade<extra></extra>"))
    fig.add_vline(x=ms["share_kept"] * 100, line_color=AXIS, line_dash="dot", annotation_text=f"frozen cutoff keeps {ms['share_kept']:.1%}",
                  annotation_font_color=INK_2, annotation_position="top right")
    style(fig, height=420, title="Spread kept 30 s after the trade, before fees, by share of trades a maker accepts",
          xtitle="share of trades kept (%)", ytitle="cents per trade", legend=True)
    fig.update_yaxes(rangemode="tozero")
    show(fig)
    cols = st.columns(5)
    cols[0].metric("Keep every trade", cents(ms["keep_all_edge_c"]), border=True)
    for col, (rule, v) in zip(cols[1:], ms["rules"].items()):
        col.metric(rule, cents(v["edge_c"]), help=f"95% interval {cents(v['ci_low'])} to {cents(v['ci_high'])}, resampling the {ms['test_days']} test days", border=True)
    diff = ms["model_minus"]["Widest spread first"]
    st.markdown(f"The model minus the plain spread rule: **{cents(diff['diff_c'])}**, 95% interval {cents(diff['ci_low'])} to "
                f"{cents(diff['ci_high'])}. Eight test days cannot separate rules this close.")
    st.markdown("**As a forecast, the model was no better than predicting each market's average** (lower error is better):")
    st.dataframe(D["model_rmse"].rename(columns={"model": "Model", "rmse_c": "RMSE (¢)", "mae_c": "Mean absolute error (¢)"}), hide_index=True,
                 column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ["RMSE (¢)", "Mean absolute error (¢)"]})

# ---------------------------------------------------------------- 5. PIN
with tabs[4]:
    ps = D["pin_summary"]
    st.subheader("The informed-trading theory did not survive new data")
    st.markdown(
        "Theory says markets with more informed traders should cost makers more. PIN, the probability of informed trading, "
        "estimates that share for each market from its pattern of buys and sells. In training we found the opposite of the "
        "theory, then the result flipped on data we had not touched.")
    sc = D["pin_scatter"]
    fig = go.Figure(go.Scatter(x=sc.pin, y=sc.adverse_move, mode="markers", marker=dict(size=11, color=GREY_DARK, line=dict(color="white", width=1)),
                               customdata=sc[["name", "code", "n_trades"]],
                               hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>PIN %{x:.2f}<br>lost to price moves %{y:.2f}¢<extra></extra>"))
    fig.add_hline(y=0, line_color=AXIS)
    style(fig, height=420, title="Training, Oct 13 – Nov 6: markets with higher PIN looked cheaper to quote, not costlier",
          xtitle="PIN (estimated share of informed order flow)", ytitle="price move against makers after 30 s (¢)")
    show(fig)
    tests = D["pin_tests"]
    key = tests[tests.test.isin(["in-sample 30s, all series: Spearman", "in-sample 30s, excluding weather: Spearman",
                                 "PRIMARY fresh holdout Nov 23-Dec 2, 30s: Spearman (one-sided, negative)"])].copy()
    key["Test"] = ["Training, all markets", "Training, weather markets removed", "New data Nov 23 – Dec 2, written down in advance"]
    st.dataframe(key[["Test", "n_series", "estimate", "p", "p_holm"]].rename(columns={
        "n_series": "Markets", "estimate": "Correlation (Spearman)", "p": "p-value", "p_holm": "p-value after correcting for all tests"}), hide_index=True,
        column_config={"Correlation (Spearman)": st.column_config.NumberColumn(format="%.2f"), "p-value": st.column_config.NumberColumn(format="%.3f"),
                       "p-value after correcting for all tests": st.column_config.NumberColumn(format="%.2f")})
    o = ps["outcome"]
    st.markdown(f"We ran {ps['n_tests']} versions of this analysis. PIN also failed to help predict how {o['markets']} markets settled: "
                f"the Brier score went from {o['brier_open_price']:.4f} to {o['brier_open_price_plus_news']:.4f} when its news score was added (lower is better).")
    with st.expander(f"All {ps['n_tests']} tests"):
        st.dataframe(tests.rename(columns={"test": "Test", "n_series": "Markets", "estimate": "Estimate", "p": "p-value", "p_holm": "Holm-adjusted p"}), hide_index=True)

# ---------------------------------------------------------------- 6. backtest
with tabs[5]:
    bt = D["backtest_scenarios"]
    st.subheader("A newcomer joining the back of the line loses money")
    st.markdown(
        "Our simulator replays every book change and trade in the order we received them, puts our own 10-contract quotes "
        "behind everyone already waiting at that price, and adds a delay. **Naive** joins the best bid and ask, "
        "**Avellaneda–Stoikov** is the textbook market-making model that adjusts for inventory and volatility, and "
        "**Model-guided** quotes only when the markout model expects a safe fill. Test week: Nov 15–22, 36 markets.")
    scen_names = bt.sort_values("scenario_order").scenario.unique().tolist()
    scen = st.segmented_control("Queue and delay assumption", scen_names, default=scen_names[1], key="scenario") or scen_names[1]
    sel = bt[bt.scenario == scen]
    cols = st.columns(3)
    for col, r in zip(cols, sel.itertuples()):
        col.metric(r.strategy, dollars(r.net_pnl_usd), help=f"{r.fills:,} fills, {r.contracts:,.0f} contracts in {r.markets} markets; "
                   f"daily mean {dollars(r.daily_mean_usd)} (95% interval {dollars(r.daily_ci_low)} to {dollars(r.daily_ci_high)})", border=True)
    fig = go.Figure()
    for strat, colour in STRATEGY_COLOURS.items():
        s = bt[bt.strategy == strat].sort_values("scenario_order")
        fig.add_trace(go.Bar(x=s.scenario, y=s.net_pnl_usd, name=strat, marker_color=colour,
                             marker_line=dict(color=[INK if sc == scen else colour for sc in s.scenario], width=[2 if sc == scen else 0 for sc in s.scenario]),
                             hovertemplate=f"{strat}<br>%{{x}}: %{{y:$,.0f}}<extra></extra>"))
    fig.add_hline(y=0, line_color=AXIS)
    style(fig, height=420, title="Net profit and loss in the test week under each assumption (outlined: selected)", ytitle="dollars", legend=True)
    fig.update_layout(barmode="group", bargap=0.25)
    show(fig)
    nb = sel[sel.strategy_key == "naive"].iloc[0]
    real = D["model_summary"]["real_makers_net_cw_c"]
    st.markdown(f"Per contract, naive quoting kept **{cents(nb.net_edge_c)}** while real makers kept **{cents(real)}** in the same week. "
                f"**{nb.sweep_fill_share:.0%}** of naive fills came from trades that went straight through our price, a sign the price was already on the move.")
    st.markdown("**Profit and loss by market**")
    strat = st.selectbox("Strategy", list(STRATEGY_COLOURS), index=0)
    per = D["backtest_per_market"]
    ps_ = per[per.strategy == strat].sort_values("net_pnl_usd")
    fig = go.Figure(go.Bar(x=ps_.net_pnl_usd, y=ps_.name, orientation="h", marker_color=[GOOD if v > 0 else BAD for v in ps_.net_pnl_usd],
                           marker_opacity=0.6, customdata=ps_[["code", "n_fills", "net_edge_c"]],
                           hovertemplate="<b>%{y}</b> (%{customdata[0]})<br>%{x:$,.2f}, %{customdata[1]:,} fills, %{customdata[2]:.2f}¢ per contract<extra></extra>"))
    style(fig, height=max(360, 22 * len(ps_) + 100), title=f"{strat}, base case, test week Nov 15–22", xtitle="net P&L ($)")
    show(fig)

# ---------------------------------------------------------------- 7. data
with tabs[6]:
    st.subheader("Kalshi does not sell its order-book history, so we recorded it")
    c = st.columns(4)
    c[0].metric("Daily recordings", f"{META['daily_files']}", help="One pilot day (Oct 3) and 51 study days (Oct 13 – Dec 2); every SHA-256 checksum verified", border=True)
    c[1].metric("Raw messages replayed", f"{META['raw_messages'] / 1e6:.0f} million", help=f"including {META['book_updates'] / 1e6:.1f} million book updates; {META['raw_bytes'] / 1e9:.2f} GB compressed", border=True)
    c[2].metric("Public trades", f"{META['trades'] / 1e6:.2f} million", help=f"{META['trades_valid_30s']:,} with a valid 30-second label", border=True)
    c[3].metric("Match with Kalshi's quote feed", f"{META['feed_matches'] / META['feed_checks']:.1%}", help=f"{META['feed_checks']:,} checks; {META['sequence_gaps']} sequence gaps", border=True)
    st.graphviz_chart("""
digraph {
  rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fillcolor="#f4f4f4", color="#c2c2c2", fontname="Helvetica", fontsize=11, margin="0.15,0.08"]; edge [color="#8a8a8a"];
  rec [label="Record\\nsnapshots, book changes,\\ntrades, quote feed"];
  rel [label="Publish daily files\\nwith SHA-256 checksums"];
  rep [label="Replay each book\\nin receipt order"];
  val [label="Mark the book unknown\\nafter any reconnect"];
  lab [label="Label each trade:\\nmidpoint before vs\\n5 s, 30 s, 5 min later"];
  chk [label="Check against\\nKalshi's quote feed"];
  out [label="Daily tables:\\nbest quotes, trades,\\nmarkouts, metadata"];
  rec -> rel -> rep -> val -> lab -> out; rep -> chk;
}""")
    days = D["daily"]
    study = days[~days.pilot]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=study.date, y=study.trades_valid_30s, name="with a valid 30-s label", marker_color=GREY_DARK,
                         hovertemplate="%{x}: %{y:,} labelled<extra></extra>"))
    fig.add_trace(go.Bar(x=study.date, y=study.trades - study.trades_valid_30s, name="no valid label (book broke or market closed)", marker_color=GREY,
                         hovertemplate="%{x}: %{y:,} without a label<extra></extra>"))
    style(fig, height=340, title="Public trades recorded per day", ytitle="trades", legend=True)
    fig.update_layout(barmode="stack", bargap=0.15)
    show(fig)
    rate = META["feed_matches"] / META["feed_checks"]
    fig = go.Figure(go.Scatter(x=study.date, y=study.match_rate * 100, mode="lines+markers", line=dict(color=BLUE, width=2), marker=dict(size=6),
                               customdata=study[["feed_checks"]], hovertemplate="%{x}: %{y:.1f}% of %{customdata[0]:,} checks<extra></extra>"))
    fig.add_hline(y=rate * 100, line_color=GREY_DARK, line_dash="dash", annotation_text=f"all days {rate:.1%}", annotation_font_color=INK_2)
    style(fig, height=320, title="Share of checks where our rebuilt book matched Kalshi's quote feed", ytitle="% matched")
    fig.update_yaxes(range=[95, 100])
    show(fig)
    st.markdown(
        "**Three rules keep the labels honest**\n"
        "1. Replay messages in the order our server received them, never by Kalshi's timestamps, so no feature can see the future.\n"
        "2. Treat a book as unknown after any reconnect or refresh until a fresh snapshot arrives.\n"
        "3. Count a trade's markout only if the book stayed valid from the trade to the horizon.")
    with st.expander("Daily table"):
        st.dataframe(days, hide_index=True)

# ---------------------------------------------------------------- 8. method
with tabs[7]:
    st.subheader("How we kept the numbers honest, and what we would change")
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
    style(fig, height=260, title="One chronological split: nothing from a later period was used to build an earlier step")
    fig.update_xaxes(type="date")
    fig.update_yaxes(autorange="reversed")
    show(fig)
    st.markdown(
        "**The main weakness is that this is one split.** We looked at the validation and test weeks more than once while "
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
    style(fig, height=240, title="Planned: walk-forward evaluation (grey = refit on everything before, blue = test week)")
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
    st.markdown(f"Code and results: [{REPO_URL.split('github.com/')[1]}]({REPO_URL}) · raw daily recordings: [kalshi-data releases]({DATA_URL})")

st.divider()
st.caption(f"Team Bad Fills Only: Aly Hegazy, Arsh Anand, Sam Strugger, Selina Zhu, Sophia Scharf · results regenerated "
           f"{META['results_regenerated_utc'][:10]} (commit {META['commit']}) · historical research, not trading advice.")
