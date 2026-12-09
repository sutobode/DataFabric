"""Statistical product field roles and validation of consumer-supplied temporal proposals."""

from __future__ import annotations

SOURCE_FIELDS = {
    "record_key": "varchar",
    "data_year": "integer",
    "is_preterm": "boolean",
    "is_lbw": "boolean",
    "gestational_age_status": "varchar",
    "birth_weight_status": "varchar",
    "ga_method": "varchar",
    "bw_method": "varchar",
    "mother_age_years": "integer",
    "mother_age_status": "varchar",
    "mother_education": "varchar",
    "mother_education_status": "varchar",
    "is_education_eligible": "boolean",
    "in_us_total": "boolean",
    "in_cohort_occurrence": "boolean",
    "in_cohort_resident": "boolean",
    "is_singleton": "boolean",
    "plurality_status": "varchar",
    "quality_flags": "array(varchar)",
    "source_system": "varchar",
    "source_file_kind": "varchar",
    "_source_version": "varchar",
    "silver_contract_version": "varchar",
    "source_row_hash": "varchar",
}
DESCRIPTIVE_EXPOSURES = ("mother_age_years", "mother_education")
OUTCOMES = ("is_preterm", "is_lbw")


def validate_temporal_plan(
    train_years: list[int], validation_years: list[int], evaluation_years: list[int]
) -> None:
    """Check an explicit proposal, not approve/assign splits or establish patient independence."""
    partitions = (train_years, validation_years, evaluation_years)
    for years in partitions:
        if (
            not years
            or any(type(year) is not int or year not in range(2021, 2025) for year in years)
            or years != sorted(set(years))
        ):
            raise ValueError("Use nonempty, sorted, unique years available in this product")
    if any(set(a) & set(b) for i, a in enumerate(partitions) for b in partitions[i + 1 :]):
        raise ValueError("Temporal partitions overlap")
    if max(train_years) >= min(validation_years) or max(validation_years) >= min(evaluation_years):
        raise ValueError("Training must precede validation, which must precede evaluation")
