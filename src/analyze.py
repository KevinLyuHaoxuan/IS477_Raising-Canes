import json

import matplotlib
import numpy as np
import pandas as pd

from integrate import ANALYTIC, read_counties
from profile_sources import ROOT

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

OUTPUT = ROOT / "outputs" / "analysis"
DENSITY = "grocery_stores_per_10000"
DIABETES = "diabetes_pct_2022"


def plot_density(counties, quartiles, slope, intercept, pearson):
    x, y = counties[DENSITY], counties[DIABETES]
    fig, (ax, groups) = plt.subplots(
        1, 2, figsize=(10.6, 4.75), gridspec_kw={"width_ratios": [1.6, 1]}, layout="constrained"
    )
    fig.suptitle("Grocery store density and diagnosed diabetes", fontsize=16, fontweight="bold")
    ax.scatter(x, y, s=12, alpha=0.25, color="#1b7881", linewidths=0, label="County")
    line_x = np.array([x.min(), x.max()])
    ax.plot(line_x, slope * line_x + intercept, color="#9c421b", lw=2, label="Linear fit")
    ax.set(title=f"A. County-level association  |  n = {len(counties):,}, r = {pearson:.2f}",
           xlabel="Grocery stores per 10,000 residents (2020)", ylabel="Adult diabetes prevalence (%, 2022)")
    ax.legend(loc="upper right", frameon=False)
    group_x = np.arange(1, len(quartiles) + 1)
    groups.plot(group_x, quartiles["mean_diabetes_pct"], marker="o", lw=2, ms=7, color="#1b7881")
    for x_value, y_value in zip(group_x, quartiles["mean_diabetes_pct"]):
        groups.annotate(f"{y_value:.2f}%", (x_value, y_value), xytext=(0, 10),
                        textcoords="offset points", ha="center", color="#1f3640")
    groups.set(title="B. Mean prevalence by density quartile",
               xlabel="Density quartile (lowest to highest)", ylabel="Mean adult diabetes prevalence (%)",
               xticks=group_x, xlim=(0.6, len(quartiles) + 0.4))
    groups.yaxis.set_major_locator(MaxNLocator(5))
    groups.margins(y=0.34)
    for panel in (ax, groups):
        panel.set_axisbelow(True)
        panel.grid(axis="y", alpha=0.2)
        panel.spines[["top", "right"]].set_visible(False)
    fig.savefig(OUTPUT / "grocery_density_diabetes.png", dpi=160)
    plt.close(fig)


def main():
    counties = read_counties(ANALYTIC)
    x, y = counties[DENSITY], counties[DIABETES]
    pearson = float(x.corr(y))
    spearman = float(x.rank().corr(y.rank()))
    slope, intercept = map(float, np.polyfit(x, y, 1))

    # Remove state means to describe within-state association, with each county equally weighted.
    states = counties.groupby("state")
    residual_x = x - states[DENSITY].transform("mean")
    residual_y = y - states[DIABETES].transform("mean")
    cutoff = float(x.quantile(.99))
    below_cutoff = x.le(cutoff)

    quartiles = counties.assign(density_quartile=pd.qcut(x, 4, labels=False) + 1).groupby(
        "density_quartile"
    ).agg(
        counties=("county_fips", "size"),
        density_min=(DENSITY, "min"),
        density_max=(DENSITY, "max"),
        mean_diabetes_pct=(DIABETES, "mean"),
        median_diabetes_pct=(DIABETES, "median"),
    )
    summary = {
        "counties": len(counties),
        "states_and_dc_represented": int(counties["state"].nunique()),
        "median_grocery_stores_per_10000": round(float(x.median()), 6),
        "grocery_density_min": round(float(x.min()), 6),
        "grocery_density_max": round(float(x.max()), 6),
        "mean_diabetes_pct": round(float(y.mean()), 6),
        "median_diabetes_pct": round(float(y.median()), 6),
        "diabetes_pct_min": float(y.min()),
        "diabetes_pct_max": float(y.max()),
        "pearson_r": round(pearson, 6),
        "spearman_rho": round(spearman, 6),
        "ols_percentage_points_per_one_store_per_10000": round(slope, 6),
        "within_state_pearson_r": round(float(residual_x.corr(residual_y)), 6),
        "trimmed_density_cutoff_99th_percentile": round(cutoff, 6),
        "trimmed_counties": int(below_cutoff.sum()),
        "trimmed_pearson_r": round(float(x[below_cutoff].corr(y[below_cutoff])), 6),
        "lowest_minus_highest_quartile_mean_diabetes_pp": round(
            float(quartiles["mean_diabetes_pct"].iloc[0] - quartiles["mean_diabetes_pct"].iloc[-1]), 6
        ),
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    quartiles.to_csv(OUTPUT / "density_quartiles.csv", float_format="%.6f")
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    plot_density(counties, quartiles, slope, intercept, pearson)
    print(f"Analyzed {len(counties):,} counties. Pearson r = {pearson:.3f}, Spearman rho = {spearman:.3f}.")


if __name__ == "__main__":
    main()
