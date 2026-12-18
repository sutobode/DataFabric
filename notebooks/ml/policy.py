"""Locked Member 5 analysis policy.

Modelling code reads these constants. It does not re-decide the cohort, the
predictors, the missing-data rule, or the year split.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from transform.jobs.stat_contract import validate_temporal_plan

CONTRACT_VERSION = "birth_analysis_0.1.0"
QUESTION_ID = "age_education_ptb_lbw_v1"
COHORT_ID = "in_us_total"
COHORT_COLUMN = "in_us_total"

TRAIN_YEARS: tuple[int, ...] = (2021, 2022)
VALIDATION_YEARS: tuple[int, ...] = (2023,)
EVALUATION_YEARS: tuple[int, ...] = (2024,)
PARTITION_YEARS: dict[str, tuple[int, ...]] = {
    "train": TRAIN_YEARS,
    "validation": VALIDATION_YEARS,
    "evaluation": EVALUATION_YEARS,
}

OUTCOMES: tuple[str, ...] = ("is_preterm", "is_lbw")
OUTCOME_OBSERVED: dict[str, str] = {
    "is_preterm": "is_preterm_observed",
    "is_lbw": "is_lbw_observed",
}

AGE_COLUMN = "mother_age_years"
AGE_STATUS_COLUMN = "mother_age_status"
AGE_ELIGIBLE_COLUMN = "is_mother_age_eligible"
AGE_CENTER = 30
AGE_IMPUTED_STATUS = "imputed"

EDUCATION_COLUMN = "mother_education"
EDUCATION_STATUS_COLUMN = "mother_education_status"
EDUCATION_ELIGIBLE_COLUMN = "is_education_eligible"
EDUCATION_REFERENCE = "3"
EDUCATION_LEVELS: tuple[str, ...] = ("1", "2", "3", "4", "5", "6", "7", "8")
EDUCATION_LABELS_EN: dict[str, str] = {
    "1": "8th grade or less",
    "2": "9th through 12th grade with no diploma",
    "3": "High school graduate or GED",
    "4": "Some college credit, but not a degree",
    "5": "Associate degree",
    "6": "Bachelor's degree",
    "7": "Master's degree",
    "8": "Doctorate or professional degree",
}
EDUCATION_LABELS_VI: dict[str, str] = {
    "1": "Lớp 8 trở xuống",
    "2": "Lớp 9-12, chưa tốt nghiệp",
    "3": "Tốt nghiệp THPT hoặc GED",
    "4": "Học cao đẳng/đại học, chưa có bằng",
    "5": "Bằng cao đẳng (associate)",
    "6": "Cử nhân",
    "7": "Thạc sĩ",
    "8": "Tiến sĩ hoặc bằng chuyên môn",
}

TERM_INTERCEPT = "intercept"
TERM_AGE = "age_centered"
TERM_AGE_SQ = "age_centered_sq"

SMALL_CELL_THRESHOLD = 10
IS_SAFE_FOR_PUBLIC_SERVING = False

MODEL_ADJUSTED = "logit_age_education_v1"
MODEL_ADJUSTED_VALID_AGE = "logit_age_education_v1_valid_age"
MODEL_ADJUSTED_QUADRATIC = "logit_age_quadratic_education_v2"
MODEL_ADJUSTED_SINGLETON = "logit_age_education_v1_singleton"
MODEL_ADJUSTED_MULTIPLE = "logit_age_education_v1_multiple"
MODEL_CRUDE_AGE = "logit_age_crude_v1"
MODEL_CRUDE_EDUCATION = "logit_education_crude_v1"

READ_COLUMNS: tuple[str, ...] = (
    "data_year",
    COHORT_COLUMN,
    AGE_COLUMN,
    AGE_STATUS_COLUMN,
    AGE_ELIGIBLE_COLUMN,
    EDUCATION_COLUMN,
    EDUCATION_STATUS_COLUMN,
    EDUCATION_ELIGIBLE_COLUMN,
    "is_preterm",
    "is_preterm_observed",
    "is_lbw",
    "is_lbw_observed",
)

# Columns that must never appear in the design matrix. Outcomes and the fields
# that record how the outcome was measured are leaks. Status and eligibility
# flags are used only to select rows, not as predictors. Raw age and raw
# education are replaced by age_centered and education dummies.
FORBIDDEN_COLUMNS: frozenset[str] = frozenset(
    {
        "is_preterm",
        "is_lbw",
        "is_preterm_observed",
        "is_lbw_observed",
        "gestational_age_status",
        "birth_weight_status",
        "ga_method",
        "bw_method",
        "quality_flags",
        "record_key",
        "source_row_hash",
        "source_system",
        "source_file_kind",
        "_source_version",
        "silver_contract_version",
        "publication_id",
        "analysis_contract_version",
        "foundation_publication_id",
        "foundation_snapshot_id",
        "input_kind",
        "prediction_ready",
        "prediction_timing_status",
        "split_policy_status",
        "is_safe_for_public_serving",
        "in_cohort_occurrence",
        "in_cohort_resident",
        "is_singleton",
        "plurality_status",
        "data_year",
        "in_us_total",
        "mother_age_years",
        "mother_age_status",
        "is_mother_age_eligible",
        "mother_education",
        "mother_education_status",
        "is_education_eligible",
    }
)

EXCLUSION_REASONS: tuple[str, ...] = (
    "not_us_total",
    "outcome_unobserved",
    "age_ineligible",
    "education_ineligible",
    "included",
)

INPUT_SHA256: dict[int, str] = {
    2021: "84d3c943d0d05f96cd4abeab5481ecca5c0072c44d6c7a77fdfd00743d555e5e",
    2022: "01abd9cd3ba089ee681b3b0e3ad33163308130d8697811d946fecc5b71d2d2bf",
    2023: "391887a168b63ee94161bd2cfc30612c6743a3df8b4eb4f91490ca09580e19ff",
    2024: "32b05e8c7dd3eddbf97f6c31b116a2407fc76276765e3f1778bc29e800b74dfc",
}
INPUT_FILENAMES: dict[int, str] = {
    year: f"stat_birth_analysis_{year}.parquet" for year in INPUT_SHA256
}

REPO_ROOT = Path(__file__).resolve().parents[2]
# Gold R2 statistical package (snapshot 6944030615284677996), extracted from the Gold-new archive.
DEFAULT_DATA_DIR = (
    REPO_ROOT / "data" / "gold-r2" / "statistics" / "Gold-new" / "gold_release_030_r2_statistics"
)
RESULTS_DIR = Path(__file__).resolve().parent / "results"

validate_temporal_plan(list(TRAIN_YEARS), list(VALIDATION_YEARS), list(EVALUATION_YEARS))


def format_years(years: Sequence[int]) -> str:
    """Format a contiguous year span as 2021-2022, or a single year as 2023."""
    ordered = list(years)
    if len(ordered) == 1:
        return str(ordered[0])
    if ordered == list(range(ordered[0], ordered[-1] + 1)):
        return f"{ordered[0]}-{ordered[-1]}"
    return ",".join(str(year) for year in ordered)


def provenance_columns() -> dict[str, str | int | bool]:
    """Identifiers copied onto every exported aggregate table."""
    return {
        "question_id": QUESTION_ID,
        "cohort_id": COHORT_ID,
        "contract_version": CONTRACT_VERSION,
        "train_years": format_years(TRAIN_YEARS),
        "validation_years": format_years(VALIDATION_YEARS),
        "evaluation_years": format_years(EVALUATION_YEARS),
        "age_center_years": AGE_CENTER,
        "education_reference": EDUCATION_REFERENCE,
        "small_cell_threshold": SMALL_CELL_THRESHOLD,
        "is_safe_for_public_serving": IS_SAFE_FOR_PUBLIC_SERVING,
        "sha256_2021": INPUT_SHA256[2021],
        "sha256_2022": INPUT_SHA256[2022],
        "sha256_2023": INPUT_SHA256[2023],
        "sha256_2024": INPUT_SHA256[2024],
    }


def assert_predictors_allowed(columns: Sequence[str]) -> None:
    """Raise if a design-matrix column is forbidden or outside the allowlist."""
    leaked = [column for column in columns if column in FORBIDDEN_COLUMNS]
    if leaked:
        raise ValueError("Forbidden columns in the design matrix: " + ", ".join(leaked))
    for column in columns:
        if column in {TERM_INTERCEPT, TERM_AGE, TERM_AGE_SQ}:
            continue
        prefix = "education_"
        if column.startswith(prefix):
            code = column.removeprefix(prefix)
            if code in EDUCATION_LEVELS and code != EDUCATION_REFERENCE:
                continue
        raise ValueError(f"Column {column} is not on the predictor allowlist")
