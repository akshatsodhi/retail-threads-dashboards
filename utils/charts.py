"""Plotly figure builders. Each function takes an already-filtered DataFrame
and returns a figure, so the app only decides which chart goes where."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils.data_utils import (BAND_COLORS, CATEGORY_COLORS, GOLD, GRID, LABELS, NAVY, ORDERS,
                              SLATE, TEAL, TERRACOTTA, TEXT, group_mean_ci, sample_for_plot)

CHART_HEIGHT = 380
FONT = "Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif"

# Diverging scale with a neutral midpoint at zero (colours from Component 1)
DIVERGING = [[0.0, TERRACOTTA], [0.5, "#F5F5F2"], [0.75, TEAL], [1.0, NAVY]]
SEQUENTIAL = [[0.0, "#EAF2F3"], [0.5, TEAL], [1.0, NAVY]]

METRICS = {
    "Recorded sales value (sum)": ("Total_Sales", "sum"),
    "Units sold (sum)": ("Quantity_Sold", "sum"),
    "Records (count)": ("Quantity_Sold", "size"),
    "Recorded sales per record (mean)": ("Total_Sales", "mean"),
    "Units per record (mean)": ("Quantity_Sold", "mean"),
}


def style(fig, title=None, height=CHART_HEIGHT, legend=True):
    """One place for fonts, grid and margins so every chart looks the same."""
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=NAVY)) if title else None,
        height=height, paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family=FONT, size=12, color=TEXT),
        margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        showlegend=legend, legend=dict(orientation="h", y=-0.2, x=0, title=None),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID, title_font_size=12)
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID, title_font_size=12)
    return fig


def empty_figure(message="No data for the current selection", height=CHART_HEIGHT):
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=14, color=SLATE))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, height=height, legend=False)


# ---------------------------------------------------------- aggregation ----
def aggregate(df, by, metric):
    col, how = METRICS[metric]
    g = df.groupby(by, observed=True)
    out = pd.DataFrame({
        "value": g[col].agg(how),
        "records": g.size(),
        "units": g["Quantity_Sold"].sum(),
    }).reset_index()
    return out


def bar_metric(df, by, metric, horizontal=False, height=CHART_HEIGHT, title=None):
    """Bar chart of one metric by a categorical column. The largest bar is
    highlighted in gold, as in the Component 1 category chart."""
    if df.empty:
        return empty_figure(height=height)
    data = aggregate(df, by, metric)
    if by == "Brand":                      # brands have no natural order, so rank them
        data = data.sort_values("value", ascending=horizontal)
    colors = [GOLD if v == data.value.max() else TEAL for v in data.value]
    axis_title = metric
    hover = ("<b>%{customdata[0]}</b><br>" + metric + ": %{customdata[1]:,.2f}"
             "<br>Records: %{customdata[2]:,}<br>Units sold: %{customdata[3]:,}<extra></extra>")
    cd = np.column_stack([data[by].astype(str), data.value, data.records, data.units])
    if horizontal:
        fig = go.Figure(go.Bar(y=data[by].astype(str), x=data.value, orientation="h",
                               marker_color=colors, customdata=cd, hovertemplate=hover))
        fig.update_xaxes(title=axis_title, tickformat="~s")
        fig.update_yaxes(title=None, type="category")
    else:
        fig = go.Figure(go.Bar(x=data[by].astype(str), y=data.value, marker_color=colors,
                               customdata=cd, hovertemplate=hover))
        fig.update_yaxes(title=axis_title, tickformat="~s")
        fig.update_xaxes(title=LABELS.get(by, by.replace("_", " ")))
    return style(fig, title=title, height=height, legend=False)


def heatmap_category_season(df, metric, height=CHART_HEIGHT):
    if df.empty:
        return empty_figure(height=height)
    col, how = METRICS[metric]
    pivot = df.pivot_table(index="Product_Category", columns="Season", values=col,
                           aggfunc=how if how != "size" else "count", observed=True)
    pivot = pivot.reindex(index=ORDERS["Product_Category"], columns=ORDERS["Season"])
    counts = df.pivot_table(index="Product_Category", columns="Season", values="Quantity_Sold",
                            aggfunc="count", observed=True).reindex_like(pivot)
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=pivot.columns, y=pivot.index, colorscale=SEQUENTIAL,
        text=pivot.map(lambda v: f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.2f}").values,
        texttemplate="%{text}", customdata=counts.values,
        hovertemplate="%{y} / %{x}<br>" + metric + ": %{z:,.2f}<br>Records: %{customdata:,}<extra></extra>",
        colorbar=dict(title=None, thickness=12, tickformat="~s")))
    fig.update_yaxes(autorange="reversed")
    return style(fig, height=height, legend=False)


# ----------------------------------------------------- distributions ----
def histogram(df, col, nbins=50, height=CHART_HEIGHT, log_y=False, color=TEAL):
    data = df[col].dropna()
    if data.empty:
        return empty_figure(height=height)
    fig = go.Figure(go.Histogram(x=data, nbinsx=nbins, marker_color=color,
                                 marker_line=dict(color="white", width=0.5),
                                 hovertemplate=LABELS.get(col, col) + ": %{x}<br>Records: %{y:,}<extra></extra>"))
    med = data.median()
    fig.add_vline(x=med, line=dict(color=GOLD, width=2, dash="dash"),
                  annotation_text=f"Median {med:,.1f}", annotation_position="top right",
                  annotation_font=dict(color=GOLD, size=11))
    fig.update_xaxes(title=LABELS.get(col, col))
    fig.update_yaxes(title="Number of records", type="log" if log_y else "linear")
    return style(fig, height=height, legend=False)


def box_by_group(df, group, value, height=CHART_HEIGHT, colors=None, show_n=True):
    """Box plot per group with the mean marked. Outlier points are hidden for
    readability; the mean marker still reflects them."""
    data = df[[group, value]].dropna()
    if data.empty:
        return empty_figure(height=height)
    cats = [c for c in (ORDERS.get(group) or sorted(data[group].astype(str).unique())) if c in set(data[group].astype(str))]
    fig = go.Figure()
    medians = []
    for i, c in enumerate(cats):
        sub = data.loc[data[group].astype(str) == c, value]
        color = (colors or {}).get(c) or BAND_COLORS[i % 4]
        fig.add_trace(go.Box(y=sub, name=f"{c}<br>n={len(sub):,}" if show_n else c, boxpoints=False, boxmean=True,
                             marker_color=color, line=dict(color=color), fillcolor=color,
                             hovertemplate="Median %{median}<br>Q1 %{q1}  Q3 %{q3}<extra></extra>"))
        medians.append((f"{c}<br>n={len(sub):,}" if show_n else c, sub.median()))
    # Plotly cannot recolour the median line, so it is drawn as a gold marker on top
    fig.add_trace(go.Scatter(x=[m[0] for m in medians], y=[m[1] for m in medians], mode="markers",
                             marker=dict(symbol="line-ew", size=46, color=GOLD, line=dict(color=GOLD, width=3)),
                             hoverinfo="skip", showlegend=False))
    fig.update_yaxes(title=LABELS.get(value, value))
    fig.update_xaxes(title=LABELS.get(group, group.replace("_", " ")))
    return style(fig, height=height, legend=False)


def mean_ci_bar(df, by, value, height=CHART_HEIGHT, color=TEAL, colors=None, title=None):
    """Mean per group with 95% confidence whiskers. Bars start at zero so small
    differences are not exaggerated."""
    data = df[[by, value]].dropna()
    if data.empty:
        return empty_figure(height=height)
    res = group_mean_ci(data, by, value)
    res = res[res["count"] > 0]
    marker = [(colors or {}).get(str(g), color) for g in res[by]]
    fig = go.Figure(go.Bar(
        x=res[by].astype(str), y=res["mean"], marker_color=marker,
        error_y=dict(type="data", array=res["ci"], color=SLATE, thickness=1.2, width=4),
        text=res["mean"].map(lambda v: f"{v:,.2f}" if abs(v) < 100 else f"{v:,.0f}"), textposition="inside",
        textfont=dict(color="white"), insidetextanchor="end",
        customdata=np.column_stack([res["count"], res["median"], res["ci"]]),
        hovertemplate="<b>%{x}</b><br>Mean: %{y:,.2f} (95% CI +/- %{customdata[2]:,.2f})<br>"
                      "Median: %{customdata[1]:,.2f}<br>n = %{customdata[0]:,}<extra></extra>"))
    fig.update_yaxes(title="Mean of " + LABELS.get(value, value).lower(), rangemode="tozero")
    fig.update_xaxes(title=LABELS.get(by, by.replace("_", " ")))
    return style(fig, title=title, height=height, legend=False)


def binned_trend(df, x, y, bins=20):
    """Mean of y within quantile bins of x, computed on all eligible rows."""
    data = df[[x, y]].dropna()
    if len(data) < 50 or data[x].nunique() < 3:
        return None
    b = pd.qcut(data[x], min(bins, data[x].nunique()), duplicates="drop")
    return data.groupby(b, observed=True).agg(x=(x, "mean"), y=(y, "mean"), n=(y, "size")).reset_index(drop=True)


def scatter(df, x, y, height=CHART_HEIGHT, facet=None, trend=True, ref_line=False):
    """Scatter of a reproducible sample. Flagged extremes are drawn in gold.
    The binned trend line uses all eligible records, not only the sample."""
    data = df[[x, y, "Flag_Extreme"] + ([facet] if facet else [])].dropna()
    if data.empty:
        return empty_figure(height=height)
    sample = sample_for_plot(data)
    sample = sample.assign(Group=np.where(sample.Flag_Extreme, "Flagged extreme", "Typical"))
    cmap = {"Typical": TEAL, "Flagged extreme": GOLD}
    if facet:
        fig = px.scatter(sample, x=x, y=y, color="Group", color_discrete_map=cmap, facet_col=facet,
                         facet_col_wrap=3, opacity=0.4, render_mode="webgl",
                         category_orders={facet: ORDERS.get(facet, [])}, labels=LABELS)
        fig.update_traces(marker=dict(size=4))
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        return style(fig, height=max(height, 460))
    fig = go.Figure()
    for name, sub in sample.groupby("Group"):
        fig.add_trace(go.Scattergl(x=sub[x], y=sub[y], mode="markers", name=name,
                                   marker=dict(size=4, color=cmap[name], opacity=0.35),
                                   hovertemplate=f"{LABELS.get(x, x)}: %{{x:,.1f}}<br>{LABELS.get(y, y)}: %{{y:,.1f}}<extra>{name}</extra>"))
    if ref_line:
        top = float(min(data[x].max(), data[y].max()))
        fig.add_trace(go.Scatter(x=[0, top], y=[0, top], mode="lines", name="Selling = cost",
                                 line=dict(color=SLATE, dash="dot", width=1.5), hoverinfo="skip"))
    if trend:
        t = binned_trend(data, x, y)
        if t is not None:
            fig.add_trace(go.Scatter(x=t.x, y=t.y, mode="lines+markers", name="Binned mean (all records)",
                                     line=dict(color=NAVY, width=2.5), marker=dict(size=6),
                                     hovertemplate="Bin mean x: %{x:,.1f}<br>Bin mean y: %{y:,.2f}<extra></extra>"))
    fig.update_xaxes(title=LABELS.get(x, x))
    fig.update_yaxes(title=LABELS.get(y, y))
    return style(fig, height=height)


# ------------------------------------------------------- correlations ----
SHORT = {"Selling_Price": "Selling price", "Cost_Price": "Cost price", "Discount_Percentage": "Discount %",
         "Quantity_Sold": "Quantity sold", "Total_Sales": "Total sales", "Stock_Availability": "Stock",
         "Customer_Age": "Customer age", "Purchase_Frequency": "Purchase freq.", "Store_Rating": "Store rating",
         "Return_Rate": "Return rate"}


def corr_heatmap(corr, title=None, height=470):
    labels = [SHORT.get(c, c) for c in corr.columns]
    fig = go.Figure(go.Heatmap(
        z=corr.values, x=labels, y=labels, colorscale=DIVERGING, zmid=0, zmin=-1, zmax=1,
        text=np.round(corr.values, 2), texttemplate="%{text:.2f}", textfont=dict(size=10),
        hovertemplate="%{y} vs %{x}<br>r = %{z:.3f}<extra></extra>",
        colorbar=dict(title="r", thickness=12)))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=-45)
    return style(fig, title=title, height=height, legend=False)


def correlation_comparison(rows, height=CHART_HEIGHT):
    """Grouped bars: Pearson r on all valid records versus typical records."""
    fig = go.Figure()
    for name, color in [("All valid records", GOLD), ("Typical records", TEAL)]:
        sub = rows[rows["set"] == name]
        fig.add_trace(go.Bar(x=sub.pair, y=sub.pearson, name=name, marker_color=color,
                             text=sub.pearson.map(lambda v: "" if pd.isna(v) else f"{v:.2f}"), textposition="outside",
                             customdata=np.column_stack([sub.n, sub.spearman]),
                             hovertemplate="%{x}<br>Pearson r = %{y:.3f}<br>Spearman = %{customdata[1]:.3f}<br>n = %{customdata[0]:,}<extra>" + name + "</extra>"))
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Pearson correlation", range=[-0.3, 1])
    fig.update_xaxes(title=None)
    return style(fig, height=height)


# ------------------------------------------------------- data quality ----
def missing_before_after(before: dict, after: dict, cols, height=CHART_HEIGHT):
    fig = go.Figure()
    fig.add_trace(go.Bar(y=[LABELS.get(c, c) for c in cols], x=[before[c] for c in cols], name="Raw file",
                         orientation="h", marker_color=SLATE))
    fig.add_trace(go.Bar(y=[LABELS.get(c, c) for c in cols], x=[after[c] for c in cols],
                         name="After cleaning", orientation="h", marker_color=TEAL))
    fig.update_layout(barmode="group")
    fig.update_xaxes(title="Missing values (count)")
    fig.update_yaxes(autorange="reversed")
    return style(fig, height=height)


def distribution_compare(series_map: dict, label, nbins=50, height=CHART_HEIGHT, xrange=None):
    """Overlay density histograms, e.g. raw vs cleaned or observed vs imputed."""
    colors = [SLATE, TEAL, GOLD]
    fig = go.Figure()
    for (name, s), color in zip(series_map.items(), colors):
        s = s.dropna()
        fig.add_trace(go.Histogram(x=s, name=f"{name} (n={len(s):,})", histnorm="probability density",
                                   nbinsx=nbins, marker_color=color, opacity=0.6,
                                   xbins=dict(start=xrange[0], end=xrange[1], size=(xrange[1] - xrange[0]) / nbins) if xrange else None))
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(title=label, range=xrange)
    fig.update_yaxes(title="Density")
    return style(fig, height=height)


def segment_bubbles(df, height=420):
    """Brand x category segments: mean return rate against mean recorded sales
    per record. Reference lines are the medians across segments."""
    seg = (df.groupby(["Brand", "Product_Category"], observed=True)
             .agg(records=("Quantity_Sold", "size"), units=("Quantity_Sold", "sum"),
                  sales=("Total_Sales", "mean"), returns=("Return_Rate", "mean")).reset_index().dropna())
    if seg.empty:
        return empty_figure(height=height), seg
    seg["Product_Category"] = seg["Product_Category"].astype(str)
    fig = px.scatter(seg, x="returns", y="sales", size="records", color="Product_Category",
                     color_discrete_map=CATEGORY_COLORS, hover_name="Brand",
                     hover_data={"records": ":,", "returns": ":.2f", "sales": ":,.0f", "Product_Category": True},
                     labels={"returns": "Mean return rate (%)", "sales": "Mean recorded sales per record",
                             "Product_Category": "Category", "records": "Records"}, size_max=16)
    fig.add_vline(x=seg.returns.median(), line=dict(color=SLATE, dash="dot", width=1))
    fig.add_hline(y=seg.sales.median(), line=dict(color=SLATE, dash="dot", width=1))
    fig.update_yaxes(tickformat="~s")
    return style(fig, height=height), seg
