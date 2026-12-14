"""Write aggregate tables and hide counts below the publication threshold."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from notebooks.ml.policy import (
    AGE_CENTER,
    AGE_COLUMN,
    EDUCATION_COLUMN,
    EDUCATION_LABELS_EN,
    EDUCATION_LABELS_VI,
    EDUCATION_REFERENCE,
    OUTCOMES,
    PARTITION_YEARS,
    SMALL_CELL_THRESHOLD,
    provenance_columns,
)

ESTIMATE_COLUMNS: tuple[str, ...] = (
    "coef",
    "odds_ratio",
    "or_ci_low",
    "or_ci_high",
    "p_value",
    "risk_difference_pp",
    "rd_ci_low",
    "rd_ci_high",
)
SUPPORT_COLUMNS: tuple[str, ...] = (
    "n_births",
    "n_events",
    "n_level_births",
    "n_level_events",
    "n_reference_births",
    "n_reference_events",
)


def suppress_birth_counts(
    frame: pd.DataFrame,
    *,
    births: str = "n_births",
    events: str = "n_events",
    rate_columns: Sequence[str] = (),
) -> pd.DataFrame:
    """Blank a count under 10, and blank rates when the count or its complement is under 10."""
    out = frame.copy()
    n_births = pd.to_numeric(out[births], errors="coerce")
    n_events = pd.to_numeric(out[events], errors="coerce")
    small_births = n_births.lt(SMALL_CELL_THRESHOLD).fillna(False)
    small_outcome = _small_pair(n_births, n_events)
    out.loc[small_births, births] = pd.NA
    out.loc[small_outcome, events] = pd.NA
    for column in rate_columns:
        out.loc[small_outcome, column] = pd.NA
    out["suppressed"] = small_births | small_outcome
    return out


def suppress_effect_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Blank an odds ratio when the group that supports it has a count under 10."""
    out = frame.copy()
    hidden = _small_pair(
        pd.to_numeric(out["n_births"], errors="coerce"),
        pd.to_numeric(out["n_events"], errors="coerce"),
    )
    for births_column, events_column in (
        ("n_level_births", "n_level_events"),
        ("n_reference_births", "n_reference_events"),
    ):
        if births_column not in out.columns:
            continue
        hidden = hidden | _small_pair(
            pd.to_numeric(out[births_column], errors="coerce"),
            pd.to_numeric(out[events_column], errors="coerce"),
        )
    for column in ESTIMATE_COLUMNS:
        if column in out.columns:
            out.loc[hidden, column] = pd.NA
    for column in SUPPORT_COLUMNS:
        if column not in out.columns:
            continue
        values = pd.to_numeric(out[column], errors="coerce")
        out.loc[values.lt(SMALL_CELL_THRESHOLD).fillna(False), column] = pd.NA
    out["suppressed"] = hidden
    return out


def suppress_exclusion_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Blank a year when a reason count is 1 to 9, so subtraction cannot recover it."""
    reason_columns = [
        column
        for column in frame.columns
        if column not in {"data_year", "outcome", "suppressed"} and column != "n_rows"
    ]
    count_columns = [*reason_columns, "n_rows"]
    # Zero means the reason removed nobody. Only counts from 1 to 9 are small cells.
    small = pd.Series(False, index=frame.index)
    for column in reason_columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        small = small | (values.gt(0) & values.lt(SMALL_CELL_THRESHOLD)).fillna(False)
    out = frame.copy()
    for column in count_columns:
        if column in out.columns:
            out.loc[small, column] = pd.NA
    out["suppressed"] = small
    return out


def with_provenance(frame: pd.DataFrame) -> pd.DataFrame:
    """Attach cohort, year split, and input file digests."""
    out = frame.copy()
    for key, value in provenance_columns().items():
        out[key] = value
    return out


def rates_by_education(counts: pd.DataFrame) -> pd.DataFrame:
    """Observed rates by education within each year partition. This is not a fitted model."""
    rows: list[dict[str, object]] = []
    for outcome in OUTCOMES:
        outcome_counts = _outcome(counts, outcome)
        for partition, years in PARTITION_YEARS.items():
            subset = outcome_counts.loc[outcome_counts["data_year"].isin(years)]
            grouped = subset.groupby(EDUCATION_COLUMN, as_index=False, dropna=False)[
                ["n_births", "n_events"]
            ].sum()
            reference = grouped.loc[grouped[EDUCATION_COLUMN].astype(str) == EDUCATION_REFERENCE]
            ref_births = int(reference["n_births"].sum()) if len(reference) else 0
            ref_events = int(reference["n_events"].sum()) if len(reference) else 0
            ref_rate = ref_events / ref_births if ref_births else float("nan")
            for record in grouped.itertuples(index=False):
                code = str(record.mother_education)
                births = int(record.n_births)
                events = int(record.n_events)
                rate = events / births if births else float("nan")
                rows.append(
                    {
                        "outcome": outcome,
                        "partition": partition,
                        "mother_education": code,
                        "education_label_en": EDUCATION_LABELS_EN.get(code, ""),
                        "education_label_vi": EDUCATION_LABELS_VI.get(code, ""),
                        "n_births": births,
                        "n_events": events,
                        "observed_rate": rate,
                        "risk_difference_pp": 100.0 * (rate - ref_rate)
                        if births and ref_births
                        else pd.NA,
                    }
                )
    return pd.DataFrame(rows)


def rates_by_age(counts: pd.DataFrame) -> pd.DataFrame:
    """Observed rates by the original age code. Codes 12 and 50 stay capped."""
    rows: list[dict[str, object]] = []
    for outcome in OUTCOMES:
        outcome_counts = _outcome(counts, outcome)
        for partition, years in PARTITION_YEARS.items():
            subset = outcome_counts.loc[outcome_counts["data_year"].isin(years)]
            grouped = subset.groupby(AGE_COLUMN, as_index=False, dropna=False)[
                ["n_births", "n_events"]
            ].sum()
            center = grouped.loc[grouped[AGE_COLUMN].astype(int) == AGE_CENTER]
            center_births = int(center["n_births"].sum()) if len(center) else 0
            center_events = int(center["n_events"].sum()) if len(center) else 0
            center_rate = center_events / center_births if center_births else float("nan")
            for record in grouped.itertuples(index=False):
                age = int(record.mother_age_years)
                births = int(record.n_births)
                events = int(record.n_events)
                rate = events / births if births else float("nan")
                rows.append(
                    {
                        "outcome": outcome,
                        "partition": partition,
                        "mother_age_years": age,
                        "age_note": _age_note(age),
                        "n_births": births,
                        "n_events": events,
                        "observed_rate": rate,
                        "risk_difference_pp_vs_age_30": (
                            100.0 * (rate - center_rate) if births and center_births else pd.NA
                        ),
                    }
                )
    return pd.DataFrame(rows)


def write_table(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def _outcome(counts: pd.DataFrame, outcome: str) -> pd.DataFrame:
    if "outcome" not in counts.columns:
        return counts
    return counts.loc[counts["outcome"] == outcome]


def _small_pair(births: pd.Series, events: pd.Series) -> pd.Series:
    non_events = births - events
    return (
        births.lt(SMALL_CELL_THRESHOLD)
        | events.lt(SMALL_CELL_THRESHOLD)
        | non_events.lt(SMALL_CELL_THRESHOLD)
    ).fillna(False)


def _age_note(age: int) -> str:
    if age == 12:
        return "12 nghĩa là từ 12 tuổi trở xuống"
    if age == 50:
        return "50 nghĩa là từ 50 tuổi trở lên"
    return ""
