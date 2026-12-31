
#!/usr/bin/env python3

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, FuncFormatter


# ------------------------------------------------------------
# Configuration
# ------------------------------------------------------------

COST_COLUMNS = [
    "uncached (USD)",
    "cached (USD)",
    "output (USD)",
]

PRICE_COLUMNS = [
    "uncached/1M (USD)",
    "cached/1M (USD)",
    "output/1M (USD)",
]

COLORS = {
    "uncached": "#E76F51",
    "cached": "#2A9D8F",
    "output": "#457B9D",
}


# ------------------------------------------------------------
# Load and validate data
# ------------------------------------------------------------

def load_data(csv_path):
    df = pd.read_csv(csv_path)

    required = ["Model"] + COST_COLUMNS + PRICE_COLUMNS

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing CSV columns: {', '.join(sorted(missing))}"
        )

    # Handle optional CSV schema/type rows such as:
    # String,Float,Float,Float,Float,Float,Float

    for col in COST_COLUMNS + PRICE_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=PRICE_COLUMNS + COST_COLUMNS)
    df = df[df["Model"].notna()]

    if df.empty:
        raise ValueError("No valid model data found in CSV.")

    return df


# ------------------------------------------------------------
# Derive metrics
# ------------------------------------------------------------

def calculate_metrics(df):
    df = df.copy()

    # Actual spending
    df["total_actual_cost"] = df[COST_COLUMNS].sum(axis=1)

    # Cost-based utilization:
    # Share of total actual spending allocated to each category.
    # This is a spending proxy, not token-count utilization.

    for col in COST_COLUMNS:
        name = col.split(" ")[0]
        df[f"{name}_utilization"] = (
            df[col] / df["total_actual_cost"].replace(0, np.nan)
        )

    # Cache efficiency:
    # Fraction of uncached input price saved by caching.

    df["cache_efficiency"] = (
        1 - df["cached/1M (USD)"] / df["uncached/1M (USD)"]
    )

    # Cached input cost relative to uncached input cost.

    df["cache_cost_ratio"] = (
        df["cached/1M (USD)"] / df["uncached/1M (USD)"]
    )

    # Arithmetic average of the three published rates.
    # Not usage-weighted: actual token counts are not supplied.

    df["avg_cost_per_1M"] = df[PRICE_COLUMNS].mean(axis=1)

    # Cost spread between highest and lowest published rates.

    df["price_spread"] = (
        df[PRICE_COLUMNS].max(axis=1)
        - df[PRICE_COLUMNS].min(axis=1)
    )

    # Potential savings if the actual cached-input spend had
    # instead been charged at the uncached input price.
    # Assumes cached and uncached spend columns represent
    # comparable input token volumes.

    df["estimated_cache_savings"] = (
        df["cached (USD)"]
        * (
            df["uncached/1M (USD)"]
            / df["cached/1M (USD)"].replace(0, np.nan)
            - 1
        )
    )

    return df


# ------------------------------------------------------------
# Visualization
# ------------------------------------------------------------

def create_dashboard(df, output_path):
    models = df["Model"].astype(str)
    x = np.arange(len(df))

    fig, axes = plt.subplots(
        2, 3,
        figsize=(19, 11),
        constrained_layout=True,
    )

    fig.suptitle(
        "LLM Token Economics Dashboard",
        fontsize=20,
        fontweight="bold",
    )

    # --------------------------------------------------------
    # 1. Cost utilization
    # --------------------------------------------------------

    ax = axes[0, 0]

    utilization_cols = [
        "uncached_utilization",
        "cached_utilization",
        "output_utilization",
    ]

    bottom = np.zeros(len(df))

    for col, label, color in zip(
        utilization_cols,
        ["Uncached Input", "Cached Input", "Output"],
        COLORS.values(),
    ):
        values = df[col].fillna(0).to_numpy()

        ax.bar(
            x,
            values,
            bottom=bottom,
            label=label,
            color=color,
        )

        bottom += values

    ax.set_title("Cost Utilization Breakdown")
    ax.set_ylabel("Share of Actual Spending")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xticks(x, models, rotation=35, ha="right")
    ax.legend(fontsize=8)

    # --------------------------------------------------------
    # 2. Cache efficiency
    # --------------------------------------------------------

    ax = axes[0, 1]

    efficiency = df["cache_efficiency"] * 100

    bars = ax.bar(
        x,
        efficiency,
        color=COLORS["cached"],
    )

    ax.bar_label(
        bars,
        fmt="%.1f%%",
        padding=3,
        fontsize=9,
    )

    ax.set_title("Cache Efficiency")
    ax.set_ylabel("Cost Reduction vs Uncached Input")
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda y, _: f"{y:.0f}%")
    )
    ax.set_xticks(x, models, rotation=35, ha="right")

    # --------------------------------------------------------
    # 3. Average price per 1M tokens
    # --------------------------------------------------------

    ax = axes[0, 2]

    bars = ax.bar(
        x,
        df["avg_cost_per_1M"],
        color=COLORS["output"],
    )

    ax.bar_label(
        bars,
        fmt="$%.4f",
        padding=3,
        fontsize=8,
    )

    ax.set_title("Average Published Cost per 1M Tokens")
    ax.set_ylabel("USD / 1M Tokens")
    ax.set_xticks(x, models, rotation=35, ha="right")

    # --------------------------------------------------------
    # 4. Published pricing breakdown
    # --------------------------------------------------------

    ax = axes[1, 0]

    width = 0.25

    for i, (col, label, color) in enumerate(zip(
        PRICE_COLUMNS,
        ["Uncached Input", "Cached Input", "Output"],
        COLORS.values(),
    )):
        ax.bar(
            x + (i - 1) * width,
            df[col],
            width=width,
            label=label,
            color=color,
        )

    ax.set_title("Published Pricing Breakdown")
    ax.set_ylabel("USD / 1M Tokens")
    ax.set_xticks(x, models, rotation=35, ha="right")
    ax.legend(fontsize=8)

    # --------------------------------------------------------
    # 5. Actual cost breakdown
    # --------------------------------------------------------

    ax = axes[1, 1]

    bottom = np.zeros(len(df))

    for col, label, color in zip(
        COST_COLUMNS,
        ["Uncached Input", "Cached Input", "Output"],
        COLORS.values(),
    ):
        values = df[col].to_numpy()

        ax.bar(
            x,
            values,
            bottom=bottom,
            label=label,
            color=color,
        )

        bottom += values

    ax.set_title("Actual Cost Breakdown")
    ax.set_ylabel("USD")
    ax.set_xticks(x, models, rotation=35, ha="right")
    ax.legend(fontsize=8)

    # --------------------------------------------------------
    # 6. Cache savings
    # --------------------------------------------------------

    ax = axes[1, 2]

    savings = df["estimated_cache_savings"].fillna(0)

    bars = ax.bar(
        x,
        savings,
        color=COLORS["cached"],
    )

    ax.bar_label(
        bars,
        fmt="$%.4f",
        padding=3,
        fontsize=8,
    )

    ax.set_title("Estimated Savings from Caching")
    ax.set_ylabel("USD Saved")
    ax.set_xticks(x, models, rotation=35, ha="right")

    # --------------------------------------------------------

    for ax in axes.flat:
        ax.grid(
            axis="y",
            alpha=0.2,
        )
        ax.set_axisbelow(True)

    output_path = Path(output_path)

    fig.savefig(
        output_path.with_suffix(".svg"),
        format="svg",
        bbox_inches="tight",
    )

    plt.show()

    print(f"Dashboard saved to: {output_path}")


# ------------------------------------------------------------
# CLI
# ------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Visualize LLM token economics from CSV."
    )

    parser.add_argument(
        "-f",
        "--file",
        help="Path to token economics CSV",
        default=(Path("data") / "model-usage.csv"),
    )

    parser.add_argument(
        "-o",
        "--output",
        default=(Path("data") / "token_economics.svg"),
        help="Output dashboard SVG",
    )

    args = parser.parse_args()

    df = load_data(args.file)
    df = calculate_metrics(df)

    create_dashboard(
        df,
        args.output,
    )

    print("\nDerived metrics:")
    print(
        df[
            [
                "Model",
                "cache_efficiency",
                "avg_cost_per_1M",
                "total_actual_cost",
                "estimated_cache_savings",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
