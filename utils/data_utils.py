"""Loading, filtering and summary helpers used by the Streamlit app."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# ---- palette (same as the Component 1 proposal) ----
NAVY, TEAL, GOLD, SLATE = "#203864", "#2A7F86", "#C9973A", "#5C677D"
TEXT, GRID, BG, CARD = "#26364A", "#D9E0E6", "#F5F7FA", "#FFFFFF"
TERRACOTTA = "#B86B5E"          # negative end of the diverging scale
LIGHT_TEAL = "#8FC1C5"

CATEGORY_COLORS = {"Athleisure": TEAL, "Bottoms": NAVY, "Outerwear": SLATE,
                   "Tops": LIGHT_TEAL, "Traditional Wear": GOLD}
SEASON_COLORS = {"Summer": GOLD, "Winter": NAVY, "All-Season": TEAL}
CUSTOMER_COLORS = {"New": TEAL, "Returning": NAVY}
BAND_COLORS = [TEAL, "#397A88", "#4B7189", NAVY]       # same ramp as Component 1

ORDERS = {
    "Product_Category": ["Athleisure", "Bottoms", "Outerwear", "Tops", "Traditional Wear"],
    "Season": ["Summer", "Winter", "All-Season"],
    "Customer_Type": ["New", "Returning"],
    "Gender": ["Men", "Women"],
    "Size": ["S", "M", "L", "XL", "XXL"],
    "Payment_Method": ["Card", "Cash", "Net Banking", "UPI"],
    "Age_Group": ["18-24", "25-34", "35-44", "45-54", "55-64"],
    "Price_Band": ["Low", "Lower-Mid", "Upper-Mid", "High"],
    "Discount_Band": ["0-10%", "10-20%", "20-30%", "30-40%", "40-50%"],
    "Stock_Band": ["Out of stock (0)", "1-99", "100-199", "200-299", "300-399", "400-499"],
    "Return_Group": ["Low (<10%)", "Medium (10-20%)", "High (20-30%)"],
    "Frequency_Group": ["0-1", "1-2", "2-3", "3+"],
    "Rating_Group": ["Below 3", "3.0-3.5", "3.5-4.0", "4.0-4.5", "4.5-5.0"],
}

LABELS = {
    "Selling_Price": "Selling price", "Cost_Price": "Cost price",
    "Discount_Percentage": "Discount (%)", "Quantity_Sold": "Quantity sold (units)",
    "Total_Sales": "Recorded sales value", "Stock_Availability": "Stock availability (units)",
    "Customer_Age": "Customer age (years)", "Purchase_Frequency": "Purchase frequency",
    "Store_Rating": "Store rating", "Return_Rate": "Return rate (%)",
    "Calculated_Sales_Value": "Calculated sales value (estimate)",
    "Est_Unit_Margin": "Estimated unit margin",
    "Product_Category": "Product category", "Price_Band": "Selling-price band",
}

EXTREME_OPTIONS = ["All valid records", "Typical records (exclude flagged extremes)"]


# ------------------------------------------------------------- loading ----
@st.cache_resource(show_spinner="Loading data")
def load_clean():
    df = pd.read_csv(DATA_DIR / "clothing_sales_cleaned.csv")
    for col, order in ORDERS.items():
        if col in df.columns:
            df[col] = pd.Categorical(df[col], categories=order, ordered=True)
    for col in ["Brand", "Product_Name", "Color", "Sales_Category"]:
        df[col] = df[col].astype("category")
    return df


@st.cache_resource
def load_raw():
    return pd.read_csv(DATA_DIR / "clothing_sales_raw.csv")


@st.cache_data
def load_stats():
    return json.loads((DATA_DIR / "cleaning_stats.json").read_text())


@st.cache_data
def load_log():
    return pd.read_csv(DATA_DIR / "cleaning_log.csv")


# ------------------------------------------------------------- filters ----
def default_filters(df):
    """Default (= no filtering) value of every sidebar control."""
    return {
        "categories": list(ORDERS["Product_Category"]),
        "brands": sorted(df.Brand.cat.categories),
        "seasons": list(ORDERS["Season"]),
        "genders": list(ORDERS["Gender"]),
        "customer_types": list(ORDERS["Customer_Type"]),
        "age_range": (int(df.Customer_Age.min()), int(df.Customer_Age.max())),
        "price_range": (0.0, float(np.ceil(df.Selling_Price.max() / 50) * 50)),
        "discount_range": (0.0, float(np.ceil(df.Discount_Percentage.max()))),
        "extreme_mode": EXTREME_OPTIONS[0],
    }


@st.cache_resource(show_spinner=False, max_entries=24)
def apply_filters(f_items: tuple):
    """Filter the cleaned data. `f_items` is a hashable version of the filter dict
    so Streamlit can cache the result.

    Range filters are applied only when the user narrows them. Records whose
    value is missing are therefore never dropped silently by an unrelated filter.
    """
    f = dict(f_items)
    df = load_clean()
    defaults = default_filters(df)
    mask = (df.Product_Category.isin(f["categories"]) & df.Brand.isin(f["brands"])
            & df.Season.isin(f["seasons"]) & df.Gender.isin(f["genders"])
            & df.Customer_Type.isin(f["customer_types"]))
    for key, col in [("age_range", "Customer_Age"), ("price_range", "Selling_Price"),
                     ("discount_range", "Discount_Percentage")]:
        if tuple(f[key]) != tuple(defaults[key]):
            mask &= df[col].between(*f[key])
    if f["extreme_mode"] == EXTREME_OPTIONS[1]:
        mask &= ~df.Flag_Extreme
    return df[mask]


def freeze(filters: dict) -> tuple:
    return tuple((k, tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in sorted(filters.items()))


def describe_filters(filters, defaults):
    """Short text list of the filters that are currently active."""
    active = []
    names = {"categories": "category", "brands": "brand", "seasons": "season",
             "genders": "gender", "customer_types": "customer type"}
    for key, name in names.items():
        if set(filters[key]) != set(defaults[key]):
            active.append(f"{name}: {', '.join(filters[key]) if len(filters[key]) <= 3 else str(len(filters[key])) + ' selected'}")
    for key, name in [("age_range", "age"), ("price_range", "selling price"), ("discount_range", "discount")]:
        if tuple(filters[key]) != tuple(defaults[key]):
            active.append(f"{name}: {filters[key][0]:g} to {filters[key][1]:g}")
    if filters["extreme_mode"] == EXTREME_OPTIONS[1]:
        active.append("flagged extremes excluded")
    return active


# ------------------------------------------------------------ statistics ----
def fmt_big(x):
    """Compact number format without inventing a currency."""
    if pd.isna(x):
        return "n/a"
    for div, suffix in [(1e9, " bn"), (1e6, " M"), (1e3, " K")]:
        if abs(x) >= div:
            return f"{x / div:,.2f}{suffix}"
    return f"{x:,.0f}"


def coverage_text(df, col, label=None):
    n_valid = int(df[col].notna().sum())
    label = label or LABELS.get(col, col)
    return f"{label}: {n_valid:,} of {len(df):,} filtered records have a valid value."


def pair_stats(df, x, y):
    """Pearson and Spearman on complete pairs only (pairwise deletion)."""
    sub = df[[x, y]].dropna()
    n = len(sub)
    if n < 10 or sub[x].nunique() < 2 or sub[y].nunique() < 2:
        return {"n": n, "pearson": np.nan, "spearman": np.nan}
    return {"n": n, "pearson": float(sub[x].corr(sub[y])),
            "spearman": float(sub[x].corr(sub[y], method="spearman"))}


def group_mean_ci(df, by, value, observed=True):
    """Mean and 95% normal-approximation confidence interval per group."""
    g = df.groupby(by, observed=observed)[value]
    out = g.agg(["count", "mean", "std", "median"]).reset_index()
    out["se"] = out["std"] / np.sqrt(out["count"].clip(lower=1))
    out["ci"] = 1.96 * out["se"]
    return out


def kruskal_p(df, by, value):
    groups = [g.dropna().to_numpy() for _, g in df.groupby(by, observed=True)[value] if g.notna().sum() > 1]
    if len(groups) < 2:
        return np.nan
    return float(stats.kruskal(*groups)[1])


def sample_for_plot(df, n=6000, seed=42):
    """Reproducible sample used only for drawing scatter plots."""
    return df if len(df) <= n else df.sample(n, random_state=seed)


def p_text(p):
    if pd.isna(p):
        return "not testable"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def spread_pct(means):
    """Gap between highest and lowest group mean, as % of the lowest."""
    means = means.dropna()
    if len(means) < 2 or means.min() == 0:
        return np.nan
    return float((means.max() - means.min()) / abs(means.min()) * 100)
