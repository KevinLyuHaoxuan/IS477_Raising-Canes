# County grocery and diabetes codebook

The analysis unit is one U.S. county or county equivalent on a compatible FIPS geography across all three sources. [The integration audit](../outputs/quality/join_audit.csv) records both matched and unmatched identifiers. Empty CSV cells represent missing fields. Load all identifiers as text so that initial zeros are preserved.

## Analytic file

[**counties.csv**](processed/counties.csv) contains one complete record per retained county equivalent.

| Field | Type | Definition and unit | Origin |
|---|---|---|---|
| `county_fips` | 5-character string | Two-digit state code followed by three-digit county code. The primary key is unique and never blank. | Exact match across USDA, Census, and CDC PLACES |
| `state` | string | Census state or District of Columbia name. | Census `STNAME` |
| `county` | string | Census county or county-equivalent display name. | Census `CTYNAME` |
| `grocery_stores_2020` | nonnegative integer | Number of grocery establishments in 2020, under NAICS 445110. Includes supermarkets and grocery stores. Excludes convenience stores and supercenters. | USDA `GROC20` value |
| `population_2020` | positive integer | Total resident population estimate for July 1, 2020, in people. | Census `POPESTIMATE2020`, Vintage 2024 |
| `grocery_stores_per_10000` | nonnegative decimal | Stores per 10,000 people. Calculated as `10000 * grocery_stores_2020 / population_2020`. | Derived |
| `diabetes_pct_2022` | decimal, 0–100 | Model-based crude percent of adults aged 18+ with diagnosed diabetes, excluding diabetes during pregnancy. The 2024 release measure is based on 2022 BRFSS data. | PLACES `DIABETES_CrudePrev` |
| `diabetes_ci_low` | decimal, 0–100 | Lower endpoint of the PLACES-estimated 95% confidence interval for the county's crude diabetes percentage. | First value in `DIABETES_Crude95CI` |
| `diabetes_ci_high` | decimal, 0–100 | Upper endpoint of the same county interval. | Second value in `DIABETES_Crude95CI` |

The Census and PLACES county fields come from the selected releases. Matching nominal year alone would not resolve boundaries that have changed. No health value was joined by name. The confidence interval fields refer to the source county estimates and were not used as weights or as intervals for the project correlation.

## Cleaned inputs

- [**usda_stores.csv**](processed/usda_stores.csv) contains `county_fips`, `grocery_stores_2020`, and `grocery_status`. Status values are `valid`, `unavailable_or_suppressed` for `-9999`, `county_did_not_exist` for `-8888`, and `missing` for blank, `NA`, or `N/A`. Other values that fail numeric or count validity checks receive `invalid_store_count`. This preserves the producer's distinction between missing values and actual zero counts.
- [**census_population.csv**](processed/census_population.csv) contains `county_fips`, `state`, `county`, and `population_2020`. Rows with `SUMLEV` equal to `050` are eligible. Empty numeric cells would represent missing or invalid denominators.
- [**places_diabetes.csv**](processed/places_diabetes.csv) contains `county_fips`, `places_state` (CDC `StateDesc`), `places_county` (CDC `CountyName`), and the three diabetes fields in the analytic table. Empty numeric cells would represent missing or invalid values.

## Audit and analysis files

[**join_audit.csv**](../outputs/quality/join_audit.csv) contains the union of the three cleaned tables. Boolean flags `in_usda`, `in_census`, and `in_places` show where each key appeared. The `disposition` is `no_three_way_key_match` if a source lacks the key. For a matched key with an invalid store count, it takes the value of `grocery_status`. A missing or invalid denominator or prevalence receives `invalid_population` or `invalid_diabetes_estimate`, respectively. `included` marks the rows used for analysis.

[**state_coverage.csv**](../outputs/quality/state_coverage.csv) shows `county_equivalents` with both Census and CDC records, `retained_counties` with all three usable measures, and the resulting `retention_pct`.

[**density_quartiles.csv**](../outputs/analysis/density_quartiles.csv) groups counties into four ordered quantile bins according to `grocery_stores_per_10000`. For each bin, it gives the group size, minimum and maximum grocery density, and mean and median diabetes percentage. Every county receives equal weight. [**summary.json**](../outputs/analysis/summary.json) provides overall descriptive statistics, correlations, the fitted slope in percentage points per density unit, and sensitivity checks. `within_state_pearson_r` correlates the two measures after subtracting the corresponding state mean from each observation. `trimmed_pearson_r` excludes densities above the empirical 99th percentile.
