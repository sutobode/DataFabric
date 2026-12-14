"""Unadjusted associations for age and for education, fit on the training years."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from notebooks.ml.logistic import collapse_for_model, education_levels_from_train, fit_binomial
from notebooks.ml.policy import (
    AGE_CENTER,
    AGE_COLUMN,
    EDUCATION_COLUMN,
    EDUCATION_LABELS_VI,
    EDUCATION_REFERENCE,
    MODEL_CRUDE_AGE,
    MODEL_CRUDE_EDUCATION,
    TERM_AGE,
    TERM_INTERCEPT,
    TRAIN_YEARS,
)

Z95 = 1.959963984540054


def crude_effects(counts: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Odds ratios and risk differences for age alone and for education alone."""
    working = (
        counts.loc[counts["outcome"] == outcome].copy()
        if "outcome" in counts.columns
        else counts.copy()
    )
    train = working.loc[working["data_year"].isin(TRAIN_YEARS)]
    rows = [_age_row(train, outcome), *_education_rows(train, outcome)]
    return pd.DataFrame(rows)


def age_risk_difference(
    intercept: float, slope: float, covariance: np.ndarray
) -> tuple[float, float, float]:
    """Risk difference in percentage points for one year of age at the centering age."""
    p0 = _expit(intercept)
    p1 = _expit(intercept + slope)
    difference = p1 - p0
    gradient = np.array(
        [p1 * (1.0 - p1) - p0 * (1.0 - p0), p1 * (1.0 - p1)],
        dtype=float,
    )
    variance = float(gradient @ covariance @ gradient)
    standard_error = math.sqrt(max(variance, 0.0))
    return (
        100.0 * difference,
        100.0 * (difference - Z95 * standard_error),
        100.0 * (difference + Z95 * standard_error),
    )


def _age_row(train: pd.DataFrame, outcome: str) -> dict[str, object]:
    collapsed = train.groupby(AGE_COLUMN, as_index=False, dropna=False)[
        ["n_births", "n_events"]
    ].sum()
    if collapsed[AGE_COLUMN].nunique() < 2:
        raise ValueError("Crude age model needs at least two ages")
    age_centered = collapsed[AGE_COLUMN].astype(float) - float(AGE_CENTER)
    design = pd.DataFrame({TERM_INTERCEPT: 1.0, TERM_AGE: age_centered.to_numpy()})
    result = fit_binomial(design, collapsed["n_events"], collapsed["n_births"])
    covariance = (
        result.cov_params().loc[[TERM_INTERCEPT, TERM_AGE], [TERM_INTERCEPT, TERM_AGE]].to_numpy()
    )
    risk_difference, rd_low, rd_high = age_risk_difference(
        float(result.params[TERM_INTERCEPT]),
        float(result.params[TERM_AGE]),
        covariance,
    )
    births = int(collapsed["n_births"].sum())
    events = int(collapsed["n_events"].sum())
    bounds = result.conf_int(alpha=0.05)
    return {
        "model_id": MODEL_CRUDE_AGE,
        "outcome": outcome,
        "analysis_set": "primary",
        "term": TERM_AGE,
        "term_label": "Thêm một tuổi, chưa điều chỉnh học vấn (mốc đọc là 30 tuổi)",
        "education_code": pd.NA,
        "estimate_role": "odds_ratio",
        "coef": float(result.params[TERM_AGE]),
        "odds_ratio": math.exp(float(result.params[TERM_AGE])),
        "or_ci_low": math.exp(float(bounds.loc[TERM_AGE].iloc[0])),
        "or_ci_high": math.exp(float(bounds.loc[TERM_AGE].iloc[1])),
        "p_value": float(result.pvalues[TERM_AGE]),
        "risk_difference_pp": risk_difference,
        "rd_ci_low": rd_low,
        "rd_ci_high": rd_high,
        "n_births": births,
        "n_events": events,
        "n_level_births": births,
        "n_level_events": events,
        "n_reference_births": pd.NA,
        "n_reference_events": pd.NA,
    }


def _education_rows(train: pd.DataFrame, outcome: str) -> list[dict[str, object]]:
    collapsed = collapse_for_model(train)
    by_code = collapsed.groupby(EDUCATION_COLUMN, as_index=False, dropna=False)[
        ["n_births", "n_events"]
    ].sum()
    by_code[EDUCATION_COLUMN] = by_code[EDUCATION_COLUMN].astype(str)
    reference = by_code.loc[by_code[EDUCATION_COLUMN] == EDUCATION_REFERENCE]
    if reference.empty:
        raise ValueError("Crude education model is missing the reference code")
    ref_births = int(reference["n_births"].iloc[0])
    ref_events = int(reference["n_events"].iloc[0])
    levels = education_levels_from_train(train)
    births = int(by_code["n_births"].sum())
    events = int(by_code["n_events"].sum())
    rows = [
        _education_reference_row(outcome, births, events, ref_births, ref_events),
    ]
    lookup = by_code.set_index(EDUCATION_COLUMN)
    for code in levels:
        level_births = int(lookup.loc[code, "n_births"])
        level_events = int(lookup.loc[code, "n_events"])
        log_odds, odds_ratio, or_low, or_high, p_value = _woolf_odds_ratio(
            level_events, level_births, ref_events, ref_births
        )
        risk_difference, rd_low, rd_high = _proportion_diff_ci(
            level_events, level_births, ref_events, ref_births
        )
        rows.append(
            {
                "model_id": MODEL_CRUDE_EDUCATION,
                "outcome": outcome,
                "analysis_set": "primary",
                "term": f"education_{code}",
                "term_label": (
                    "Học vấn so với tốt nghiệp THPT, chưa điều chỉnh tuổi: "
                    f"{EDUCATION_LABELS_VI[code]}"
                ),
                "education_code": code,
                "estimate_role": "odds_ratio",
                "coef": log_odds,
                "odds_ratio": odds_ratio,
                "or_ci_low": or_low,
                "or_ci_high": or_high,
                "p_value": p_value,
                "risk_difference_pp": risk_difference,
                "rd_ci_low": rd_low,
                "rd_ci_high": rd_high,
                "n_births": births,
                "n_events": events,
                "n_level_births": level_births,
                "n_level_events": level_events,
                "n_reference_births": ref_births,
                "n_reference_events": ref_events,
            }
        )
    return rows


def _education_reference_row(
    outcome: str,
    births: int,
    events: int,
    ref_births: int,
    ref_events: int,
) -> dict[str, object]:
    return {
        "model_id": MODEL_CRUDE_EDUCATION,
        "outcome": outcome,
        "analysis_set": "primary",
        "term": f"education_{EDUCATION_REFERENCE}",
        "term_label": "Nhóm mốc học vấn: tốt nghiệp THPT hoặc GED",
        "education_code": EDUCATION_REFERENCE,
        "estimate_role": "reference",
        "coef": 0.0,
        "odds_ratio": 1.0,
        "or_ci_low": pd.NA,
        "or_ci_high": pd.NA,
        "p_value": pd.NA,
        "risk_difference_pp": 0.0,
        "rd_ci_low": pd.NA,
        "rd_ci_high": pd.NA,
        "n_births": births,
        "n_events": events,
        "n_level_births": ref_births,
        "n_level_events": ref_events,
        "n_reference_births": ref_births,
        "n_reference_events": ref_events,
    }


def _woolf_odds_ratio(
    events_a: int,
    births_a: int,
    events_b: int,
    births_b: int,
) -> tuple[float, float, float, float, float]:
    """Log odds ratio, odds ratio, 95% limits, and two-sided p-value for two groups."""
    non_events_a = births_a - events_a
    non_events_b = births_b - events_b
    if min(events_a, non_events_a, events_b, non_events_b) <= 0:
        raise ValueError("Odds ratio needs events and non-events in both education groups")
    log_odds = math.log((events_a / non_events_a) / (events_b / non_events_b))
    standard_error = math.sqrt(1 / events_a + 1 / non_events_a + 1 / events_b + 1 / non_events_b)
    odds_ratio = math.exp(log_odds)
    p_value = math.erfc(abs(log_odds / standard_error) / math.sqrt(2.0))
    return (
        log_odds,
        odds_ratio,
        math.exp(log_odds - Z95 * standard_error),
        math.exp(log_odds + Z95 * standard_error),
        p_value,
    )


def _proportion_diff_ci(
    events_a: int,
    births_a: int,
    events_b: int,
    births_b: int,
) -> tuple[float, float, float]:
    rate_a = events_a / births_a
    rate_b = events_b / births_b
    difference = rate_a - rate_b
    variance = rate_a * (1.0 - rate_a) / births_a + rate_b * (1.0 - rate_b) / births_b
    standard_error = math.sqrt(max(variance, 0.0))
    return (
        100.0 * difference,
        100.0 * (difference - Z95 * standard_error),
        100.0 * (difference + Z95 * standard_error),
    )


def _expit(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)
