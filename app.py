"""
Retail Threads: Understanding Clothing Sales and Customer Behaviour
Interactive dashboard (Component 2).  Run with:  streamlit run app.py
"""
import html
import re

import numpy as np
import pandas as pd
import streamlit as st

from utils import charts as ch
from utils.data_utils import (CATEGORY_COLORS, CUSTOMER_COLORS, DATA_DIR, EXTREME_OPTIONS, LABELS, ORDERS,
                              ROOT, apply_filters, coverage_text, default_filters, describe_filters,
                              fmt_big, freeze, group_mean_ci, kruskal_p, load_clean, load_log, load_raw,
                              load_stats, p_text, pair_stats, spread_pct)

st.set_page_config(page_title="Retail Threads", layout="wide", initial_sidebar_state="expanded")

# Light styling only; everything else uses Streamlit's own components.
st.markdown("""
<style>
.block-container {padding-top: 2.2rem; max-width: 1400px;}
h1 {color: #203864; font-size: 1.9rem !important; font-weight: 650; padding-bottom: 0;}
h2, h3 {color: #203864; font-weight: 600;}
[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #D9E0E6; border-radius: 4px; padding: 12px 16px;}
[data-testid="stMetricLabel"] {color: #5C677D;}
[data-testid="stMetricValue"] {color: #203864; font-size: 1.6rem;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color: #D9E0E6 !important; border-radius: 4px !important;}
.insight {border-left: 3px solid #2A7F86; background: #F5F7FA; padding: 8px 12px; margin-top: 6px;
          font-size: 0.86rem; line-height: 1.45; color: #26364A;}
.insight b {color: #203864;}
.note {color: #5C677D; font-size: 0.84rem;}
section[data-testid="stSidebar"] {border-right: 1px solid #D9E0E6;}
</style>
""", unsafe_allow_html=True)

df_full = load_clean()
stats_json = load_stats()
defaults = default_filters(df_full)
N_TOTAL = len(df_full)
PAGES = ["Executive Overview", "Pricing and Sales", "Customer Behaviour", "Inventory and Returns",
         "Data Quality and Methodology"]


# ------------------------------------------------------------ sidebar ----
def init_state():
    for key, value in defaults.items():
        st.session_state.setdefault("f_" + key, value)


def reset_filters():
    for key, value in defaults.items():
        st.session_state["f_" + key] = value


init_state()
with st.sidebar:
    st.markdown("### Retail Threads")
    st.caption("Clothing sales and customer behaviour\n\nAkshat Sodhi, MDS202605")
    page = st.radio("Section", PAGES, key="page", label_visibility="collapsed")
    st.divider()
    st.markdown("**Filters**")
    st.multiselect("Product category", defaults["categories"], key="f_categories")
    st.multiselect("Brand", defaults["brands"], key="f_brands")
    st.multiselect("Season", defaults["seasons"], key="f_seasons")
    st.multiselect("Gender segment", defaults["genders"], key="f_genders")
    st.multiselect("Customer type", defaults["customer_types"], key="f_customer_types")
    lo, hi = defaults["age_range"]
    st.slider("Customer age", lo, hi, key="f_age_range")
    lo, hi = defaults["price_range"]
    st.slider("Selling price", lo, hi, step=50.0, key="f_price_range")
    lo, hi = defaults["discount_range"]
    st.slider("Discount (%)", lo, hi, step=1.0, key="f_discount_range")
    st.radio("Observation set", EXTREME_OPTIONS, key="f_extreme_mode",
             help="Flagged extremes are 500 records with bulk quantities (51-199 units) or very high prices. "
                  "They are valid-looking but far outside the typical range.")
    st.button("Reset filters", on_click=reset_filters, width="stretch")
    st.caption("Range filters only apply once narrowed, so records with a missing age, price or "
               "discount are not dropped by default.")

filters = {key: st.session_state["f_" + key] for key in defaults}
df = apply_filters(freeze(filters))

with st.sidebar:
    st.divider()
    st.metric("Records in selection", f"{len(df):,}", help=f"Out of {N_TOTAL:,} records in the dataset")
    # Passing a function defers building the CSV until the button is clicked
    st.download_button("Download filtered data (CSV)", data=lambda: df.to_csv(index=False).encode("utf-8"),
                       file_name="retail_threads_filtered.csv", mime="text/csv", width="stretch")

st.title("Retail Threads")
st.caption("Understanding clothing sales and customer behaviour. Records are sales lines, not unique customers; "
           "the dataset has no dates, customer IDs or currency.")


# ------------------------------------------------------------ helpers ----
def insight(shows, pattern, limits):
    """Three-part interpretation shown under each main chart."""
    def tidy(text):
        text = re.sub(r"-0\.00(?!\d)", "0.00", text)          # avoid printing "-0.00"
        return html.escape(text[:1].upper() + text[1:])
    st.markdown(
        "<div class='insight'>"
        f"<b>Shows.</b> {tidy(shows)}<br><b>Pattern.</b> {tidy(pattern)}<br>"
        f"<b>Relevance and limits.</b> {tidy(limits)}</div>", unsafe_allow_html=True)


def card(title, subtitle=None):
    box = st.container(border=True)
    box.markdown(f"**{title}**")
    if subtitle:
        box.markdown(f"<span class='note'>{html.escape(subtitle)}</span>", unsafe_allow_html=True)
    return box


def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})


def strength(r):
    """Plain-language label for a correlation coefficient."""
    if pd.isna(r):
        return "cannot be estimated"
    size = abs(r)
    word = "essentially no" if size < 0.05 else "a weak" if size < 0.2 else "a moderate" if size < 0.5 else "a strong"
    direction = "" if size < 0.05 else (" positive" if r > 0 else " negative")
    return f"{word}{direction} linear relationship"


def versions(x, y):
    """Correlations on all valid records and typical records, using the current
    filters except the extreme toggle, so the two can always be compared."""
    all_valid = apply_filters(freeze({**filters, "extreme_mode": EXTREME_OPTIONS[0]}))
    typical = all_valid[~all_valid.Flag_Extreme]
    return pair_stats(all_valid, x, y), pair_stats(typical, x, y), len(all_valid) - len(typical)


def compare_sentence(x, y):
    a, t, n_ext = versions(x, y)
    if n_ext == 0:
        return f"No flagged extremes fall inside this selection (r = {a['pearson']:.2f}, Spearman = {a['spearman']:.2f}, n = {a['n']:,})."
    return (f"On all valid records Pearson r = {a['pearson']:.2f} (Spearman {a['spearman']:.2f}, n = {a['n']:,}); "
            f"without the {n_ext:,} flagged extremes r = {t['pearson']:.2f} (Spearman {t['spearman']:.2f}, n = {t['n']:,}).")


def group_range_text(data, by, value, unit=""):
    res = group_mean_ci(data[[by, value]].dropna(), by, value)
    res = res[res["count"] > 0]
    if res.empty:
        return "No valid values."
    hi, lo = res.loc[res["mean"].idxmax()], res.loc[res["mean"].idxmin()]
    return (f"mean {value.replace('_', ' ').lower()} is highest for {hi[by]} ({hi['mean']:,.2f}{unit}) and lowest for "
            f"{lo[by]} ({lo['mean']:,.2f}{unit}), a gap of {spread_pct(res.set_index(by)['mean']):.1f}% "
            f"({p_text(kruskal_p(data, by, value))}, Kruskal-Wallis)")


def mode_note():
    return ("Flagged extremes are excluded." if filters["extreme_mode"] == EXTREME_OPTIONS[1]
            else "Flagged extremes are included; switch the observation set in the sidebar to remove them.")


def active_filters_line():
    active = describe_filters(filters, defaults)
    pct = len(df) / N_TOTAL
    st.markdown(f"<span class='note'>{len(df):,} of {N_TOTAL:,} records ({pct:.0%}). "
                f"Active filters: {'; '.join(active) if active else 'none'}.</span>", unsafe_allow_html=True)




# =========================================================== page 1 ====
def page_overview():
    st.subheader("Executive Overview")
    active_filters_line()
    sales_valid = df.Total_Sales.notna().sum()
    c = st.columns(5)
    c[0].metric("Recorded sales value", fmt_big(df.Total_Sales.sum()),
                help=f"Sum of Total_Sales over {sales_valid:,} records with a valid (positive) value. Currency is not given.")
    c[1].metric("Units sold", f"{df.Quantity_Sold.sum():,}")
    c[2].metric("Median selling price", f"{df.Selling_Price.median():,.0f}" if df.Selling_Price.notna().any() else "n/a",
                help=coverage_text(df, "Selling_Price"))
    c[3].metric("Average return rate", f"{df.Return_Rate.mean():.1f}%")
    numeric = ["Selling_Price", "Cost_Price", "Discount_Percentage", "Quantity_Sold", "Total_Sales",
               "Stock_Availability", "Customer_Age", "Purchase_Frequency", "Store_Rating", "Return_Rate"]
    complete_n = int(df[numeric].notna().all(axis=1).sum())
    c[4].metric("Records", f"{len(df):,}", help=f"{complete_n:,} of these have all ten numeric fields valid. "
                "Records with one missing or invalid field are still used for every other field.")

    # ---- dynamic key findings ----
    cat = ch.aggregate(df, "Product_Category", "Recorded sales per record (mean)")
    cat_units = df.groupby("Product_Category", observed=True).Quantity_Sold.sum()
    flagged_units = df.loc[df.Flag_Extreme, "Quantity_Sold"].sum()
    brand_mean = df.groupby("Brand", observed=True).Total_Sales.mean()
    lines = [
        f"Records are spread almost evenly across categories ({cat.records.min():,} to {cat.records.max():,}), "
        "so differences between categories are not caused by sample size.",
        f"Mean recorded sales per record differ by only {spread_pct(cat.set_index('Product_Category')['value']):.1f}% between the best and worst "
        f"category ({p_text(kruskal_p(df, 'Product_Category', 'Total_Sales'))}, Kruskal-Wallis). "
        f"Across brands the gap is {spread_pct(brand_mean):.1f}%.",
        f"{cat_units.idxmax()} sells the most units ({cat_units.max():,}), but the largest category is only "
        f"{(cat_units.max() / cat_units.min() - 1) * 100:.1f}% ahead of the smallest.",
    ]
    if flagged_units > 0:
        lines.append(f"{int(df.Flag_Extreme.sum()):,} flagged extreme records are {df.Flag_Extreme.mean():.1%} of rows but "
                     f"{flagged_units / df.Quantity_Sold.sum():.1%} of units sold. They are the main reason raw correlations look strong "
                     "(see Pricing and Sales).")
    box = st.container(border=True)
    box.markdown("**Key findings for this selection**")
    for line in lines:
        box.markdown("- " + line)

    metric = st.selectbox("Metric for the charts below", list(ch.METRICS), index=0, key="ov_metric",
                          help="Sums depend on how many records a group has; per-record means do not.")
    left, right = st.columns(2)
    with left, card("Product category performance", f"{metric}"):
        show(ch.bar_metric(df, "Product_Category", metric), "ov_cat")
        agg = ch.aggregate(df, "Product_Category", metric).set_index("Product_Category")["value"]
        insight("The selected metric for each product category; the highest bar is highlighted.",
                f"{agg.idxmax()} is highest ({agg.max():,.2f}) and {agg.idxmin()} lowest ({agg.min():,.2f}); the gap is {spread_pct(agg):.1f}%.",
                f"Bars start at zero. Total_Sales is missing or invalid for {len(df) - sales_valid:,} records. " + mode_note())
    with right, card("Category by season", f"{metric}; cell labels show the value"):
        show(ch.heatmap_category_season(df, metric), "ov_heat")
        col, how = ch.METRICS[metric]
        pv = df.pivot_table(index="Product_Category", columns="Season", values=col,
                            aggfunc="count" if how == "size" else how, observed=True)
        if pv.size:
            r_, c_ = np.unravel_index(np.nanargmax(pv.values), pv.shape)
            r2, c2 = np.unravel_index(np.nanargmin(pv.values), pv.shape)
            pat = (f"Highest cell: {pv.index[r_]} in {pv.columns[c_]} ({pv.values[r_, c_]:,.2f}); lowest: {pv.index[r2]} in "
                   f"{pv.columns[c2]} ({pv.values[r2, c2]:,.2f}). Spread between cells is {spread_pct(pd.Series(pv.values.ravel())):.1f}%.")
        else:
            pat = "No cells to compare."
        insight("The metric for every category and season combination.", pat,
                "Season is a label on the product, not a purchase date. A near-uniform heatmap means season does not separate categories here.")
    with card("Brand performance", f"{metric}, brands ranked"):
        show(ch.bar_metric(df, "Brand", metric), "ov_brand")
        bagg = ch.aggregate(df, "Brand", metric).set_index("Brand")["value"]
        insight("The selected metric for each of the 20 brands.",
                f"{bagg.idxmax()} ranks first ({bagg.max():,.2f}) and {bagg.idxmin()} last ({bagg.min():,.2f}). Gap: {spread_pct(bagg):.1f}%. "
                f"Per-record sales: {group_range_text(df, 'Brand', 'Total_Sales')}.",
                "With sums, a brand ranks higher partly because it has more records; compare the per-record means before calling a brand stronger.")


# =========================================================== page 2 ====
def page_pricing():
    st.subheader("Pricing and Sales Analysis")
    active_filters_line()
    edges = stats_json["price_quartile_edges"]
    st.markdown(f"<span class='note'>Observation set: {filters['extreme_mode']}. Selling-price bands use fixed quartile edges "
                f"({edges[0]:,.0f}, {edges[1]:,.0f}, {edges[2]:,.0f}) computed once on the full cleaned dataset. "
                "The correlation chart at the bottom always compares both sets.</span>", unsafe_allow_html=True)
    n_price = df.Selling_Price.notna().sum()

    l, r = st.columns(2)
    with l, card("Selling-price distribution", "Valid positive prices only"):
        log_y = st.checkbox("Log scale for counts", value=filters["extreme_mode"] == EXTREME_OPTIONS[0], key="pr_log")
        show(ch.histogram(df, "Selling_Price", nbins=80, log_y=log_y), "pr_hist")
        p = df.Selling_Price.dropna()
        n_hi = int((p >= 5000).sum())
        insight("How selling prices are spread across records.",
                f"Median {p.median():,.0f}, middle half {p.quantile(.25):,.0f} to {p.quantile(.75):,.0f}. "
                + (f"{n_hi:,} prices of 5,000 or more form a separate group far above the main body (easiest to see on the log scale)."
                   if n_hi else "No prices above 5,000 are included, so the shape is a single symmetric bell around the median."),
                f"{coverage_text(df, 'Selling_Price')} Missing and negative prices are excluded, not filled.")
    with r, card("Quantity sold across selling-price quartiles", "Box = middle 50%, gold line = median, dashed line = mean"):
        show(ch.box_by_group(df, "Price_Band", "Quantity_Sold"), "pr_box")
        g = df.groupby("Price_Band", observed=True).Quantity_Sold
        med, mean = g.median(), g.mean()
        med_txt = (f"The median is {med.iloc[0]:g} units in every band" if med.nunique() == 1
                   else f"Medians range from {med.min():g} to {med.max():g}")
        insight("Distribution of units sold per record within each price quartile.",
                f"{med_txt}; the means range from {mean.min():.2f} to {mean.max():.2f}. "
                + ("A mean above the median in one band points to a few very large orders." if mean.max() - mean.min() > 0.5
                   else "Mean and median agree, so no band is pulled by unusually large orders."),
                "Outlier points are hidden for readability but still enter the means. " + mode_note())

    l, r = st.columns(2)
    with l, card("Selling price versus quantity sold", "Sample drawn for display; statistics use every eligible record"):
        facet = st.selectbox("Split into panels by", [None, "Product_Category", "Season", "Customer_Type"],
                             format_func=lambda v: "No split" if v is None else LABELS.get(v, v.replace("_", " ")), key="pr_facet")
        show(ch.scatter(df, "Selling_Price", "Quantity_Sold", facet=facet), "pr_scatter")
        insight("Each point is a record; the navy line is the mean quantity within 20 price bins.",
                compare_sentence("Selling_Price", "Quantity_Sold"),
                f"Showing at most 6,000 points (seed 42). Correlation does not imply causation. {mode_note()}")
    with r, card("Discount percentage versus quantity sold", "Mean units per record with 95% interval"):
        show(ch.mean_ci_bar(df, "Discount_Band", "Quantity_Sold"), "pr_disc")
        d = pair_stats(df, "Discount_Percentage", "Quantity_Sold")
        insight("Mean units sold per record for each discount band.",
                f"{group_range_text(df, 'Discount_Band', 'Quantity_Sold')}. Pearson r = {d['pearson']:.3f}, Spearman = {d['spearman']:.3f} "
                f"(n = {d['n']:,}), {strength(d['pearson'])}.",
                f"Only the {df.Discount_Percentage.notna().sum():,} records with an observed discount are used. "
                + ("Deeper discounts are not associated with larger quantities here." if abs(d["pearson"]) < 0.05
                   else "There is some association, but it does not show that discounts caused the change."))

    l, r = st.columns(2)
    with l, card("Selling price versus cost price", "Dotted line: selling price equals cost price"):
        show(ch.scatter(df, "Cost_Price", "Selling_Price", ref_line=True), "pr_cost")
        both = df[["Selling_Price", "Cost_Price"]].dropna()
        below = (both.Selling_Price < both.Cost_Price).mean() * 100 if len(both) else np.nan
        a_, t_, n_ext_ = versions("Cost_Price", "Selling_Price")
        driven = n_ext_ > 0 and abs(a_["pearson"] - t_["pearson"]) > 0.2
        insight("Cost price (x) against selling price (y) for each record.",
                f"{compare_sentence('Cost_Price', 'Selling_Price')} {below:.1f}% of records sell below cost price before any discount.",
                ("The raw correlation comes from the flagged records, where both columns are large together; among typical records cost and "
                 "selling price are unrelated, which a real retailer would not see. " if driven else
                 "Among typical records cost and selling price show little relationship, which is unusual for real retail data. ")
                + "Selling price is before discount.")
    with r, card("Selling price by product category", "Box plots, same price scale"):
        show(ch.box_by_group(df, "Product_Category", "Selling_Price", colors=CATEGORY_COLORS), "pr_catbox")
        meds = df.groupby("Product_Category", observed=True).Selling_Price.median()
        insight("Distribution of selling price within each category.",
                f"Median price runs from {meds.min():,.0f} ({meds.idxmin()}) to {meds.max():,.0f} ({meds.idxmax()}), a {spread_pct(meds):.1f}% gap; "
                f"{p_text(kruskal_p(df, 'Product_Category', 'Selling_Price'))} (Kruskal-Wallis).",
                ("Categories are priced alike, so price does not distinguish them. " if spread_pct(meds) < 5 else "Median prices differ across categories. ")
                + mode_note())

    with card("All valid records versus typical records", "Pearson correlation on the current filters, both observation sets"):
        pairs = [("Selling_Price", "Quantity_Sold"), ("Cost_Price", "Selling_Price"), ("Purchase_Frequency", "Quantity_Sold"),
                 ("Discount_Percentage", "Quantity_Sold"), ("Store_Rating", "Quantity_Sold")]
        rows = []
        for x, y in pairs:
            a, t, _ = versions(x, y)
            name = f"{ch.SHORT[x]} vs {ch.SHORT[y]}"
            rows.append({"pair": name, "set": "All valid records", **a})
            rows.append({"pair": name, "set": "Typical records", **t})
        comp = pd.DataFrame(rows)
        chart, table = st.columns([3, 2])
        with chart:
            show(ch.correlation_comparison(comp), "pr_corr")
        with table:
            tbl = comp.pivot(index="pair", columns="set", values=["pearson", "spearman", "n"])
            tbl.columns = [f"{b} {a}" for a, b in tbl.columns]
            st.dataframe(tbl.round(3), width="stretch")
        a, t, n_ext = versions("Selling_Price", "Quantity_Sold")
        insight("Pearson r for the same pairs with and without the flagged extreme records.",
                f"Selling price vs quantity: r = {a['pearson']:.2f} on all valid records and {t['pearson']:.2f} on typical ones "
                f"({n_ext:,} extremes removed). Rank-based Spearman is {a['spearman']:.2f} and {t['spearman']:.2f}.",
                "Pearson is sensitive to a few huge values; Spearman is not. The gap between them, and the collapse after removal, "
                "show the relationship comes from a small group of extreme records and not from typical sales.")


# =========================================================== page 3 ====
BEHAVIOUR = {"Units per record": "Quantity_Sold", "Purchase frequency": "Purchase_Frequency",
             "Recorded sales per record": "Total_Sales"}


def page_customers():
    st.subheader("Customer Behaviour")
    active_filters_line()
    st.markdown(f"<span class='note'>Observation set: {filters['extreme_mode']}. Records are sales lines; unique customers cannot be counted.</span>",
                unsafe_allow_html=True)
    label = st.selectbox("Behaviour measure for the group comparisons", list(BEHAVIOUR), key="cu_metric")
    value = BEHAVIOUR[label]

    l, r = st.columns(2)
    with l, card("Customer age distribution", "Observed ages only"):
        show(ch.histogram(df, "Customer_Age", nbins=47), "cu_age")
        ages = df.Customer_Age.dropna()
        insight("Number of records at each customer age.",
                f"Ages run from {ages.min():.0f} to {ages.max():.0f} with median {ages.median():.0f}. The busiest age has "
                f"{ages.value_counts().max() / ages.value_counts().mean():.2f} times the average count per age"
                + (", so there is no concentration at a single age." if ages.value_counts().max() / ages.value_counts().mean() < 1.3 else ", so some ages stand out."),
                f"{coverage_text(df, 'Customer_Age')} Missing ages were not imputed, which would create an artificial spike at the median.")
    with r, card(f"{label} by customer age group", "Mean with 95% interval"):
        show(ch.mean_ci_bar(df, "Age_Group", value), "cu_agegroup")
        insight(f"Mean {label.lower()} in five age groups.", group_range_text(df, "Age_Group", value) + ".",
                f"Age groups come from {df.Age_Group.notna().sum():,} records with a valid age. " + mode_note())

    l, r = st.columns(2)
    with l, card(f"{label}: new versus returning customers", "Mean with 95% interval"):
        show(ch.mean_ci_bar(df, "Customer_Type", value, colors=CUSTOMER_COLORS), "cu_type")
        insight("Mean of the selected measure for new and returning customers.",
                group_range_text(df, "Customer_Type", value) + ".",
                "Customer type is a label on each record; purchase history per customer is not available. " + mode_note())
    with r, card("Payment method distribution", "Share of records"):
        show(ch.bar_metric(df, "Payment_Method", "Records (count)"), "cu_pay")
        shares = df.Payment_Method.value_counts(normalize=True) * 100
        insight("Number of records recorded under each payment method.",
                f"{shares.idxmax()} is most common ({shares.max():.1f}%) and {shares.idxmin()} least ({shares.min():.1f}%).",
                ("The methods are used almost equally, so payment method does not separate customers here." if shares.max() - shares.min() < 3
                 else "Usage differs across methods in this selection."))

    l, r = st.columns(2)
    with l, card(f"{label} by payment method", "Mean with 95% interval"):
        show(ch.mean_ci_bar(df, "Payment_Method", value), "cu_paymean")
        insight("Mean of the selected measure for each payment method.", group_range_text(df, "Payment_Method", value) + ".",
                "Differences of this size are within sampling noise unless the p-value is small. " + mode_note())
    with r, card("Purchase frequency versus quantity sold", "Sample drawn for display; statistics use every eligible record"):
        show(ch.scatter(df, "Purchase_Frequency", "Quantity_Sold"), "cu_freq")
        a, t, n_ext = versions("Purchase_Frequency", "Quantity_Sold")
        insight("Each point is a record; the navy line is the mean quantity within 20 frequency bins.",
                compare_sentence("Purchase_Frequency", "Quantity_Sold"),
                (f"The strong raw relationship from Component 1 depends on the {n_ext:,} flagged records, which have both high frequency and high quantity. "
                 if n_ext and abs(a["pearson"] - t["pearson"]) > 0.2 else "")
                + f"Purchase_Frequency is missing or invalid for {df.Purchase_Frequency.isna().sum():,} records in this selection.")


# =========================================================== page 4 ====
def page_inventory():
    st.subheader("Inventory and Returns")
    active_filters_line()
    st.markdown(f"<span class='note'>Observation set: {filters['extreme_mode']}. Zero stock is kept as its own band and is not treated as missing.</span>",
                unsafe_allow_html=True)
    l, r = st.columns(2)
    with l, card("Stock availability versus quantity sold", "Mean units per record by stock band"):
        show(ch.mean_ci_bar(df, "Stock_Band", "Quantity_Sold"), "iv_stock")
        s = pair_stats(df, "Stock_Availability", "Quantity_Sold")
        oos = df[df.Stock_Band == "Out of stock (0)"]
        insight("Mean units sold per record at each stock level.",
                f"{group_range_text(df, 'Stock_Band', 'Quantity_Sold')}. Pearson r = {s['pearson']:.3f}, Spearman = {s['spearman']:.3f} (n = {s['n']:,}).",
                f"{len(oos):,} records show zero stock and still record sales, so stock here is not a limit on units sold. "
                "Stock may be measured at a different time from the sale. " + mode_note())
    with r, card("Return rate by product category", "Mean return rate with 95% interval"):
        show(ch.mean_ci_bar(df, "Product_Category", "Return_Rate", colors=CATEGORY_COLORS), "iv_return")
        rr = df.groupby("Product_Category", observed=True).Return_Rate.mean()
        insight("Average return rate (%) for each category.", group_range_text(df, "Product_Category", "Return_Rate", "%") + ".",
                f"Category means lie between {rr.min():.1f}% and {rr.max():.1f}%, while the field itself spans 0 to 30%. "
                + ("No category stands out." if spread_pct(rr) < 5 else "Some categories return more than others."))

    l, r = st.columns(2)
    with l, card("Store rating versus purchase behaviour", "Mean units per record by rating group"):
        measure = st.selectbox("Measure", list(BEHAVIOUR), key="iv_measure")
        show(ch.mean_ci_bar(df, "Rating_Group", BEHAVIOUR[measure]), "iv_rating")
        below = df[df.Rating_Group == "Below 3"]
        cmp_txt = ""
        if len(below):
            cmp_txt = (f" The 'Below 3' group has only {len(below):,} records and {below.Flag_Extreme.mean():.0%} of them are flagged extremes; "
                       "no rating under 3 occurs among typical records.")
        a, t, _ = versions("Store_Rating", BEHAVIOUR[measure])
        insight(f"Mean {measure.lower()} for each store-rating group.",
                f"Pearson r with the raw rating: {a['pearson']:.2f} on all valid records, {t['pearson']:.2f} on typical ones.{cmp_txt}",
                f"{coverage_text(df, 'Store_Rating')} Rating is a store attribute, not a rating of the product bought.")
    with r, card("Brand and category segments", "Mean return rate against mean recorded sales per record; bubble size = records"):
        fig, seg = ch.segment_bubbles(df)
        show(fig, "iv_seg")
        if len(seg):
            mr, ms = seg.returns.median(), seg.sales.median()
            both = seg[(seg.returns > mr) & (seg.sales > ms)].copy()
            both["score"] = (seg.returns.rank(pct=True) + seg.sales.rank(pct=True)).loc[both.index]
            top = both.sort_values("score", ascending=False).head(3)
            names = "; ".join(f"{b} {c}" for b, c in zip(top.Brand, top.Product_Category)) or "none"
            insight("Each bubble is one brand within one category.",
                    f"{len(both)} of {len(seg)} segments sit above the median on both measures. Highest combined rank: {names}. "
                    f"Segment sales range {seg.sales.min():,.0f} to {seg.sales.max():,.0f}; returns {seg.returns.min():.1f}% to {seg.returns.max():.1f}%.",
                    "Segment means rest on a few hundred records each, so small gaps are noise. Treat the upper-right quadrant as a watch list, not a verdict.")
    with st.expander("Segment table (brand x category)"):
        if len(seg):
            st.dataframe(seg.sort_values("sales", ascending=False).rename(columns={
                "records": "Records", "units": "Units", "sales": "Mean recorded sales", "returns": "Mean return rate (%)"}).round(2),
                width="stretch", hide_index=True)


# =========================================================== page 5 ====
def page_quality():
    st.subheader("Data Quality and Methodology")
    st.markdown("<span class='note'>This page describes the whole dataset. Sidebar filters do not apply here.</span>", unsafe_allow_html=True)
    s = stats_json
    raw = load_raw()
    c = st.columns(5)
    c[0].metric("Raw shape", f"{s['raw_shape'][0]:,} x {s['raw_shape'][1]}")
    c[1].metric("Cleaned shape", f"{s['clean_shape'][0]:,} x {s['clean_shape'][1]}", help="Same rows; extra columns are flags, bands and calculated metrics.")
    c[2].metric("Rows with a missing value", f"{s['rows_with_any_missing_raw']:,}", help="In the raw file.")
    c[3].metric("Impossible values set to missing", f"{sum(s['values_set_to_missing'].values()):,}")
    c[4].metric("Flagged extreme records", f"{s['extreme_counts']['any_extreme']:,}", help="Kept in the data, excluded only in the 'typical' view.")

    with st.container(border=True):
        st.markdown("**Methodology in brief**")
        mt = s["missingness_tests"]
        st.markdown(
            f"1. **Audit first.** Missing values were tested against every category and four numeric fields ({mt['n_tests']} tests). "
            f"The smallest p-value was {mt['smallest_p']:.3f}, which is not significant after Bonferroni correction "
            f"({mt['n_significant_after_bonferroni']} significant), so missingness looks random.\n"
            "2. **Missing values are left missing.** Median or group imputation would put about 5% of records on one value and shrink the spread "
            "(table below). Charts use the records that have a value and report coverage.\n"
            "3. **Impossible values** (negative prices, costs, sales and frequencies) become missing; the rest of the record is kept.\n"
            f"4. **Extreme observations are flagged, not deleted.** {s['extreme_counts']['bulk_quantity']} bulk-quantity records and "
            f"{s['extreme_counts']['extreme_but_normal_quantity']} high-price records sit in clear gaps in the data. The sidebar switches between all valid and typical records.\n"
            "5. **Recorded and calculated sales stay separate.** Total_Sales is never overwritten.")

    st.markdown("#### Missing and invalid values")
    l, r = st.columns([3, 2])
    with l, card("Missing values before and after preparation", "After cleaning = original missing + impossible values set to missing"):
        cols = ["Selling_Price", "Cost_Price", "Discount_Percentage", "Total_Sales", "Stock_Availability",
                "Customer_Age", "Purchase_Frequency", "Store_Rating"]
        show(ch.missing_before_after(s["missing_before"], s["missing_after"], cols), "dq_missing")
    with r, card("Invalid observations detected"):
        inv = pd.DataFrame({"Check": list(s["invalid_counts"]), "Records": list(s["invalid_counts"].values())})
        st.dataframe(inv, width="stretch", hide_index=True, height=340)

    st.markdown("#### Cleaning decisions")
    st.dataframe(load_log(), width="stretch", hide_index=True)

    st.markdown("#### Distributions before and after")
    mode = st.radio("Comparison", ["Raw versus cleaned (impossible values removed)", "Observed versus median-imputed (approach not used)"],
                    horizontal=True, key="dq_mode")
    clean = load_clean()
    if mode.startswith("Raw"):
        var = st.selectbox("Variable", ["Selling_Price", "Cost_Price", "Total_Sales", "Purchase_Frequency"], key="dq_var1")
        window = {"Selling_Price": [-700, 4000], "Cost_Price": [-800, 3000], "Total_Sales": [-40000, 140000],
                  "Purchase_Frequency": [-2.5, 7]}[var]
        fig = ch.distribution_compare({"Raw": raw[var], "Cleaned": clean[var]}, LABELS.get(var, var), xrange=window)
        note = (f"Negative values disappear from the left tail. The x-axis is cropped to {window[0]:,} to {window[1]:,} so the main body is readable; "
                f"values beyond it are flagged extremes. Skewness falls from {s['skewness_raw'][var]:.2f} (raw) to {s['skewness_typical'][var]:.2f} (typical records).")
    else:
        var = st.selectbox("Variable", ["Selling_Price", "Discount_Percentage", "Stock_Availability", "Customer_Age", "Store_Rating"], key="dq_var2")
        filled = clean[var].fillna(clean[var].median())
        window = [0, 4000] if var == "Selling_Price" else None
        fig = ch.distribution_compare({"Observed": clean[var], "Median-imputed": filled}, LABELS.get(var, var), xrange=window)
        row = next(r_ for r_ in s["imputation_comparison"] if r_["variable"] == var)
        note = (f"Median imputation gives {row['modal_share_filled_pct']:.1f}% of records the same value (observed: {row['modal_share_observed_pct']:.2f}%) "
                f"and reduces the standard deviation from {row['sd_observed']:,.2f} to {row['sd_median_filled']:,.2f}. "
                "Imputing within product category gives the same result because categories do not differ.")
    with st.container(border=True):
        show(fig, "dq_dist")
        insight("Two versions of the same variable drawn as densities.", note,
                "Cleaning removes only impossible values, so the main shape is unchanged. Imputation would add a spike that does not exist in the data.")

    st.markdown("#### Correlations before and after cleaning")
    right_choice = st.radio("Right-hand heatmap", ["Cleaned, all valid records", "Cleaned, typical records"], horizontal=True, key="dq_corr")
    key = "cleaned_all_valid" if right_choice.startswith("Cleaned, all") else "cleaned_typical"
    l, r = st.columns(2)
    with l, st.container(border=True):
        show(ch.corr_heatmap(pd.DataFrame(s["corr"]["raw"]), "Raw file (pairwise complete)"), "dq_c1")
    with r, st.container(border=True):
        show(ch.corr_heatmap(pd.DataFrame(s["corr"][key]), right_choice), "dq_c2")
    kp = pd.DataFrame(s["key_pairs"])
    kp["pair"] = kp.x.map(ch.SHORT) + " vs " + kp.y.map(ch.SHORT)
    tbl = kp.pivot(index="pair", columns="dataset", values=["pearson", "spearman", "n"])
    tbl = tbl.reindex(columns=pd.MultiIndex.from_product([["pearson", "spearman", "n"], ["raw", "all_valid", "typical"]]))
    tbl.columns = [f"{a.title()} - {b.replace('_', ' ')}" for a, b in tbl.columns]
    st.dataframe(tbl.round(3), width="stretch")
    sp = kp[(kp.x == "Selling_Price") & (kp.y == "Quantity_Sold")].set_index("dataset")
    insight("Raw correlations compared with the cleaned dataset, with and without flagged extremes.",
            f"Selling price vs quantity falls from r = {sp.loc['raw', 'pearson']:.2f} (raw) to {sp.loc['typical', 'pearson']:.3f} on typical records; "
            f"Spearman is {sp.loc['raw', 'spearman']:.3f} even in the raw file. Cleaning negatives alone changes almost nothing "
            f"({sp.loc['all_valid', 'pearson']:.2f}); removing the extremes does.",
            "A large Pearson with a near-zero Spearman means a few extreme records drive the relationship. All strong raw correlations behave this way.")

    st.markdown("#### Internal consistency of the sales columns")
    cs = s["consistency"]
    c = st.columns(4)
    c[0].metric("Recorded vs price x quantity", f"r = {cs['pearson_total_vs_price_x_qty']:.3f}", help=f"{cs['n_checked']:,} records with all inputs valid")
    c[1].metric("Recorded vs discounted calculation", f"r = {cs['pearson_total_vs_discounted']:.3f}")
    c[2].metric("Within 1% of calculated", f"{cs['share_within_1pct_discounted']:.2f}%")
    c[3].metric("Unit margin below zero", f"{s['unit_margin_negative_share_typical']:.0f}%", help="Typical records: selling price after discount minus cost price.")
    l, r = st.columns(2)
    with l, card("Recorded versus calculated sales value", "Calculated = selling price x quantity x (1 - discount/100); estimate only"):
        sample = clean[["Total_Sales", "Calculated_Sales_Value", "Flag_Extreme"]].dropna()
        sample = sample[~sample.Flag_Extreme]
        fig = ch.scatter(sample.assign(Flag_Extreme=False), "Calculated_Sales_Value", "Total_Sales", trend=True)
        show(fig, "dq_consistency")
    with r, card("Sales_Category labels against recorded sales"):
        sc = pd.DataFrame(cs["sales_category"]).rename(columns={"Sales_Category": "Label", "count": "Records", "mean": "Mean", "median": "Median", "min": "Min", "max": "Max"})
        st.dataframe(sc.round(0), width="stretch", hide_index=True)
        st.markdown(f"<span class='note'>If the labels followed recorded sales, High would sit well above Low. The group medians are almost identical "
                    f"(Kruskal-Wallis p = {cs['sales_category_kruskal_p']:.2f}).</span>", unsafe_allow_html=True)
    insight("Recorded Total_Sales plotted against sales calculated from price, quantity and discount (typical records).",
            f"There is no relationship (r = {cs['pearson_total_vs_discounted']:.3f}). Median recorded value is {cs['median_recorded']:,.0f}, "
            f"median calculated value {cs['median_calculated']:,.0f}, and only {cs['share_within_1pct_discounted']:.2f}% of records agree within 1%.",
            "Total_Sales and Sales_Category do not follow any documented accounting rule, so dashboard sales figures are labelled 'recorded', "
            "and calculated values are shown only as estimates.")

    st.markdown("#### Known limitations")
    st.markdown(
        "- The data look synthetic: almost every variable is uniform or normal and independent of the others, categories are perfectly balanced, "
        f"and Product_Name appears under all five categories (for example Saree under Athleisure).\n"
        "- No date, customer ID, transaction ID or currency exists, so there are no trends, unique-customer counts or currency units.\n"
        "- Total_Sales cannot be reproduced from price, quantity and discount; it is used only as a recorded field.\n"
        "- The 500 flagged records may be injected or genuine bulk sales; the data cannot say which. They are therefore kept and flagged.\n"
        "- Missingness tests rule out simple dependence on observed fields, not every possible mechanism.\n"
        "- Findings describe association only and are not causal.")

    st.markdown("#### Downloads")
    d = st.columns(3)
    d[0].download_button("Cleaned dataset (CSV)", data=lambda: (DATA_DIR / "clothing_sales_cleaned.csv").read_bytes(),
                         file_name="clothing_sales_cleaned.csv", mime="text/csv", width="stretch")
    d[1].download_button("Cleaning log (CSV)", data=lambda: (DATA_DIR / "cleaning_log.csv").read_bytes(),
                         file_name="cleaning_log.csv", mime="text/csv", width="stretch")
    report = ROOT / "reports" / "data_cleaning_report.md"
    if report.exists():
        d[2].download_button("Data cleaning report (Markdown)", data=lambda: report.read_bytes(),
                             file_name="data_cleaning_report.md", mime="text/markdown", width="stretch")


if df.empty and page != "Data Quality and Methodology":
    # The methodology page describes the whole dataset, so it still works with no matching records
    st.warning("No records match the current filters. Widen a filter or press Reset filters.")
    st.stop()

{"Executive Overview": page_overview, "Pricing and Sales": page_pricing, "Customer Behaviour": page_customers,
 "Inventory and Returns": page_inventory, "Data Quality and Methodology": page_quality}[page]()
