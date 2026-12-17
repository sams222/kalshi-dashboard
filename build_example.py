"""Build the "how Kalshi works" example from one day of raw recordings.

Replays a single market's order book from a raw KalshiLogger file (JSONL, .zst)
and writes the small files the dashboard's first tab reads:

  data/example_path.csv     best bid / ask / midpoint every second of the market
  data/example_trades.csv   every public trade in the market, with its 30-second markout
  data/example_events.json  the two trades the article walks through, with the
                            full depth of the book just before each one

Usage (raw files are in the kalshi-data GitHub releases):
  gh release download data-2026-11-03 --repo sams222/kalshi-data --pattern "*.jsonl.zst"
  python dashboard/build_example.py 2026-11-03.jsonl.zst

The defaults reproduce the article's example: Bitcoin up or down,
11:30-11:45 a.m. ET on Nov 3, 2026 (KXBTC15M-26NOV031145-45).
"""
from __future__ import annotations

import argparse
import bisect
import io
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TICKER = "KXBTC15M-26NOV031145-45"
WINDOW_START_ET = "2026-11-03 11:30:00"
EXAMPLES = {  # trade ids of the two trades the article walks through
    "calm": "07272b4b-11e1-99d2-7e2c-0d8ce8d74e76",    # 11:33:39 ET, buyer takes 173 YES at 56c
    "picked": "07272b61-7671-8d71-0d21-d8ef78ed14a0",  # 11:43:01 ET, sellers empty the 64c bid
}


def open_lines(path: Path):
    if path.suffix == ".zst":
        import zstandard
        return io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(path.open("rb")), encoding="utf-8")
    return path.open(encoding="utf-8")


def replay(src: Path, ticker: str, depth_at: dict[str, int]):
    """depth_at maps a name to an exchange timestamp (ms): the book is captured just before it."""
    """Rebuild one market's book in receipt order. Returns top-of-book rows, trades, depth snapshots."""
    yes: dict[float, float] = {}
    no: dict[float, float] = {}
    valid = False
    tops, trades, depth = [], [], {}
    pending = sorted(depth_at.items(), key=lambda kv: kv[1])
    last_key = None

    def top(ts_ms):
        nonlocal last_key
        bid = max(yes) if (valid and yes) else None
        ask = round(1 - max(no), 4) if (valid and no) else None
        key = (valid, bid, ask, yes.get(bid) if bid is not None else None, no.get(round(1 - ask, 4)) if ask is not None else None)
        if key != last_key:
            last_key = key
            tops.append({"ts_ms": ts_ms, "valid": valid, "bid": bid, "ask": ask,
                         "bid_size": key[3], "ask_size": key[4]})

    with open_lines(src) as lines:
        for line in lines:
            if '"kind":"session"' in line:
                rec = json.loads(line)
                if rec.get("event") != "connected" and valid:
                    yes.clear(); no.clear(); valid = False
                    top(rec["recv_ts"] // 1_000_000)
                continue
            if ticker not in line:
                continue
            rec = json.loads(line)
            env = rec.get("msg") or {}
            body = env.get("msg") or {}
            if body.get("market_ticker") != ticker:
                continue
            kind = env.get("type")
            if kind == "orderbook_snapshot":
                yes = {float(p): float(s) for p, s in body.get("yes_dollars_fp") or [] if float(s) > 0}
                no = {float(p): float(s) for p, s in body.get("no_dollars_fp") or [] if float(s) > 0}
                valid = True
                top(rec["recv_ts"] // 1_000_000)
            elif kind == "orderbook_delta" and valid:
                ts = body["ts_ms"]
                while pending and ts >= pending[0][1]:
                    name, _ = pending.pop(0)
                    depth[name] = {
                        "bids": [[p, s] for p, s in sorted(yes.items(), reverse=True)[:6]],
                        "asks": [[round(1 - p, 4), s] for p, s in sorted(no.items(), reverse=True)[:6]],
                    }
                book = yes if body["side"] == "yes" else no
                price = float(body["price_dollars"])
                size = book.get(price, 0.0) + float(body["delta_fp"])
                if size > 1e-9:
                    book[price] = size
                else:
                    book.pop(price, None)
                top(ts)
            elif kind == "trade":
                side = body.get("taker_outcome_side") or body.get("taker_side")
                trades.append({"trade_id": body["trade_id"], "ts_ms": body["ts_ms"],
                               "price": float(body["yes_price_dollars"]), "count": float(body["count_fp"]),
                               "taker_buys_yes": side == "yes"})
    return pd.DataFrame(tops), pd.DataFrame(trades), depth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw_file", type=Path)
    ap.add_argument("--ticker", default=TICKER)
    ap.add_argument("--out", type=Path, default=HERE / "data")
    args = ap.parse_args()

    # first pass: find the example trades' timestamps; second pass: capture the book just before them
    _, first_trades, _ = replay(args.raw_file, args.ticker, {})
    when = {name: int(first_trades.loc[first_trades.trade_id == tid, "ts_ms"].iloc[0]) for name, tid in EXAMPLES.items()}
    tops, trades, depth = replay(args.raw_file, args.ticker, when)
    tops = tops.groupby("ts_ms", as_index=False).last()          # last state within each millisecond
    tops["two_sided"] = tops.valid & tops.bid.notna() & tops.ask.notna()
    tops["mid"] = (tops.bid + tops.ask) / 2
    ts = tops.ts_ms.to_numpy()
    last_update = int(ts[-1])

    def state(t):
        """Book state in force at time t (None before the first snapshot)."""
        i = bisect.bisect_right(ts, t) - 1
        return tops.iloc[i] if i >= 0 else None

    # every second of the 15-minute window
    start = int(pd.Timestamp(WINDOW_START_ET, tz="America/New_York").value // 1_000_000)
    rows = []
    for s in range(0, 901):
        st = state(start + s * 1000)
        if st is not None and st.two_sided:
            rows.append({"second": s, "time_et": (pd.Timestamp(start + s * 1000, unit="ms", tz="UTC").tz_convert("America/New_York")).strftime("%H:%M:%S"),
                         "bid": st.bid, "ask": st.ask, "mid": st.mid})
    path = pd.DataFrame(rows)

    # 30-second markouts: the midpoint 1 ms before the trade vs 30 s after. A trade gets a label only if
    # the book is two-sided at both ends, never invalid in between, and still updating 30 s later.
    inv = tops.loc[~tops.valid, "ts_ms"].to_numpy()
    out = []
    for t in trades.itertuples():
        if t.ts_ms + 30_000 > last_update:
            continue
        pre, post = state(t.ts_ms - 1), state(t.ts_ms + 30_000)
        if pre is None or post is None or not pre.two_sided or not post.two_sided:
            continue
        if ((inv > t.ts_ms - 1) & (inv <= t.ts_ms + 30_000)).any():
            continue
        d = 1 if t.taker_buys_yes else -1
        spread_captured = d * (t.price - pre.mid) * 100
        adverse = d * (post.mid - pre.mid) * 100
        out.append({"trade_id": t.trade_id, "ts_ms": t.ts_ms, "price": t.price, "count": t.count,
                    "taker_buys_yes": t.taker_buys_yes, "mid_before": pre.mid, "mid_30s": post.mid,
                    "spread_captured_c": round(spread_captured, 3), "adverse_move_c": round(adverse, 3),
                    "maker_kept_c": round(spread_captured - adverse, 3)})
    marked = pd.DataFrame(out)

    events = []
    for name, tid in EXAMPLES.items():
        row = marked[marked.trade_id == tid].iloc[0]
        ts_ms = int(row.ts_ms)
        same_ms = trades[(trades.ts_ms == ts_ms) & (trades.taker_buys_yes == row.taker_buys_yes)]
        sweep = same_ms.groupby("price")["count"].sum().round(2).sort_index(ascending=bool(row.taker_buys_yes))
        events.append({"slug": name, "ts_ms": int(ts_ms),
                       "time_et": pd.Timestamp(ts_ms, unit="ms", tz="UTC").tz_convert("America/New_York").strftime("%H:%M:%S"),
                       "second": (ts_ms - start) / 1000, "price": row.price, "count": row["count"],
                       "taker_buys_yes": bool(row.taker_buys_yes), "mid_before": row.mid_before, "mid_30s": row.mid_30s,
                       "spread_captured_c": row.spread_captured_c, "adverse_move_c": row.adverse_move_c,
                       "maker_kept_c": row.maker_kept_c,
                       "same_millisecond": [{"price": float(p), "count": float(c)} for p, c in sweep.items()],
                       "depth": depth.get(name)})

    args.out.mkdir(parents=True, exist_ok=True)
    path.to_csv(args.out / "example_path.csv", index=False)
    marked.to_csv(args.out / "example_trades.csv", index=False)
    trades_summary = {
        "n_trades": int(len(marked)),
        "negative_share": float((marked.maker_kept_c < 0).mean()) if len(marked) else 0.0,
        "mean_maker_kept_c": float(marked.maker_kept_c.mean()) if len(marked) else 0.0,
    }
    (args.out / "example_trades_summary.json").write_text(json.dumps(trades_summary, indent=1) + "\n")
    meta = {"ticker": args.ticker, "window_et": "11:30-11:45 a.m. ET, Nov 3, 2026",
            "trades": int(len(trades)), "trades_with_30s_markout": int(len(marked)),
            "mean_maker_kept_c": round(float(marked.maker_kept_c.mean()), 3),
            "events": events}
    (args.out / "example_events.json").write_text(json.dumps(meta, indent=1, default=float) + "\n")
    print(json.dumps({k: v for k, v in meta.items() if k != "events"}, indent=1))
    for e in events:
        print(e["slug"], e["time_et"], e["price"], e["count"], e["mid_before"], e["mid_30s"], e["maker_kept_c"], e["same_millisecond"])


if __name__ == "__main__":
    main()
