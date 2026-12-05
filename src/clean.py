import pandas as pd

from profile_sources import ROOT, load_census, load_places, load_usda, numeric

PROCESSED = ROOT / "data" / "processed"
ABSENT_USDA_VALUES = {
    "": "missing",
    "NA": "missing",
    "N/A": "missing",
    "-9999": "unavailable_or_suppressed",
    "-8888": "county_did_not_exist",
}


def validate_keys(frame, name):
    key = frame["county_fips"]
    valid = key.str.fullmatch(r"[0-9]{5}", na=False) & ~key.str.endswith("000", na=False)
    if not valid.all():
        raise ValueError(f"{name}: invalid county FIPS in rows {frame.index[~valid].tolist()[:10]}")
    if key.duplicated().any():
        raise ValueError(f"{name}: duplicate county FIPS {key[key.duplicated()].tolist()[:10]}")


def clean_usda():
    frame, _, _ = load_usda()
    stores = frame.loc[frame["Variable_Code"].eq("GROC20"), ["FIPS", "Value"]]
    result = pd.DataFrame({"county_fips": stores["FIPS"].str.strip()})
    values = stores["Value"].str.strip()
    count = numeric(values.mask(values.isin(ABSENT_USDA_VALUES), ""))
    valid = count.ge(0) & count.mod(1).eq(0)
    result["grocery_stores_2020"] = count.where(valid).astype("Int64")
    result["grocery_status"] = values.map(ABSENT_USDA_VALUES).fillna("invalid_store_count")
    result.loc[valid, "grocery_status"] = "valid"
    return result


def clean_census():
    frame = load_census()
    counties = frame.loc[frame["SUMLEV"].eq("050")].copy()
    key = counties["STATE"].str.strip().str.zfill(2) + counties["COUNTY"].str.strip().str.zfill(3)
    pop = numeric(counties["POPESTIMATE2020"])
    valid = pop.gt(0) & pop.mod(1).eq(0)
    return pd.DataFrame({
        "county_fips": key,
        "state": counties["STNAME"].str.strip(),
        "county": counties["CTYNAME"].str.strip(),
        "population_2020": pop.where(valid).astype("Int64"),
    })


def clean_places():
    frame = load_places()
    prevalence = numeric(frame["DIABETES_CrudePrev"])
    ci = frame["DIABETES_Crude95CI"].str.extract(
        r"^\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)$"
    ).astype(float)
    return pd.DataFrame({
        "county_fips": frame["CountyFIPS"].str.strip(),
        "places_state": frame["StateDesc"].str.strip(),
        "places_county": frame["CountyName"].str.strip(),
        "diabetes_pct_2022": prevalence.where(prevalence.between(0, 100)),
        "diabetes_ci_low": ci[0],
        "diabetes_ci_high": ci[1],
    })


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    stages = {"usda_stores": clean_usda, "census_population": clean_census, "places_diabetes": clean_places}
    for name, transform in stages.items():
        cleaned = transform()
        validate_keys(cleaned, name)
        cleaned.sort_values("county_fips").to_csv(PROCESSED / f"{name}.csv", index=False)
        print(f"Cleaned {name}: {len(cleaned):,} unique county keys.")


if __name__ == "__main__":
    main()
