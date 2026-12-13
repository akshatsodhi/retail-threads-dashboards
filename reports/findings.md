# Key Findings: Retail Threads

Numbers are from the full cleaned dataset unless stated. "All valid" keeps the 500 flagged extremes; "typical" excludes them. Dashboard page names are in brackets. All findings are associations in what appears to be a synthetic dataset.

## 1. The strongest raw relationships are produced by 500 records
**Question.** Does a higher selling price correspond to a different quantity sold? **Visual.** Scatter and price-band box plot, Pricing and Sales.
**Evidence.** Pearson r is 0.55 on all valid records (n = 94,867) but -0.002 on typical records (n = 94,385); Spearman is 0.008 and -0.001. Median quantity is 5 in all four price quartiles; the mean is 4.99-5.01 in three of them and 6.40 in the High band when extremes are included.
**Interpretation.** Component 1 reported r about 0.55. That was an artefact of 300 bulk-quantity records priced above 5,000. **Limitation.** The 500 records cannot be classified as errors or real wholesale sales.

## 2. Cost price and selling price are linked only through the same 500 records
**Visual.** Selling vs cost price scatter. **Evidence.** r = 0.62 on all valid records; -0.003 on typical ones. 22.1% of records have a selling price below cost price before any discount. **Interpretation.** Real price lists would show a strong, stable link, which this dataset does not.

## 3. Purchase frequency does not predict quantity once extremes are set aside
**Visual.** Frequency vs quantity scatter, Customer Behaviour. **Evidence.** r = 0.68 raw (0.70 all valid) falls to 0.003 on typical records (n = 97,200). Flagged records have frequency 10-49 against at most 6.6 elsewhere. **Limitation.** Purchase_Frequency has 2,304 negative values set to missing.

## 4. Discounts are not associated with larger quantities
**Visual.** Quantity by discount band. **Evidence.** r = 0.001 (n = 95,000); band means 5.28-5.45 on all valid records and 4.99-5.03 on typical records (Kruskal-Wallis p = 0.50 on typical). **Interpretation.** A widely expected retail relationship is absent. **Limitation.** No cause is implied; discount is missing for 5,000 records.

## 5. Categories and brands are statistically indistinguishable on recorded sales
**Visual.** Category and brand charts, category-by-season heatmap, Executive Overview. **Evidence.** Records per category range 19,732-20,187. Mean recorded sales per record differ by 0.37% across categories (p = 0.84) and 1.74% across brands (Diesel 50,021 to Louis Vuitton 50,891; p = 0.39). Category-by-season cell means differ by 1.1%. Athleisure sells the most units (109,083) and Outerwear the fewest (105,003), a 3.9% gap that follows the record counts. **Limitation.** Per-record sales cannot be checked against price and quantity (finding 10).

## 6. Customer groups behave alike
**Visual.** Age group, new vs returning, payment-method charts. **Evidence (typical records).** Mean units 4.99-5.03 across age groups (p = 0.51), 5.01 new vs 4.99 returning (p = 0.26), 4.99-5.03 across payment methods (p = 0.16). Purchase frequency is 2.05 vs 2.06 for new vs returning. Payment shares are 24.8-25.1%. **Limitation.** Records are not unique customers; 5,000 ages are missing.

## 7. Stock level is not associated with units sold, and zero stock still records sales
**Visual.** Stock band chart, Inventory and Returns. **Evidence.** r = 0.003 (n = 95,000). The 192 zero-stock records average 5.5 units (5.05 on typical records), similar to well-stocked items. **Interpretation.** Stock cannot be a sales constraint here, or it was recorded at another time. Zero stock was kept as a real value, not as missing.

## 8. Return rates do not differ by category
**Visual.** Return rate by category. **Evidence.** Category means 14.88-15.01% (p = 0.64); the field spans 0-30%. The brand-by-category bubble chart shows segment means of 14.3-15.7% return and 48,291-52,063 recorded sales per record on 923-1,096 records each; 23 of 100 segments exceed the median on both. **Limitation.** Segment differences of this size are within sampling noise; the quadrant is a watch list only.

## 9. Low store ratings exist only among the flagged extremes
**Visual.** Rating group chart. **Evidence.** All 191 records with a rating below 3 are flagged extremes (mean rating of extremes 3.10 vs 4.00). This creates a raw rating-vs-quantity correlation of -0.125 that vanishes on typical records (-0.001). **Interpretation.** A tempting conclusion that low-rated stores sell more would be wrong.

## 10. Recorded sales cannot be reproduced from price, quantity and discount
**Visual.** Recorded vs calculated scatter, Data Quality. **Evidence.** r = 0.0001; 0.03% of records within 1%; medians 50,265 recorded vs 4,939 calculated. Sales_Category medians are almost identical across High, Medium and Low (p = 0.70). **Interpretation.** Dashboard figures are labelled "recorded"; calculated values are estimates. Sales_Category is not used for conclusions.

## 11. Missing values are random, so they were not imputed
**Visual.** Missing before/after and observed-vs-imputed distributions. **Evidence.** 55 tests, none significant after Bonferroni (smallest p = 0.035). Median imputation would put 5-7% of records on one value and cut standard deviations by 2-4%. **Limitation.** Tests can only detect dependence on observed variables.

## Not supported by this dataset
Higher price lowering quantity; discounts raising quantity; frequent buyers buying more units; a category, brand or season outperforming; a payment method or customer type differing in spend; stock limiting sales; ratings linked to sales.
