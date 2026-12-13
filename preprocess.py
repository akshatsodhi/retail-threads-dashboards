"""
Reproducible data preparation for the Retail Threads project.

Run from the project folder:

    python preprocess.py

Inputs : data/clothing_sales_raw.csv   (original Kaggle file, never modified)
Outputs: data/clothing_sales_cleaned.csv
         data/cleaning_stats.json      (numbers shown on the Data Quality page)
         data/cleaning_log.csv         (one row per cleaning decision)

Design rule: a value is only changed when it is impossible (for example a
negative price). Missing values are NOT imputed, because the missingness tests
below show it is random and the affected variables are unrelated to the other
columns, so imputation could only add artificial concentrations.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).parent
RAW_PATH = ROOT / "data" / "clothing_sales_raw.csv"
CLEAN_PATH = ROOT / "data" / "clothing_sales_cleaned.csv"
STATS_PATH = ROOT / "data" / "cleaning_stats.json"
LOG_PATH = ROOT / "data" / "cleaning_log.csv"

NUMERIC_COLS = [
    "Selling_Price", "Cost_Price", "Discount_Percentage", "Quantity_Sold",
    "Total_Sales", "Stock_Availability", "Customer_Age", "Purchase_Frequency",
    "Store_Rating", "Return_Rate",
]
MISSING_COLS = ["Selling_Price", "Discount_Percentage", "Stock_Availability",
                "Customer_Age", "Store_Rating"]
CATEGORICAL_COLS = ["Product_Category", "Brand", "Product_Name", "Gender", "Size",
                    "Color", "Season", "Payment_Method", "Customer_Type", "Sales_Category"]

# Thresholds for "flagged extreme" observations. Each one sits inside a large
# empty gap in the data (checked in `extreme_gap_table`), not on an IQR fence.
QTY_TYPICAL_MAX = 9        # quantities are 1-9, then jump to 51-199
PRICE_TYPICAL_MAX = 5000   # typical selling prices stop near 3,840
COST_TYPICAL_MAX = 3000    # typical cost prices stop near 2,850
FREQ_TYPICAL_MAX = 10      # typical purchase frequency stops near 6.6

# Bands used throughout the dashboard
AGE_BINS = [17, 24, 34, 44, 54, 64]
AGE_LABELS = ["18-24", "25-34", "35-44", "45-54", "55-64"]
PRICE_LABELS = ["Low", "Lower-Mid", "Upper-Mid", "High"]
DISCOUNT_BINS = [0, 10, 20, 30, 40, 50]
DISCOUNT_LABELS = ["0-10%", "10-20%", "20-30%", "30-40%", "40-50%"]
STOCK_BINS = [-1, 0, 99, 199, 299, 399, 499]
STOCK_LABELS = ["Out of stock (0)", "1-99", "100-199", "200-299", "300-399", "400-499"]
RETURN_BINS = [0, 10, 20, 30]
RETURN_LABELS = ["Low (<10%)", "Medium (10-20%)", "High (20-30%)"]
FREQ_BINS = [0, 1, 2, 3, np.inf]
FREQ_LABELS = ["0-1", "1-2", "2-3", "3+"]
RATING_BINS = [0, 3, 3.5, 4, 4.5, 5]
RATING_LABELS = ["Below 3", "3.0-3.5", "3.5-4.0", "4.0-4.5", "4.5-5.0"]


def _py(obj):
    """Convert numpy types so the stats can be written as JSON."""
    if isinstance(obj, dict):
        return {str(k): _py(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_py(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if np.isnan(obj) else float(obj)
    return obj


# ---------------------------------------------------------------- audit ----
def audit_invalid(raw):
    """Counts of impossible values in the raw data."""
    return {
        "Selling_Price <= 0": int((raw.Selling_Price <= 0).sum()),
        "Cost_Price <= 0": int((raw.Cost_Price <= 0).sum()),
        "Total_Sales <= 0": int((raw.Total_Sales <= 0).sum()),
        "Purchase_Frequency < 0": int((raw.Purchase_Frequency < 0).sum()),
        "Customer_Age outside 18-64": int(((raw.Customer_Age < 18) | (raw.Customer_Age > 64)).sum()),
        "Store_Rating outside 1-5": int(((raw.Store_Rating < 1) | (raw.Store_Rating > 5)).sum()),
        "Discount_Percentage outside 0-100": int(((raw.Discount_Percentage < 0) | (raw.Discount_Percentage > 100)).sum()),
        "Return_Rate outside 0-100": int(((raw.Return_Rate < 0) | (raw.Return_Rate > 100)).sum()),
        "Stock_Availability < 0": int((raw.Stock_Availability < 0).sum()),
        "Stock_Availability non-integer": int((raw.Stock_Availability.dropna() % 1 != 0).sum()),
        "Quantity_Sold < 1": int((raw.Quantity_Sold < 1).sum()),
    }


def iqr_fences(s):
    s = s.dropna()
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return q1 - 1.5 * iqr, q3 + 1.5 * iqr


def extreme_gap_table(raw):
    """For each variable: largest typical value, smallest flagged value, and how
    many records an IQR rule would flag compared with the gap-based rule."""
    rules = {
        "Quantity_Sold": QTY_TYPICAL_MAX, "Selling_Price": PRICE_TYPICAL_MAX,
        "Cost_Price": COST_TYPICAL_MAX, "Purchase_Frequency": FREQ_TYPICAL_MAX,
    }
    rows = []
    for col, limit in rules.items():
        s = raw[col].dropna()
        lo, hi = iqr_fences(s)
        typical = s[s < limit] if col != "Quantity_Sold" else s[s <= limit]
        flagged = s[s >= limit] if col != "Quantity_Sold" else s[s > limit]
        rows.append({
            "variable": col, "threshold": limit,
            "largest_typical_value": float(typical.max()),
            "smallest_flagged_value": float(flagged.min()),
            "n_flagged_by_gap_rule": int(len(flagged)),
            "iqr_lower_fence": float(lo), "iqr_upper_fence": float(hi),
            "n_flagged_by_iqr_rule": int(((s < lo) | (s > hi)).sum()),
        })
    return pd.DataFrame(rows)


def missingness_tests(raw):
    """Is missingness related to anything we can observe? Chi-square against
    categorical columns and Mann-Whitney against numeric columns."""
    num_probe = ["Quantity_Sold", "Total_Sales", "Return_Rate", "Purchase_Frequency"]
    cat_probe = ["Product_Category", "Brand", "Season", "Gender", "Customer_Type",
                 "Payment_Method", "Size"]
    rows = []
    for col in MISSING_COLS:
        miss = raw[col].isna()
        for c in cat_probe:
            p = stats.chi2_contingency(pd.crosstab(raw[c], miss))[1]
            rows.append({"variable": col, "compared_with": c, "test": "chi-square", "p_value": float(p)})
        for c in num_probe:
            p = stats.mannwhitneyu(raw.loc[miss, c].dropna(), raw.loc[~miss, c].dropna())[1]
            rows.append({"variable": col, "compared_with": c, "test": "Mann-Whitney", "p_value": float(p)})
    out = pd.DataFrame(rows)
    out["p_bonferroni"] = (out.p_value * len(out)).clip(upper=1)
    return out


def imputation_comparison(raw_valid):
    """What would simple imputation do to each variable's distribution?
    `raw_valid` has impossible values already set to NaN."""
    rows = []
    for col in MISSING_COLS:
        s = raw_valid[col]
        observed = s.dropna()
        median = observed.median()
        filled = s.fillna(median)
        # group-based version: median within product category
        grp = s.fillna(raw_valid.groupby("Product_Category")[col].transform("median"))
        rows.append({
            "variable": col,
            "n_missing": int(s.isna().sum()),
            "sd_observed": float(observed.std()),
            "sd_median_filled": float(filled.std()),
            "sd_category_median_filled": float(grp.std()),
            "iqr_observed": float(observed.quantile(.75) - observed.quantile(.25)),
            "iqr_median_filled": float(filled.quantile(.75) - filled.quantile(.25)),
            # share of records sharing the single most common value
            "modal_share_observed_pct": float(observed.round(2).value_counts(normalize=True).iloc[0] * 100),
            "modal_share_filled_pct": float(filled.round(2).value_counts(normalize=True).iloc[0] * 100),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- clean ----
def clean(raw):
    """Return the cleaned analytical dataset (same rows as the raw file)."""
    df = raw.copy()

    # 1. Impossible values -> missing (the rest of the record is kept).
    #    Flags keep a trace of which values were removed.
    invalid_rules = {
        "Selling_Price": df.Selling_Price <= 0,
        "Cost_Price": df.Cost_Price <= 0,
        "Total_Sales": df.Total_Sales <= 0,
        "Purchase_Frequency": df.Purchase_Frequency < 0,
    }
    for col, mask in invalid_rules.items():
        df["Invalid_" + col] = mask
        df.loc[mask, col] = np.nan

    # 2. Missing-value indicators (original missingness only)
    for col in MISSING_COLS:
        df["Missing_" + col] = raw[col].isna()

    # 3. Extreme-observation flags (kept in the data, never deleted)
    df["Flag_Bulk_Quantity"] = df.Quantity_Sold > QTY_TYPICAL_MAX
    df["Flag_High_Price"] = (df.Selling_Price >= PRICE_TYPICAL_MAX) | (df.Cost_Price >= COST_TYPICAL_MAX)
    df["Flag_High_Frequency"] = df.Purchase_Frequency >= FREQ_TYPICAL_MAX
    df["Flag_Extreme"] = df.Flag_Bulk_Quantity | df.Flag_High_Price | df.Flag_High_Frequency

    # 4. Derived bands. Price quartiles are fixed once, on all valid prices,
    #    so that the bands do not move when dashboard filters change.
    price_edges = df.Selling_Price.quantile([0, .25, .5, .75, 1]).to_numpy().copy()
    price_edges[0], price_edges[-1] = 0, np.inf
    df["Age_Group"] = pd.cut(df.Customer_Age, AGE_BINS, labels=AGE_LABELS)
    df["Price_Band"] = pd.cut(df.Selling_Price, price_edges, labels=PRICE_LABELS)
    df["Discount_Band"] = pd.cut(df.Discount_Percentage, DISCOUNT_BINS, labels=DISCOUNT_LABELS, include_lowest=True)
    df["Stock_Band"] = pd.cut(df.Stock_Availability, STOCK_BINS, labels=STOCK_LABELS)
    df["Return_Group"] = pd.cut(df.Return_Rate, RETURN_BINS, labels=RETURN_LABELS, include_lowest=True)
    df["Frequency_Group"] = pd.cut(df.Purchase_Frequency, FREQ_BINS, labels=FREQ_LABELS, include_lowest=True)
    df["Rating_Group"] = pd.cut(df.Store_Rating, RATING_BINS, labels=RATING_LABELS, include_lowest=True)

    # 5. Calculated metrics (estimates, kept apart from the recorded columns)
    net_price = df.Selling_Price * (1 - df.Discount_Percentage / 100)
    df["Calculated_Sales_Value"] = net_price * df.Quantity_Sold
    df["Est_Unit_Margin"] = net_price - df.Cost_Price
    return df, price_edges


def correlation_tables(raw, cleaned):
    cols = NUMERIC_COLS
    typical = cleaned[~cleaned.Flag_Extreme]
    return {
        "raw": raw[cols].corr(),
        "cleaned_all_valid": cleaned[cols].corr(),
        "cleaned_typical": typical[cols].corr(),
    }


def key_pairs(raw, cleaned):
    """Pearson and Spearman for the relationships discussed in the project."""
    pairs = [("Selling_Price", "Quantity_Sold"), ("Cost_Price", "Selling_Price"),
             ("Purchase_Frequency", "Quantity_Sold"), ("Discount_Percentage", "Quantity_Sold"),
             ("Stock_Availability", "Quantity_Sold"), ("Store_Rating", "Quantity_Sold"),
             ("Customer_Age", "Quantity_Sold"), ("Return_Rate", "Total_Sales")]
    sets = {
        "raw": raw,
        "all_valid": cleaned,
        "typical": cleaned[~cleaned.Flag_Extreme],
    }
    rows = []
    for x, y in pairs:
        for name, d in sets.items():
            sub = d[[x, y]].dropna()
            rows.append({
                "x": x, "y": y, "dataset": name, "n": len(sub),
                "pearson": float(sub[x].corr(sub[y])),
                "spearman": float(sub[x].corr(sub[y], method="spearman")),
            })
    return pd.DataFrame(rows)


def consistency_checks(raw, cleaned):
    d = cleaned.dropna(subset=["Selling_Price", "Discount_Percentage", "Total_Sales"])
    gross = d.Selling_Price * d.Quantity_Sold
    net = gross * (1 - d.Discount_Percentage / 100)
    out = {
        "n_checked": len(d),
        "pearson_total_vs_price_x_qty": float(np.corrcoef(d.Total_Sales, gross)[0, 1]),
        "pearson_total_vs_discounted": float(np.corrcoef(d.Total_Sales, net)[0, 1]),
        "share_within_1pct_gross": float((abs(d.Total_Sales - gross) / gross < .01).mean() * 100),
        "share_within_1pct_discounted": float((abs(d.Total_Sales - net) / net < .01).mean() * 100),
        "median_recorded": float(d.Total_Sales.median()),
        "median_calculated": float(net.median()),
    }
    cat = cleaned.groupby("Sales_Category").Total_Sales.agg(["count", "mean", "median", "min", "max"])
    out["sales_category"] = cat.reset_index().to_dict("records")
    # Do the labels at least rank the recorded sales correctly?
    groups = [g.dropna().to_numpy() for _, g in cleaned.groupby("Sales_Category").Total_Sales]
    out["sales_category_kruskal_p"] = float(stats.kruskal(*groups)[1])
    return out


def build_log(raw, cleaned, audit, gaps):
    n_iqr = lambda col: int(gaps.loc[gaps.variable == col, "n_flagged_by_iqr_rule"].iloc[0])
    rows = [
        ("Selling_Price", "5,000 missing", int(raw.Selling_Price.isna().sum()), "Left missing (not imputed)",
         "Missingness is unrelated to every observed variable (see tests); imputing would create a spike at one value and shrink the spread."),
        ("Selling_Price", "Negative values", audit["Selling_Price <= 0"], "Set to missing, flagged in Invalid_Selling_Price",
         "A price cannot be negative. Absolute values or constants would invent data. The rest of the record is kept."),
        ("Selling_Price", "Extreme high values (>= 5,000)", int(cleaned.Selling_Price.ge(PRICE_TYPICAL_MAX).sum()), "Kept, flagged in Flag_High_Price",
         f"Values form a separate group far above the typical range (largest typical value {gaps.loc[gaps.variable == 'Selling_Price', 'largest_typical_value'].iloc[0]:,.0f}). They may be genuine premium items, so they are flagged and not deleted."),
        ("Cost_Price", "Non-positive values", audit["Cost_Price <= 0"], "Set to missing, flagged in Invalid_Cost_Price",
         "A cost cannot be negative."),
        ("Cost_Price", "Extreme high values (>= 3,000)", int(cleaned.Cost_Price.ge(COST_TYPICAL_MAX).sum()), "Kept, flagged in Flag_High_Price",
         "Same reasoning as Selling_Price; the two columns are extreme together."),
        ("Discount_Percentage", "5,000 missing", int(raw.Discount_Percentage.isna().sum()), "Left missing (not imputed)",
         "Discount analysis uses observed discounts only. All observed values lie in the valid 0-50% range."),
        ("Quantity_Sold", "Bulk quantities (51-199 units)", int(cleaned.Flag_Bulk_Quantity.sum()), "Kept, flagged in Flag_Bulk_Quantity",
         "Typical quantity is 1-9. Bulk orders could be real, so they stay in the 'all valid' view and are excluded only in the 'typical' view."),
        ("Total_Sales", "Non-positive values", audit["Total_Sales <= 0"], "Set to missing, flagged in Invalid_Total_Sales",
         "Recorded sales cannot be negative (no refund field is documented)."),
        ("Purchase_Frequency", "Negative values", audit["Purchase_Frequency < 0"], "Set to missing, flagged in Invalid_Purchase_Frequency",
         "A frequency cannot be negative."),
        ("Purchase_Frequency", "High values (>= 10)", int(cleaned.Flag_High_Frequency.sum()), "Kept, flagged in Flag_High_Frequency",
         f"These are exactly the bulk-quantity records; the largest typical value is {gaps.loc[gaps.variable == 'Purchase_Frequency', 'largest_typical_value'].iloc[0]:.1f}."),
        ("Stock_Availability", "5,000 missing; 192 zeros", int(raw.Stock_Availability.isna().sum()), "Missing left as missing; zero kept as 'Out of stock'",
         "Zero stock is a legitimate observation and is not the same as unknown stock."),
        ("Customer_Age", "5,000 missing", int(raw.Customer_Age.isna().sum()), "Left missing (not imputed)",
         "Filling with the median would put about 5% of customers at one age and distort the age distribution."),
        ("Store_Rating", "5,000 missing", int(raw.Store_Rating.isna().sum()), "Left missing (not imputed)",
         "Preserves the original rating distribution; rating charts use observed values only."),
        ("Return_Rate", "No issues found", 0, "No change", "All values lie between 0 and 30%."),
        ("Categorical columns", "Label consistency", 0, "No change",
         "No spelling variants, case differences or stray whitespace were found. Product_Name appears under all five categories, which is noted as a limitation."),
        ("All columns", "Exact duplicates", int(raw.duplicated().sum()), "No change", "No duplicate rows exist."),
    ]
    return pd.DataFrame(rows, columns=["Column", "Issue", "Records", "Treatment", "Justification"])


def run():
    raw = pd.read_csv(RAW_PATH)
    audit = audit_invalid(raw)
    gaps = extreme_gap_table(raw)
    cleaned, price_edges = clean(raw)

    # --- statistics shown in the dashboard and reports (all computed here) ---
    valid_view = cleaned.copy()
    miss_before = raw.isna().sum()
    miss_after = cleaned[NUMERIC_COLS + CATEGORICAL_COLS].isna().sum()
    corr = correlation_tables(raw, cleaned)
    tests = missingness_tests(raw)
    stats_out = {
        "raw_shape": list(raw.shape),
        "clean_shape": list(cleaned.shape),
        "rows_with_any_missing_raw": int(raw.isna().any(axis=1).sum()),
        "rows_with_any_missing_clean_original_cols": int(cleaned[raw.columns].isna().any(axis=1).sum()),
        "exact_duplicates": int(raw.duplicated().sum()),
        "missing_before": miss_before.to_dict(),
        "missing_after": miss_after.to_dict(),
        "invalid_counts": audit,
        "values_set_to_missing": {c: int(cleaned["Invalid_" + c].sum()) for c in invalid_rules_cols()},
        "extreme_counts": {
            "bulk_quantity": int(cleaned.Flag_Bulk_Quantity.sum()),
            "high_price": int(cleaned.Flag_High_Price.sum()),
            "high_frequency": int(cleaned.Flag_High_Frequency.sum()),
            "any_extreme": int(cleaned.Flag_Extreme.sum()),
            "extreme_but_normal_quantity": int((cleaned.Flag_High_Price & ~cleaned.Flag_Bulk_Quantity).sum()),
        },
        "gap_table": gaps.to_dict("records"),
        "price_quartile_edges": [float(x) for x in price_edges[1:4]],
        "skewness_raw": raw[NUMERIC_COLS].skew().to_dict(),
        "skewness_typical": cleaned.loc[~cleaned.Flag_Extreme, NUMERIC_COLS].skew().to_dict(),
        "missingness_tests": {
            "n_tests": int(len(tests)),
            "smallest_p": float(tests.p_value.min()),
            "smallest_p_bonferroni": float(tests.p_bonferroni.min()),
            "n_significant_after_bonferroni": int((tests.p_bonferroni < 0.05).sum()),
            "table": tests.to_dict("records"),
        },
        "imputation_comparison": imputation_comparison(cleaned).to_dict("records"),
        "key_pairs": key_pairs(raw, cleaned).to_dict("records"),
        "corr": {k: v.round(4).to_dict() for k, v in corr.items()},
        "consistency": consistency_checks(raw, cleaned),
        "product_name_category_overlap": int(raw.groupby("Product_Name").Product_Category.nunique().min()),
        "unit_margin_negative_share_typical": float(
            (cleaned.loc[~cleaned.Flag_Extreme, "Est_Unit_Margin"].dropna() < 0).mean() * 100),
    }
    log = build_log(raw, cleaned, audit, gaps)

    cleaned.to_csv(CLEAN_PATH, index=False)
    log.to_csv(LOG_PATH, index=False)
    STATS_PATH.write_text(json.dumps(_py(stats_out), indent=2))
    return raw, cleaned, stats_out


def invalid_rules_cols():
    return ["Selling_Price", "Cost_Price", "Total_Sales", "Purchase_Frequency"]


if __name__ == "__main__":
    raw, cleaned, s = run()
    print(f"Raw shape      : {raw.shape}")
    print(f"Cleaned shape  : {cleaned.shape}")
    print(f"Values set to missing: {s['values_set_to_missing']}")
    print(f"Extreme records: {s['extreme_counts']}")
    print(f"Saved {CLEAN_PATH.name}, {STATS_PATH.name}, {LOG_PATH.name} in data/")
