"""Turn the research results into the small tables the dashboard reads.

The research pipeline writes its outputs to results/ (cost tables, model report,
PIN tests, backtest summaries, daily data checks). Those files are large and
nested; the dashboard only needs a few thousand rows. This script reads them,
adds readable market names, and writes flat CSV/JSON files to dashboard/data/.

Run it from the repository root whenever results/ is regenerated:

    python dashboard/prepare_data.py              # reads ./results
    python dashboard/prepare_data.py --results path/to/results

Every number the dashboard shows comes from these files, so the dashboard and
the slides always agree with the repository.
"""
from __future__ import annotations

import argparse
import glob
import json
import subprocess
from pathlib import Path

import pandas as pd

from market_names import ALL, group, name

HERE = Path(__file__).resolve().parent

WINDOWS = {  # cost-table file -> (label, dates)
    "train": ("Training", "Oct 13 - Nov 6"),
    "holdout": ("Validation + test", "Nov 7 - 22"),
    "fresh": ("New data", "Nov 23 - Dec 2"),
    "full": ("Training + validation + test", "Oct 13 - Nov 22"),
}
STRATEGIES = {"naive": "Naive (join best)", "avellaneda_stoikov": "Avellaneda-Stoikov", "model_guided": "Model-guided"}
SCENARIOS = [  # file, scenario label, order
    ("summary_test_queue_pessimistic.csv", "Always last in line", 0),
    ("summary_test.csv", "Base case (pro-rata line, 100 ms)", 1),
    ("summary_test_queue_optimistic.csv", "Any trade at our price fills us", 2),
    ("summary_test_latency_0.csv", "No delay (0 ms)", 3),
    ("summary_test_latency_500.csv", "Slow (500 ms)", 4),
]


def cost_tables(results: Path):
    """Per-market and pooled maker economics for each period and horizon (cents per contract)."""
    keep = ["series", "horizon_s", "n_trades", "total_contracts", "n_markets", "n_days", "low_sample",
            "official_maker_multiplier", "es_cw", "as_cw", "rs_cw", "maker_fee_cw",
            "net_rs_cw", "net_rs_cw_ci_low", "net_rs_cw_ci_high", "net_rs_stress_cw"]
    frames = []
    for key, (label, dates) in WINDOWS.items():
        df = pd.read_csv(results / f"cost_tables_{key}.csv", usecols=keep)
        df.insert(0, "window", key)
        df.insert(1, "window_label", label)
        df.insert(2, "window_dates", dates)
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={"series": "code", "es_cw": "spread_captured", "as_cw": "adverse_move",
                            "rs_cw": "realized_spread", "maker_fee_cw": "maker_fee", "net_rs_cw": "net_edge",
                            "net_rs_cw_ci_low": "net_lo", "net_rs_cw_ci_high": "net_hi",
                            "net_rs_stress_cw": "net_edge_fee_stress"})
    df["name"] = df.code.map(name)
    df["group"] = df.code.map(group)
    pooled = df[df.code == ALL].drop(columns=["code", "name", "group", "low_sample", "official_maker_multiplier"])
    markets = df[(df.code != ALL) & (~df.low_sample)].drop(columns=["low_sample"])
    return pooled.round(4), markets.round(4)


def daily(results: Path):
    rows = []
    for f in sorted(glob.glob(str(results / "day_summary_*.json"))):
        d = json.loads(Path(f).read_text())
        r, t, v = d["reconstruction_stats"], d["ticker_validation"], d["valid_30s_overall"]
        rows.append({"date": d["date_utc"], "pilot": d["date_utc"] < "2026-10-13",
                     "raw_messages": r["total_lines"], "book_updates": r["deltas_applied"],
                     "snapshots": r["snapshots_applied"], "sequence_gaps": r["seq_gaps"],
                     "trades": r["trades_parsed"], "trades_valid_30s": v["n_trades"],
                     "feed_checks": t["checked"], "feed_matches": t["matched"]})
    df = pd.DataFrame(rows)
    df["match_rate"] = (df.feed_matches / df.feed_checks).round(5)
    df["valid_share"] = (df.trades_valid_30s / df.trades).round(5)
    return df


def model(results: Path):
    rep = json.loads((results / "phase_d_e_test_report.json").read_text())
    mr = rep["economic_evaluation"]["matched_retention"]
    labels = {"ml": "Markout model", "spread": "Widest spread first", "imbalance": "Most lopsided book first", "random": "Random"}
    curve = []
    for point in mr["curve"]:
        for key, pol in point["policies"].items():
            curve.append({"rule": labels[key], "rule_key": key, "share_kept": round(pol["retention_trades"], 4),
                          "trades_kept": pol["n_trades"], "edge_c": round(pol["rs_tw"], 4)})
    prim = mr["primary"]
    boot = prim["day_bootstrap"]
    primary = {
        "test_window": rep["test_range"], "test_trades": rep["test_rows"], "model": rep["frozen_model"],
        "threshold_c": rep["frozen_edge_threshold_cents"], "trades_kept": prim["n_retained_each"],
        "share_kept": prim["retention_trades"],
        "keep_all_edge_c": rep["economic_evaluation"]["policy_a_all"]["rs_tw"],
        "rules": {labels[k]: {"edge_c": v["rs_tw"],
                              "ci_low": boot["policy_intervals"][k]["rs_tw_cents"]["ci_low"],
                              "ci_high": boot["policy_intervals"][k]["rs_tw_cents"]["ci_high"]}
                  for k, v in prim["policies"].items()},
        "model_minus": {labels[k]: {"diff_c": v["rs_tw_cents"]["estimate"], "ci_low": v["rs_tw_cents"]["ci_low"],
                                    "ci_high": v["rs_tw_cents"]["ci_high"]}
                        for k, v in boot["ml_minus_baseline"].items()},
        "test_days": boot["n_clusters"],
        # what real makers kept in the test week after official fees, contract-weighted (compare with the backtest)
        "real_makers_net_cw_c": next(f["policy_a_net_rs_cw"] for f in rep["accounting_fee_scenarios"]
                                     if f.get("maker_fee_scenario") == "official"),
    }
    names = {"global_mean": "Overall average", "series_mean": "Each market's average",
             "simple_spread_imb_ridge": "Linear model: spread + imbalance", "full_ridge": "Linear model: all features",
             "hist_gbdt": "Gradient boosting (chosen)"}
    rmse = pd.DataFrame([{"model": names[k], "rmse_c": round(v["rmse"], 4), "mae_c": round(v["mae"], 4)}
                         for k, v in rep["test_metrics"].items()])
    return pd.DataFrame(curve), primary, rmse


def pin(results: Path, markets: pd.DataFrame):
    rob = json.loads((results / "pin_robustness.json").read_text())
    tests = pd.DataFrame(rob["tests"])[["test", "n_series", "estimate", "p", "p_holm"]].round(4)
    series = pd.read_csv(results / "pin_train_series.csv")[["series", "pin", "n_trades"]]
    as30 = markets[(markets.window == "train") & (markets.horizon_s == 30)][["code", "adverse_move", "net_edge"]]
    scatter = series.merge(as30, left_on="series", right_on="code").drop(columns="series")
    scatter["name"] = scatter.code.map(name)
    scatter["group"] = scatter.code.map(group)
    outcome = json.loads((results / "pin_fresh_outcome_test.json").read_text())
    summary = {"primary": rob["primary_fresh_holdout"], "n_tests": rob["n_tests"],
               "outcome": {"markets": outcome["n_markets"], "dates": outcome["n_dates"],
                           "brier_open_price": outcome["models"]["open_price"]["brier"],
                           "brier_open_price_plus_news": outcome["models"]["open_price+news"]["brier"]}}
    return tests, scatter.round(4), summary


def backtest(results: Path):
    rows = []
    for f, label, order in SCENARIOS:
        df = pd.read_csv(results / "backtest" / f)
        for r in df.itertuples():
            rows.append({"scenario": label, "scenario_order": order, "strategy": STRATEGIES[r.strategy],
                         "strategy_key": r.strategy, "net_pnl_usd": round(r.net_pnl_usd, 2),
                         "daily_mean_usd": round(r.daily_mean_usd, 2), "daily_ci_low": round(r.daily_mean_ci_low, 2),
                         "daily_ci_high": round(r.daily_mean_ci_high, 2), "fills": r.n_fills,
                         "contracts": round(r.contracts_filled, 2), "markets": r.markets_traded,
                         "spread_captured_c": round(r.es_cents_cw, 4), "adverse_move_c": round(r.as_30s_cents_cw, 4),
                         "net_edge_c": round(r.net_rs_30s_cents_cw, 4), "sweep_fill_share": round(r.through_fill_share, 4)})
    per = pd.read_csv(results / "backtest" / "per_series_test.csv")
    per = per.rename(columns={"series": "code", "net_rs_30s_cw": "net_edge_c"})
    per["strategy"] = per.strategy.map(STRATEGIES)
    per["name"] = per.code.map(name)
    per["group"] = per.code.map(group)
    return pd.DataFrame(rows), per.round(4)


def meta(results: Path, days: pd.DataFrame):
    audit = json.loads((results / "regeneration_audit.json").read_text())
    try:
        commit = subprocess.run(["git", "-C", str(results), "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        commit = "unknown"
    return {
        "commit": commit,
        "results_regenerated_utc": audit["completed_at_utc"],
        "daily_files": int(len(days)),
        "study_days": int((~days.pilot).sum()),
        "raw_messages": int(days.raw_messages.sum()),
        "book_updates": int(days.book_updates.sum()),
        "trades": int(days.trades.sum()),
        "trades_valid_30s": int(days.trades_valid_30s.sum()),
        "feed_checks": int(days.feed_checks.sum()),
        "feed_matches": int(days.feed_matches.sum()),
        "sequence_gaps": int(days.sequence_gaps.sum()),
        "raw_bytes": int(sum(f["bytes"] for f in audit["raw_files_sha256_verified"])),
        "checksums_verified": int(len(audit["raw_files_sha256_verified"])),
        "tests_passed": audit["tests"]["passed"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=HERE.parent / "results")
    ap.add_argument("--out", type=Path, default=HERE / "data")
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    pooled, markets = cost_tables(args.results)
    pooled.to_csv(out / "periods.csv", index=False)
    markets.to_csv(out / "markets.csv", index=False)
    days = daily(args.results)
    days.to_csv(out / "daily.csv", index=False)
    curve, primary, rmse = model(args.results)
    curve.to_csv(out / "model_curve.csv", index=False)
    rmse.to_csv(out / "model_rmse.csv", index=False)
    (out / "model_summary.json").write_text(json.dumps(primary, indent=1) + "\n")
    tests, scatter, pin_summary = pin(args.results, markets)
    tests.to_csv(out / "pin_tests.csv", index=False)
    scatter.to_csv(out / "pin_scatter.csv", index=False)
    (out / "pin_summary.json").write_text(json.dumps(pin_summary, indent=1) + "\n")
    bt, per = backtest(args.results)
    bt.to_csv(out / "backtest_scenarios.csv", index=False)
    per.to_csv(out / "backtest_per_market.csv", index=False)
    m = meta(args.results, days)
    (out / "meta.json").write_text(json.dumps(m, indent=1) + "\n")
    print(json.dumps(m, indent=1))
    print(f"wrote {len(list(out.iterdir()))} files to {out}")


if __name__ == "__main__":
    main()
