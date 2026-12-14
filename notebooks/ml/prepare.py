"""Read one year of births and collapse it to age-by-education counts.

A missing outcome stays missing. It is removed from that outcome's analysis
set and is never coded as a non-event.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from notebooks.ml.policy import (
    AGE_COLUMN,
    AGE_ELIGIBLE_COLUMN,
    AGE_IMPUTED_STATUS,
    AGE_STATUS_COLUMN,
    COHORT_COLUMN,
    EDUCATION_COLUMN,
    EDUCATION_ELIGIBLE_COLUMN,
    EDUCATION_LEVELS,
    EDUCATION_STATUS_COLUMN,
    EXCLUSION_REASONS,
    OUTCOME_OBSERVED,
    OUTCOMES,
    READ_COLUMNS,
)

COUNT_COLUMNS: tuple[str, ...] = (
    "outcome",
    "data_year",
    AGE_COLUMN,
    EDUCATION_COLUMN,
    AGE_STATUS_COLUMN,
    "n_births",
    "n_events",
)
EXCLUSION_COLUMNS: tuple[str, ...] = (
    "data_year",
    "outcome",
    "n_rows",
    *EXCLUSION_REASONS,
    "included_age_imputed",
)


def verify_sha256(path: Path, expected: str) -> str:
    """Hash a file and stop if it does not match the handoff digest."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    if actual != expected.lower():
        raise ValueError(f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}")
    return actual


def normalize_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep the allowlisted columns and standardize codes. Do not fill values."""
    missing = [column for column in READ_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    out = frame.loc[:, list(READ_COLUMNS)].copy()
    out["data_year"] = pd.to_numeric(out["data_year"], errors="raise").astype(int)
    out[AGE_COLUMN] = pd.to_numeric(out[AGE_COLUMN], errors="raise")
    out[EDUCATION_COLUMN] = _education_codes(out[EDUCATION_COLUMN])
    for column in (AGE_STATUS_COLUMN, EDUCATION_STATUS_COLUMN):
        out[column] = out[column].astype("string").str.strip()
    for column in (
        COHORT_COLUMN,
        AGE_ELIGIBLE_COLUMN,
        EDUCATION_ELIGIBLE_COLUMN,
        *OUTCOMES,
        *OUTCOME_OBSERVED.values(),
    ):
        out[column] = out[column].astype("boolean")
    return out


def read_year(path: Path) -> pd.DataFrame:
    """Read one parquet year, projecting the allowlisted columns only."""
    frame = pd.read_parquet(path, columns=list(READ_COLUMNS), engine="pyarrow")
    return normalize_frame(frame)


def exclusion_counts(frame: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Count mutually exclusive reasons for leaving a row out of one outcome."""
    normalized = normalize_frame(frame)
    rows: list[dict[str, object]] = []
    for year, part in normalized.groupby("data_year", sort=True):
        rows.append(_exclusion_row(part, outcome, int(year)))
    if not rows:
        return pd.DataFrame(columns=list(EXCLUSION_COLUMNS))
    return pd.DataFrame(rows)


def aggregate_counts(frame: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Collapse included rows to year, age, education, and age-status counts."""
    normalized = normalize_frame(frame)
    pieces: list[pd.DataFrame] = []
    for year, part in normalized.groupby("data_year", sort=True):
        pieces.append(_aggregate_part(part, outcome, int(year)))
    if not pieces:
        return pd.DataFrame(columns=list(COUNT_COLUMNS))
    counts = pd.concat(pieces, ignore_index=True)
    return counts.sort_values(
        ["data_year", AGE_COLUMN, EDUCATION_COLUMN, AGE_STATUS_COLUMN],
        kind="mergesort",
    ).reset_index(drop=True)


def _education_codes(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    text = text.str.replace(r"\.0$", "", regex=True)
    return text.mask(text.isna() | text.eq(""), pd.NA)


def _is_true(series: pd.Series) -> pd.Series:
    """True only for an explicit true. Missing is not true, and the source column is unchanged."""
    return series.astype("boolean").fillna(False).astype(bool)


def _reason_masks(frame: pd.DataFrame, outcome: str) -> dict[str, pd.Series]:
    if outcome not in OUTCOMES:
        raise ValueError(f"Unknown outcome {outcome}")
    observed_column = OUTCOME_OBSERVED[outcome]
    in_cohort = _is_true(frame[COHORT_COLUMN])
    outcome_missing = frame[outcome].astype("boolean").isna() | ~_is_true(frame[observed_column])
    age_bad = ~_is_true(frame[AGE_ELIGIBLE_COLUMN]) | frame[AGE_COLUMN].isna()
    education = frame[EDUCATION_COLUMN].astype("string")
    education_bad = ~_is_true(frame[EDUCATION_ELIGIBLE_COLUMN]) | ~education.isin(
        list(EDUCATION_LEVELS)
    )
    observed = in_cohort & ~outcome_missing
    age_ok = observed & ~age_bad
    return {
        "not_us_total": ~in_cohort,
        "outcome_unobserved": in_cohort & outcome_missing,
        "age_ineligible": observed & age_bad,
        "education_ineligible": age_ok & education_bad,
        "included": age_ok & ~education_bad,
    }


def _exclusion_row(frame: pd.DataFrame, outcome: str, year: int) -> dict[str, object]:
    masks = _reason_masks(frame, outcome)
    included = frame.loc[masks["included"]]
    imputed = int(included[AGE_STATUS_COLUMN].astype("string").eq(AGE_IMPUTED_STATUS).sum())
    row: dict[str, object] = {
        "data_year": year,
        "outcome": outcome,
        "n_rows": int(len(frame)),
        "included_age_imputed": imputed,
    }
    for reason in EXCLUSION_REASONS:
        row[reason] = int(masks[reason].sum())
    exclusive = sum(int(row[reason]) for reason in EXCLUSION_REASONS)
    if exclusive != int(row["n_rows"]):
        raise ValueError(
            f"Exclusion counts for {outcome} {year} sum to {exclusive}, not {row['n_rows']}"
        )
    return row


def _aggregate_part(frame: pd.DataFrame, outcome: str, year: int) -> pd.DataFrame:
    masks = _reason_masks(frame, outcome)
    included = frame.loc[masks["included"]].copy()
    if included.empty:
        return pd.DataFrame(columns=list(COUNT_COLUMNS))
    if included[outcome].isna().any() or included[AGE_COLUMN].isna().any():
        raise ValueError("Included rows still have a missing outcome or age")
    included["_event"] = included[outcome].astype("boolean").astype("int64")
    included[AGE_COLUMN] = included[AGE_COLUMN].astype(int)
    grouped = included.groupby(
        ["data_year", AGE_COLUMN, EDUCATION_COLUMN, AGE_STATUS_COLUMN],
        dropna=False,
    )
    births = grouped.size().rename("n_births")
    events = grouped["_event"].sum().rename("n_events")
    out = pd.concat([births, events], axis=1).reset_index()
    out.insert(0, "outcome", outcome)
    out["data_year"] = year
    out[AGE_COLUMN] = out[AGE_COLUMN].astype(int)
    out[EDUCATION_COLUMN] = out[EDUCATION_COLUMN].astype("string")
    out["n_births"] = out["n_births"].astype(int)
    out["n_events"] = out["n_events"].astype(int)
    if (out["n_events"] > out["n_births"]).any() or (out["n_events"] < 0).any():
        raise ValueError("Event counts exceed births")
    return out.loc[:, list(COUNT_COLUMNS)]
