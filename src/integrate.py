import numpy as np
import pandas as pd

from clean import PROCESSED, validate_keys
from profile_sources import OUT

ANALYTIC = PROCESSED / "counties.csv"
AUDIT = OUT / "join_audit.csv"


def read_counties(path):
    return pd.read_csv(path, dtype={"county_fips": str})


def main():
    usda = read_counties(PROCESSED / "usda_stores.csv")
    census = read_counties(PROCESSED / "census_population.csv")
    places = read_counties(PROCESSED / "places_diabetes.csv")
    combined = usda.assign(in_usda=True).merge(
        census.assign(in_census=True), how="outer", on="county_fips", validate="one_to_one"
    ).merge(
        places.assign(in_places=True), how="outer", on="county_fips", validate="one_to_one"
    )
    present = ["in_usda", "in_census", "in_places"]
    combined[present] = combined[present].notna()
    key_matched = combined[present].all(axis=1)

    combined["disposition"] = np.select(
        [
            ~key_matched,
            combined["grocery_stores_2020"].isna(),
            combined["population_2020"].isna(),
            combined["diabetes_pct_2022"].isna(),
        ],
        ["no_three_way_key_match", combined["grocery_status"].fillna("missing"),
         "invalid_population", "invalid_diabetes_estimate"],
        default="included",
    )

    combined = combined.sort_values("county_fips")
    validate_keys(combined, "join audit")
    OUT.mkdir(parents=True, exist_ok=True)
    combined.to_csv(AUDIT, index=False)

    included = combined.loc[combined["disposition"].eq("included")].copy()
    for column in ("grocery_stores_2020", "population_2020"):
        included[column] = included[column].astype("int64")
    included["grocery_stores_per_10000"] = (
        included["grocery_stores_2020"] / included["population_2020"] * 10_000
    )
    columns = [
        "county_fips", "state", "county", "grocery_stores_2020", "population_2020",
        "grocery_stores_per_10000", "diabetes_pct_2022", "diabetes_ci_low", "diabetes_ci_high",
    ]
    included.to_csv(ANALYTIC, columns=columns, index=False, float_format="%.12g")
    print(f"Joined {key_matched.sum():,} of {len(combined):,} distinct keys across all three sources."
          f" Retained {len(included):,} for analysis.")


if __name__ == "__main__":
    main()
