# Five-Minute Video: Narration, Screen Sequence and Viva Notes

Narration is about 670 words (roughly 5 minutes at a calm pace). Numbers match the dashboard with default filters. Read it once aloud and trim if you run long; the conclusion matters more than the introduction.

## Narration

### 0:00-0:30 Introduction
Hello, I'm Akshat Sodhi, MDS202605. My project is Retail Threads, a dashboard on clothing sales and customer behaviour. The data has 100,000 records and 20 columns covering products, prices, customers, stock and returns. In Component 1 I proposed exploring it visually. Here I ask four questions: how do products perform, how does price relate to quantity, how do customers behave, and how reliable are the data themselves?

### 0:30-1:40 Data cleaning and preparation
The raw file has problems. Five columns have exactly 5,000 missing values each, which affects 22,702 rows. There are also impossible values: 133 negative selling prices, 589 negative cost prices, 654 negative sales values and 2,304 negative purchase frequencies.

I didn't just fill or drop. For missing values I tested whether they depend on category, brand, season and several other fields. After correcting for 55 tests, nothing was significant, so the missingness looks random. That means imputing adds no information. Median filling would put about five to seven percent of customers at one single age, or one single price, and shrink the spread. So I left them missing and each chart says how many records it uses. Zero stock is a real value, so I kept it separate from missing.

For impossible values I set only that field to missing. I never took absolute values, and I kept the rest of the record.

Outliers needed care. Quantity is one to nine, then jumps to 51 to 199 for 300 records. Together with 200 very high-priced records, that's 500 extreme records. The IQR rule would flag over a thousand, mostly normal values, so I used the gaps instead. I didn't delete them; I flagged them, and the dashboard lets you include or exclude them.

### 1:40-2:20 Dashboard overview
This is the Executive Overview. The cards show recorded sales value, units sold, median selling price, average return rate and records. They respond to filters. On the left, category, brand, season, gender, customer type, age, price and discount. This radio button, "Observation set", switches between all valid records and typical records. Reset filters returns everything to default. Each chart has a short interpretation underneath that updates with the data.

### 2:20-4:20 Important insights
First, the category and brand charts. The five categories have between 19,732 and 20,187 records, and mean recorded sales per record differ by only 0.4 percent. Brands differ by 1.7 percent, and neither difference is significant. So nothing here shows a winning category or brand.

Second, my biggest finding, on the Pricing page. In Component 1 selling price and quantity had a correlation of 0.55. Now watch this scatter when I switch to typical records: it drops to about zero, minus 0.002. The Spearman correlation is near zero even in the raw data. The median quantity is five in every price quartile. So the relationship came from 500 extreme records, not from customers. The same happens to price versus cost, 0.62, and purchase frequency versus quantity, 0.68. Both go to zero.

Third, discounts. Discount percentage has a correlation of 0.001 with quantity, so deeper discounts don't come with larger quantities.

Fourth, customers. New and returning customers buy the same: about five units, and purchase frequency of 2.05 versus 2.06. Payment methods each have about a quarter of the records.

Fifth, on the Data Quality page, recorded Total Sales can't be reproduced from price times quantity times discount. The correlation is 0.0001, and the medians are about 50,000 versus 4,900. The Sales Category labels don't follow sales either. So I call it recorded sales and keep my own calculation separate as an estimate.

### 4:20-5:00 Conclusion
To summarise: the raw data suggested strong links between price, cost, frequency and quantity, but 500 records created them. After careful cleaning, the typical data show almost no relationships, and the dashboard makes that visible. The dashboard lets an analyst test any filter and see coverage and uncertainty. The limits are that the data looks synthetic, has no dates or customer IDs, and the correlations aren't causal. Thank you.

## Screen-recording sequence

| Time | Show | Action |
|---|---|---|
| 0:00-0:30 | Title slide or the app's Executive Overview | Talk over the page; keep the cursor still |
| 0:30-1:00 | Data Quality page, KPI strip and "Missing values before and after" chart | Point at the 5,000 bars and the invalid-observations table |
| 1:00-1:25 | "Distributions before and after" section, then the "Observed versus median-imputed" option, variable Customer_Age | Show the artificial spike |
| 1:25-1:40 | Cleaning decisions table | Scroll slowly; hover over the extreme-values rows |
| 1:40-2:00 | Executive Overview, five KPI cards | Hover over the info icon on Records |
| 2:00-2:20 | Sidebar | Select Product category = Tops, show the KPIs change; click Reset filters; flip Observation set to typical and back |
| 2:20-2:50 | Executive Overview, category chart, category-by-season heatmap, brand chart | Point at near-equal bars and the interpretation text |
| 2:50-3:25 | Pricing and Sales: scatter with Observation set on "All valid", then switch to "Typical"; box plot by price quartile | Keep the interpretation text visible when the r values change |
| 3:25-3:40 | Pricing and Sales: "All valid versus typical" correlation chart | Hover over the bars |
| 3:40-3:55 | Pricing and Sales: discount chart; Customer Behaviour: new vs returning and payment charts | Set the behaviour measure to Purchase frequency |
| 3:55-4:20 | Data Quality: before and after heatmaps, then consistency section | Choose "Cleaned, typical records" on the right heatmap; show Sales_Category table |
| 4:20-5:00 | Executive Overview or title slide | Conclusion, no new clicks |

Before recording: reset filters, set Observation set to "All valid records", and open the app in a full-width window.

## Likely viva questions

**Why didn't you impute the missing values?** I tested whether missingness depended on any observed column (55 tests, none significant after correction), so the data are missing at random. The affected variables are also unrelated to the others, so imputation cannot predict anything useful. It can only create artificial spikes: median filling would put about 5% of records on one value and reduce the standard deviation. Available-case analysis is unbiased here, and I report coverage on each chart.

**What did you do for Customer_Age and Stock_Availability specifically?** Age stays missing so there is no artificial peak at the median age. Zero stock is a valid observation (192 records) and has its own band; it is not confused with missing stock.

**Why not delete the outliers?** They could be real bulk sales, and removing points because they contradict an expectation would be biased. I flagged 500 records using clear gaps in the data, kept them, and compare the results with and without them. This showed that the result changes, which is itself the finding.

**Why use gaps instead of the IQR rule?** The IQR rule flags 954 to 1,147 records for price and frequency, mostly from the normal body. The gaps (for example typical prices end at 3,839 and the next value is 5,001) separate a distinct group.

**Pearson versus Spearman?** Pearson measures linear association and is sensitive to extreme values; Spearman uses ranks. A Pearson of 0.55 with a Spearman near 0.01 tells you that a small number of points create the correlation.

**Why these chart types?** Histograms and box plots show distributions and extremes; bar charts with confidence intervals compare group means starting from zero so small gaps are not exaggerated; scatter plots with a binned trend show relationships; heatmaps compare many pairs or category-season combinations. I avoided pie charts and 3D.

**Is correlation causation?** No. Even the strong raw correlations were not real patterns, and the weak ones can't show cause. Everything is described as association.

**Can you trust Total_Sales?** Only as a recorded field. It doesn't follow price, quantity or discount (r about 0) and doesn't match Sales_Category, so I don't call it revenue and keep calculated values separate.

**How is the dashboard implemented?** `preprocess.py` produces a cleaned CSV; `app.py` loads it with `st.cache_resource`, filters it with a cached function, and builds Plotly charts from `utils/charts.py`. Scatter plots draw a seeded sample of 6,000 points, but all statistics use every eligible record.

**How reliable are the final conclusions?** Statistically they are sound for this file, since the sample is large and the effects are tiny. The data look synthetic, with no dates or customer IDs, so the conclusions describe this dataset and not real retail markets.
