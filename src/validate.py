import json

import numpy as np

from clean import validate_keys
from integrate import ANALYTIC, AUDIT, read_counties
from profile_sources import OUT, SOURCE_PERIODS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    counties = read_counties(ANALYTIC)
    audit = read_counties(AUDIT)
    validate_keys(counties, "integrated data")
    validate_keys(audit, "join audit")

    coverage = audit.loc[audit["in_census"] & audit["in_places"]].copy()
    coverage["included"] = coverage["disposition"].eq("included")
    included = coverage.loc[coverage["included"]].copy()
    omitted = coverage.loc[~coverage["included"]]
    measures = ["grocery_stores_2020", "population_2020", "diabetes_pct_2022"]
    require(len(counties) >= 100, "Fewer than 100 complete counties.")
    require(counties["county_fips"].equals(included["county_fips"].reset_index(drop=True)),
            "Analytic keys differ from the retained keys in the audit.")
    require(counties[measures].notna().all().all(), "A required measure is missing.")
    require(np.array_equal(counties[measures], included[measures]), "Retained measures differ from the join.")
    require(counties["grocery_stores_2020"].ge(0).all(), "Negative grocery count.")
    require(counties["population_2020"].gt(0).all(), "Non-positive Census population.")
    require(counties["diabetes_pct_2022"].between(0, 100).all(), "Prevalence outside 0–100.")
    require(counties["diabetes_pct_2022"].between(counties["diabetes_ci_low"],
                                                counties["diabetes_ci_high"]).all(),
            "A county prevalence is outside its source confidence interval.")
    require(np.isfinite(counties["grocery_stores_per_10000"]).all(), "Non-finite grocery density.")
    require(np.allclose(counties["grocery_stores_per_10000"],
                        counties["grocery_stores_2020"] * 10_000 / counties["population_2020"],
                        rtol=1e-10, atol=0), "Rate does not agree with its numerator and denominator.")

    state_equal = coverage["state"].str.casefold() == coverage["places_state"].str.casefold()
    require(state_equal.all(), "Census and PLACES state labels disagree for an identical FIPS.")

    rates = coverage.groupby("state").agg(
        county_equivalents=("county_fips", "size"),
        retained_counties=("included", "sum"),
    )
    rates["retention_pct"] = (100 * rates["retained_counties"] / rates["county_equivalents"]).round(2)
    rates.to_csv(OUT / "state_coverage.csv")

    profile = json.loads((OUT / "pre_integration_profile.json").read_text(encoding="utf-8"))
    exact = audit[["in_usda", "in_census", "in_places"]].all(axis=1)
    require(int(exact.sum()) == profile["integration_feasibility"]["in_all_three"],
            "Joined key count differs from the raw-source overlap.")
    require(len(counties) == profile["integration_feasibility"]["sample_attrition"]["with_all_three_measures_usable"],
            "Analytic sample differs from the source feasibility check.")

    summary = {
        "accuracy": {
            "nonpositive_denominators": int(counties["population_2020"].le(0).sum()),
            "rates_recalculated_successfully": int(len(counties)),
            "prevalence_estimates_inside_source_intervals": int(len(counties)),
        },
        "completeness": {
            "distinct_keys_across_sources": int(len(audit)),
            "three_way_matches": int(exact.sum()),
            "census_places_baseline": int(len(coverage)),
            "retained": int(len(counties)),
            "retention_pct": round(100 * len(counties) / len(coverage), 2),
            "share_of_baseline_july_2020_population_pct": round(
                100 * counties["population_2020"].sum() / coverage["population_2020"].sum(), 2),
            "missing_required_values_in_analytic_table": int(counties[measures].isna().sum().sum()),
            "dispositions": audit["disposition"].value_counts().to_dict(),
            "retained_median_population": int(included["population_2020"].median()),
            "excluded_census_places_median_population": int(omitted["population_2020"].median()) if len(omitted) else None,
            "retained_mean_diabetes_pct": round(float(included["diabetes_pct_2022"].mean()), 3),
            "excluded_census_places_mean_diabetes_pct": (
                round(float(omitted["diabetes_pct_2022"].mean()), 3) if len(omitted) else None),
        },
        "timeliness": SOURCE_PERIODS,
        "consistency": {
            "duplicate_retained_fips": int(counties["county_fips"].duplicated().sum()),
            "shared_census_places_keys_with_state_conflict": int((~state_equal).sum()),
            "join_key": "Five-character county FIPS; exact equality; one-to-one at both joins.",
        },
    }
    (OUT / "post_integration_quality.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Validated the integrated table and reconciled {len(counties):,} counties to the source profile.")


if __name__ == "__main__":
    main()
