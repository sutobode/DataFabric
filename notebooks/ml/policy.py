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

SMALL_CELL_THRESHOLD = 10
IS_SAFE_FOR_PUBLIC_SERVING = False

MODEL_ADJUSTED = "logit_age_education_v1"
MODEL_ADJUSTED_VALID_AGE = "logit_age_education_v1_valid_age"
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
    2021: "58a26eb9eb1a095ad939b7e4617e363fd57020aec6f56fc412f18006aecbb2d3",
    2022: "f51ac13f53ad5207cad125f43c4ce4f50a9d32076938e7ac39015140d3e79fb4",
    2023: "483b995e523e30c58da3a44cd3bee78fcf6e07494492311d1e300d94625c41f6",
    2024: "257af33e7f1904722e82ee32f207c2fabe01ec94448c18f735f153b2ef584cb2",
}
INPUT_FILENAMES: dict[int, str] = {
    year: f"stat_birth_analysis_{year}.parquet" for year in INPUT_SHA256
}

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "backups" / "Data" / "gold-handoff" / "statistics"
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
        if column in {TERM_INTERCEPT, TERM_AGE}:
            continue
        prefix = "education_"
        if column.startswith(prefix):
            code = column.removeprefix(prefix)
            if code in EDUCATION_LEVELS and code != EDUCATION_REFERENCE:
                continue
        raise ValueError(f"Column {column} is not on the predictor allowlist")
