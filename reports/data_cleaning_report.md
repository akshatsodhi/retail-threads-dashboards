# Data Cleaning Report: Retail Threads

Akshat Sodhi, MDS202605. Reproduced by `python preprocess.py`; full working in `data_cleaning.ipynb`.

## 1. Summary

| Item | Value |
|---|---|
| Raw shape | 100,000 rows x 20 columns (file never modified) |
| Cleaned shape | 100,000 rows x 42 columns (same rows; 22 added columns are flags, bands and calculated metrics) |
| Rows with at least one missing value (raw) | 22,702 |
| Exact duplicate rows | 0 |
| Impossible values set to missing | 3,680 (no record dropped) |
| Flagged extreme records (kept, flagged) | 500 |

All figures in the initial inspection were reproduced independently, except that the "unusually high quantities" count of 300 was refined: those 300 records are part of a larger group of 500 extreme records (section 4).

## 2. Missing values

Each of Selling_Price, Discount_Percentage, Stock_Availability, Customer_Age and Store_Rating has exactly 5,000 missing values. 77,298 rows have none, 20,514 have one, 2,083 have two, 100 have three and 5 have four.

**Is the missingness related to anything observed?** Each column's missing/observed split was compared with seven categorical columns (chi-square) and four numeric columns (Mann-Whitney U): 55 tests in total. The smallest p-value was 0.035 (Gender and Stock_Availability). After Bonferroni correction no test is significant, and the missingness indicators are uncorrelated with each other. The missing values behave as completely random. This limits what a statistical test can show; it cannot exclude every mechanism.

**Methods compared**

| Method | Effect | Decision |
|---|---|---|
| Drop rows with any missing value | Loses 22,702 rows (22.7%) | Rejected |
| Global median imputation | 5.0-7.0% of records share one value afterwards (observed: 0.01-2.2%); standard deviation of Customer_Age falls 13.57 to 13.22, of Selling_Price 973 to 948 | Rejected |
| Median within product category | Identical to global median, because category medians barely differ | Rejected (no added information) |
| Available-case analysis with `Missing_*` flags | No new values created | **Chosen** |

Because the affected variables are unrelated to every other column, imputation cannot recover information; it can only add artificial concentrations. In the cleaned dataset these values stay missing and each chart reports how many records it uses.

| Variable | Treatment | Reason |
|---|---|---|
| Selling_Price | Kept missing; band = missing | Price bands and quartiles use real prices only |
| Discount_Percentage | Kept missing | Discount analysis uses observed discounts |
| Stock_Availability | Kept missing; **zero kept as "Out of stock"** | 192 true zeros are not unknown stock |
| Customer_Age | Kept missing | A median fill would put about 7% of customers at one age |
| Store_Rating | Kept missing | Preserves the rating distribution |

## 3. Invalid values

| Check | Records | Treatment |
|---|---|---|
| Selling_Price < 0 | 133 | Set to missing, `Invalid_Selling_Price` = True |
| Cost_Price < 0 | 589 | Set to missing, `Invalid_Cost_Price` |
| Total_Sales < 0 | 654 | Set to missing, `Invalid_Total_Sales` |
| Purchase_Frequency < 0 | 2,304 | Set to missing, `Invalid_Purchase_Frequency` |
| Customer_Age outside 18-64, Store_Rating outside 1-5, Discount outside 0-100, Return_Rate outside 0-100, Stock < 0, Quantity < 1 | 0 | None needed |

No value was replaced by an absolute value or a constant, and no record was deleted for a single bad field. No zero values exist in price, cost or sales. Category labels have no spelling, case or whitespace variants.

After this step, missing counts are: Selling_Price 5,133, Cost_Price 589, Total_Sales 654, Purchase_Frequency 2,304, and 5,000 each for Discount, Stock, Age and Rating.

## 4. Outliers and extreme observations

Quantity_Sold takes values 1 to 9, then jumps to 51-199 (300 records). Selling prices stop at 3,839 among typical records and restart at 5,001; cost prices stop at 2,845 and restart at 3,003; purchase frequency stops at 6.6 and restarts at 10. These are gaps, not smooth tails.

| Variable | Gap rule flags | IQR rule flags |
|---|---|---|
| Quantity_Sold (> 9) | 300 | 300 |
| Selling_Price (>= 5,000) | 482 | 1,104 |
| Cost_Price (>= 3,000) | 500 | 1,147 |
| Purchase_Frequency (>= 10) | 300 | 954 |

The IQR rule flags many ordinary values from the bell-shaped body of the data, so it is used only as a diagnostic. The gap rule defines **500 flagged extreme records**: 300 bulk-quantity records (which also have purchase frequency of 10-49 and, where price is observed, prices above 5,000; 191 of them have a store rating below 3) and 200 high-price records with normal quantity. Every store rating below 3 (191 records) belongs to this group.

**Treatment.** The records may be genuine wholesale sales, so they are not deleted. They carry `Flag_Bulk_Quantity`, `Flag_High_Price`, `Flag_High_Frequency` and `Flag_Extreme`. The dashboard's "Observation set" switch compares **all valid records** with **typical records**. They are 6.9% of units sold (37,101 of 534,876).

**Effect on correlations (Pearson r / Spearman)**

| Pair | Raw file | Cleaned, all valid | Cleaned, typical |
|---|---|---|---|
| Selling price vs quantity sold | 0.548 / 0.008 | 0.549 / 0.008 | -0.002 / -0.001 |
| Cost price vs selling price | 0.618 / 0.013 | 0.624 / 0.012 | -0.003 / -0.003 |
| Purchase frequency vs quantity | 0.682 / 0.015 | 0.695 / 0.012 | 0.003 / 0.003 |
| Store rating vs quantity | -0.125 / -0.007 | -0.125 / -0.007 | -0.001 / -0.001 |
| Discount vs quantity | 0.001 / -0.001 | 0.001 / -0.001 | -0.001 / -0.001 |

Removing impossible values changes almost nothing; flagging the 500 records changes everything. A positive Pearson r with a near-zero Spearman rho shows the relationship is driven by a few extreme points. Independent check of the preliminary claim: for positive prices and quantity 1-9 (94,579 records) r = -0.0006.

## 5. Skewness

Skewness before and after removing flagged extremes: Selling_Price 10.34 to 0.05, Cost_Price 10.01 to 0.10, Quantity_Sold 17.45 to 0.00, Purchase_Frequency 13.25 to 0.22. The other six numeric variables are near zero throughout.

## 6. Internal consistency

- Total_Sales vs Selling_Price x Quantity: r = 0.001. Total_Sales vs Selling_Price x Quantity x (1 - Discount/100): r = 0.0001 (89,541 records with all inputs valid). Only 0.03% of records agree within 1%.
- Median recorded Total_Sales is 50,265; median calculated value is 4,939.
- Sales_Category labels do not track recorded sales: medians are 50,227 (High), 50,226 (Low) and 50,364 (Medium); Kruskal-Wallis p = 0.70.
- Therefore Total_Sales is reported only as *recorded sales value*. `Calculated_Sales_Value` (= selling price x quantity x (1 - discount/100)) and `Est_Unit_Margin` (= discounted price - cost price) are separate estimates and are never called revenue or profit. Among typical records, 43% have a negative estimated unit margin.

## 7. Derived variables

Age_Group (18-24, 25-34, 35-44, 45-54, 55-64); Price_Band (quartiles of all valid prices: edges 1,164 / 1,502 / 1,843, fixed for all filters); Discount_Band (10-point bands); Stock_Band (0, 1-99, then 100-unit bands); Return_Group (<10, 10-20, 20-30%); Frequency_Group; Rating_Group; Missing_* and Invalid_* indicators; Flag_* indicators; Calculated_Sales_Value; Est_Unit_Margin.

## 8. Remaining limitations

1. The data look synthetic: balanced categories, uniform discount/return/stock/age, near-zero correlations among typical records, and every Product_Name appears under all five categories (for example Saree appears 1,016 times under Athleisure).
2. No dates, customer or transaction IDs, or currency. Records are not unique customers.
3. Total_Sales and Sales_Category cannot be reconciled with price, quantity and discount.
4. The origin of the 500 extreme records is unknown; they are flagged, not judged.
5. The missingness tests detect dependence on observed variables only.
