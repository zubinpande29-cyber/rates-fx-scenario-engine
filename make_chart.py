"""Build reports/scenario_chart.png from the existing CSVs in reports/.

Left: scenario P&L by event (full revaluation vs linear vs linear+quadratic).
Right: net key-rate DV01 by tenor and currency. No network access needed.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"


def main():
    sc = pd.read_csv(REPORTS / "scenario_summary.csv")
    kr = pd.read_csv(REPORTS / "key_rate_dv01.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

    x = np.arange(len(sc))
    w = 0.26
    series = [
        ("full_pnl", "Full revaluation", "#1f3b5c"),
        ("linear_pnl", "Linear (DV01 and FX delta)", "#8aa4bf"),
        ("explained_pnl", "Linear + convexity", "#d98c3f"),
    ]
    for i, (col, label, color) in enumerate(series):
        ax1.bar(x + (i - 1) * w, sc[col] / 1e6, w, label=label, color=color)
    ax1.axhline(0, color="black", lw=0.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels([s.replace("_", " ") for s in sc["scenario"]])
    ax1.set_ylabel("P&L, USD millions")
    ax1.set_title("Scenario P&L by event (hypothetical book)")
    ax1.legend(frameon=False, fontsize=8)

    ladder = kr.pivot_table(index="factor", values="dv01_usd", aggfunc="sum")["dv01_usd"]
    ccys, tenors = ["USD", "EUR", "JPY"], ["1Y", "2Y", "5Y", "10Y", "30Y"]
    xt = np.arange(len(tenors))
    colors = {"USD": "#1f3b5c", "EUR": "#d98c3f", "JPY": "#6a9f58"}
    for i, c in enumerate(ccys):
        vals = [ladder.get(f"{c}_{t}", 0.0) for t in tenors]
        ax2.bar(xt + (i - 1) * w, vals, w, label=c, color=colors[c])
    ax2.axhline(0, color="black", lw=0.8)
    ax2.set_xticks(xt)
    ax2.set_xticklabels(tenors)
    ax2.set_ylabel("Net DV01, USD per bp")
    ax2.set_title("Key-rate DV01 ladder")
    ax2.legend(frameon=False, fontsize=8)

    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = REPORTS / "scenario_chart.png"
    fig.savefig(out, dpi=130)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
