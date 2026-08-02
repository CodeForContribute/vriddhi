#!/usr/bin/env python3
"""
Benchmark the MPS/DMRG tensor-network optimizer against classical mean-variance.

The tensor-network engine in ``src/vriddhi/core/`` is ~2,900 lines carried on the
premise that it produces better allocations than Markowitz. That premise has
never been measured. This script measures it.

It reports, per trial, the L1 distance between the two weight vectors and the
difference in realised Sharpe on held-out data. If the allocations are close and
the Sharpe difference is inside the noise, the tensor core is not earning its
maintenance cost and should stay opt-in.

Usage:
    python scripts/benchmark_optimizers.py --trials 20 --assets 12
    python scripts/benchmark_optimizers.py --returns path/to/returns.csv

With no --returns, synthetic correlated returns are generated so the script is
runnable without market data access.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vriddhi.workers.optimization import (  # noqa: E402
    _run_mean_variance_optimization,
    _run_mps_optimization,
)


def synthetic_returns(
    rng: np.random.Generator,
    n_assets: int,
    n_days: int,
    factor_strength: float = 0.6,
) -> np.ndarray:
    """Correlated daily returns via a single common factor plus idiosyncratic noise."""
    market = rng.normal(0.0004, 0.011, size=n_days)
    betas = rng.uniform(0.5, 1.5, size=n_assets)
    idio = rng.normal(0.0, 0.013, size=(n_days, n_assets))
    return factor_strength * np.outer(market, betas) + (1 - factor_strength) * idio


def sharpe(weights: np.ndarray, returns: np.ndarray) -> float:
    """Annualised Sharpe of a fixed-weight portfolio."""
    port = returns @ weights
    sd = port.std()
    if sd == 0:
        return 0.0
    return float(port.mean() / sd * np.sqrt(252))


#: Long-only, capped at the SEBI 10% single-stock concentration limit.
CONSTRAINTS = {"min_weight": 0.0, "max_weight": 0.10}


def load_returns(path: Path) -> tuple[np.ndarray, list[str]]:
    """
    Load a returns matrix from CSV.

    Expects one column per asset with a header row of symbols. An optional
    leading date column is dropped. Values are periodic returns, not prices.
    """
    import csv

    with path.open(newline="") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        raise ValueError(f"{path}: need a header row and at least one data row")

    header, data = rows[0], rows[1:]
    # Drop a leading date/index column if the first cell is not numeric.
    try:
        float(data[0][0])
        start = 0
    except ValueError:
        start = 1

    symbols = [h.strip() for h in header[start:]]
    matrix = np.array([[float(c) for c in r[start:]] for r in data], dtype=float)
    if matrix.shape[1] != len(symbols):
        raise ValueError(f"{path}: {len(symbols)} symbols but {matrix.shape[1]} columns")
    return matrix, symbols


def run_trial(rng, n_assets, n_days, risk_aversion, split=0.7, returns=None, symbols=None):
    if returns is None:
        returns = synthetic_returns(rng, n_assets, n_days)
        symbols = [f"A{i:02d}" for i in range(n_assets)]
    n_assets = returns.shape[1]
    n_days = returns.shape[0]
    cut = int(n_days * split)
    train, test = returns[:cut], returns[cut:]
    # max_weight must admit a feasible fully-invested solution.
    constraints = dict(CONSTRAINTS, max_weight=max(CONSTRAINTS["max_weight"], 1.5 / n_assets))

    mv = _run_mean_variance_optimization(train, symbols, risk_aversion, constraints)
    mv_w = np.asarray(mv["weights"], dtype=float)

    try:
        # _run_mps_optimization is async and awaits its progress callback.
        async def _noop_progress(_pct):
            return None

        mps = asyncio.run(
            _run_mps_optimization(
                train, symbols, risk_aversion, constraints, {}, _noop_progress
            )
        )
        mps_w = np.asarray(mps["weights"], dtype=float)
    except Exception as exc:  # noqa: BLE001 - benchmark should not abort a sweep
        return {"error": str(exc)}

    return {
        "l1": float(np.abs(mv_w - mps_w).sum()),
        "max_diff": float(np.abs(mv_w - mps_w).max()),
        "mv_sharpe": sharpe(mv_w, test),
        "mps_sharpe": sharpe(mps_w, test),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--assets", type=int, default=12)
    ap.add_argument("--days", type=int, default=756)  # ~3 years
    ap.add_argument("--risk-aversion", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument(
        "--returns",
        type=Path,
        help="CSV of periodic returns (one column per asset, header of symbols). "
        "With real data the run is a single trial, not a synthetic sweep.",
    )
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    rows, errors = [], []

    real_returns = real_symbols = None
    trials = args.trials
    if args.returns:
        real_returns, real_symbols = load_returns(args.returns)
        trials = 1
        print(
            f"loaded {real_returns.shape[0]} periods x {real_returns.shape[1]} "
            f"assets from {args.returns}\n"
        )

    for i in range(trials):
        r = run_trial(
            rng,
            args.assets,
            args.days,
            args.risk_aversion,
            returns=real_returns,
            symbols=real_symbols,
        )
        if "error" in r:
            errors.append(r["error"])
            continue
        rows.append(r)
        print(
            f"trial {i + 1:>3}  L1={r['l1']:.4f}  max_w_diff={r['max_diff']:.4f}  "
            f"Sharpe mv={r['mv_sharpe']:+.3f} mps={r['mps_sharpe']:+.3f}  "
            f"delta={r['mps_sharpe'] - r['mv_sharpe']:+.3f}"
        )

    if not rows:
        print("\nNo successful trials.")
        for e in set(errors):
            print(f"  error: {e}")
        return 1

    l1 = np.array([r["l1"] for r in rows])
    d = np.array([r["mps_sharpe"] - r["mv_sharpe"] for r in rows])

    print("\n" + "=" * 66)
    print(f"trials: {len(rows)} succeeded, {len(errors)} failed")
    print(f"  weight L1 distance   mean={l1.mean():.4f}  median={np.median(l1):.4f}")
    print("  out-of-sample Sharpe delta (mps - mean_variance)")
    print(f"    mean={d.mean():+.4f}  median={np.median(d):+.4f}  sd={d.std():.4f}")
    print(f"    mps wins {int((d > 0).sum())}/{len(d)} trials")

    if len(d) < 2:
        print("\n  Single trial -- no significance test possible. Re-run the")
        print("  synthetic sweep for a distribution, or supply more history.")
        print("=" * 66)
        return 0

    # Paired t-statistic; |t| < 2 is not distinguishable from noise.
    t = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))) if d.std(ddof=1) else 0.0
    print(f"    paired t = {t:+.2f}")
    print()
    if abs(t) < 2:
        print("  VERDICT: no significant difference. The tensor core is not")
        print("           earning its maintenance cost -- keep it opt-in.")
    elif t > 0:
        print("  VERDICT: MPS significantly outperforms. Worth the complexity;")
        print("           consider promoting it back to the default.")
    else:
        print("  VERDICT: MPS significantly underperforms. Consider removal.")
    print("=" * 66)
    if errors:
        print(f"\nfailures ({len(errors)}):")
        for e in sorted(set(errors)):
            print(f"  {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
