"""Adjusted logistic regression on age-by-education birth counts."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.special import expit
from statsmodels.genmod.generalized_linear_model import GLMResults

from notebooks.ml.policy import (
    AGE_CENTER,
    AGE_COLUMN,
    AGE_IMPUTED_STATUS,
    AGE_STATUS_COLUMN,
    EDUCATION_COLUMN,
    EDUCATION_LABELS_EN,
    EDUCATION_LABELS_VI,
    EDUCATION_LEVELS,
    EDUCATION_REFERENCE,
    MODEL_ADJUSTED,
    TERM_AGE,
    TERM_INTERCEPT,
    TRAIN_YEARS,
    assert_predictors_allowed,
)


@dataclass(frozen=True)
class AdjustedFit:
    """Coefficients estimated on the training years only."""

    model_id: str
    outcome: str
    analysis_set: str
    drop_imputed_age: bool
    terms: tuple[str, ...]
    params: tuple[tuple[str, float], ...]
    ci_low: tuple[tuple[str, float], ...]
    ci_high: tuple[tuple[str, float], ...]
    p_values: tuple[tuple[str, float], ...]
    train_education_levels: tuple[str, ...]
    n_births: int
    n_events: int

    def param(self, term: str) -> float:
        return dict(self.params)[term]

    def odds_ratio(self, term: str) -> float:
        return math.exp(self.param(term))


def education_levels_from_train(counts: pd.DataFrame) -> tuple[str, ...]:
    """Non-reference education codes present in the training years."""
    train = counts.loc[counts["data_year"].isin(TRAIN_YEARS)]
    present = set(train[EDUCATION_COLUMN].astype(str))
    return tuple(
        code for code in EDUCATION_LEVELS if code != EDUCATION_REFERENCE and code in present
    )


def design_matrix(counts: pd.DataFrame, levels: Sequence[str]) -> pd.DataFrame:
    """Build the allowlisted design. Unknown education codes are rejected."""
    codes = counts[EDUCATION_COLUMN].astype(str)
    allowed = set(levels) | {EDUCATION_REFERENCE}
    unknown = sorted(set(codes) - allowed)
    if unknown:
        raise ValueError(
            "Education codes were not learned on the training years: " + ", ".join(unknown)
        )
    columns: dict[str, np.ndarray] = {
        TERM_INTERCEPT: np.ones(len(counts), dtype=float),
        TERM_AGE: counts[AGE_COLUMN].astype(float).to_numpy() - float(AGE_CENTER),
    }
    for code in levels:
        if code == EDUCATION_REFERENCE or code not in EDUCATION_LEVELS:
            raise ValueError(f"Education level {code} cannot be a dummy column")
        columns[f"education_{code}"] = (codes.to_numpy() == code).astype(float)
    design = pd.DataFrame(columns, index=counts.index)
    assert_predictors_allowed(list(design.columns))
    return design


def select_analysis_counts(
    counts: pd.DataFrame,
    *,
    drop_imputed_age: bool,
    levels: Sequence[str],
) -> tuple[pd.DataFrame, int]:
    """Drop the sensitivity rows and any education code that was absent from training."""
    working = counts
    if drop_imputed_age:
        status = working[AGE_STATUS_COLUMN].astype("string")
        working = working.loc[status != AGE_IMPUTED_STATUS]
    allowed = set(levels) | {EDUCATION_REFERENCE}
    known = working[EDUCATION_COLUMN].astype(str).isin(allowed)
    dropped = int(working.loc[~known, "n_births"].sum()) if len(working) else 0
    return working.loc[known].copy(), dropped


def collapse_for_model(counts: pd.DataFrame) -> pd.DataFrame:
    """Sum births across year and age status so each age-education cell is one row."""
    keys = [AGE_COLUMN, EDUCATION_COLUMN]
    if counts.empty:
        return counts.loc[:, [*keys, "n_births", "n_events"]].copy()
    return counts.groupby(keys, as_index=False, dropna=False)[["n_births", "n_events"]].sum()


def fit_binomial(design: pd.DataFrame, n_events: pd.Series, n_births: pd.Series) -> GLMResults:
    """Fit a binomial GLM on successes and failures. Weights are the cell counts."""
    assert_predictors_allowed(list(design.columns))
    events = n_events.to_numpy(dtype=float)
    births = n_births.to_numpy(dtype=float)
    failures = births - events
    if np.any(births <= 0) or np.any(events < 0) or np.any(failures < 0):
        raise ValueError("Invalid binomial counts")
    endog = np.column_stack([events, failures])
    model = sm.GLM(endog, design, family=sm.families.Binomial())
    result = model.fit(maxiter=100, disp=False)
    if not bool(result.converged):
        raise RuntimeError("Binomial GLM did not converge")
    return result


def fit_adjusted(
    counts: pd.DataFrame,
    outcome: str,
    *,
    drop_imputed_age: bool,
    model_id: str = MODEL_ADJUSTED,
) -> AdjustedFit:
    """Fit age and education together on 2021-2022. Later years are not used."""
    working = _outcome_rows(counts, outcome)
    if drop_imputed_age:
        status = working[AGE_STATUS_COLUMN].astype("string")
        working = working.loc[status != AGE_IMPUTED_STATUS]
    train = working.loc[working["data_year"].isin(TRAIN_YEARS)]
    levels = education_levels_from_train(train)
    if EDUCATION_REFERENCE not in set(train[EDUCATION_COLUMN].astype(str)):
        raise ValueError("Training rows do not contain the reference education code")
    train_known, dropped = select_analysis_counts(train, drop_imputed_age=False, levels=levels)
    if dropped:
        raise ValueError("Training rows contain an education code outside the locked levels")
    collapsed = collapse_for_model(train_known)
    design = design_matrix(collapsed, levels)
    result = fit_binomial(design, collapsed["n_events"], collapsed["n_births"])
    terms = tuple(design.columns)
    params = result.params
    bounds = result.conf_int(alpha=0.05)
    p_values = result.pvalues
    return AdjustedFit(
        model_id=model_id,
        outcome=outcome,
        analysis_set="valid_age_only" if drop_imputed_age else "primary",
        drop_imputed_age=drop_imputed_age,
        terms=terms,
        params=tuple((term, float(params[term])) for term in terms),
        ci_low=tuple((term, float(bounds.loc[term].iloc[0])) for term in terms),
        ci_high=tuple((term, float(bounds.loc[term].iloc[1])) for term in terms),
        p_values=tuple((term, float(p_values[term])) for term in terms),
        train_education_levels=levels,
        n_births=int(collapsed["n_births"].sum()),
        n_events=int(collapsed["n_events"].sum()),
    )


def predict_probability(counts: pd.DataFrame, fit: AdjustedFit) -> np.ndarray:
    """Score cells with the training coefficients. This does not refit."""
    design = design_matrix(counts, fit.train_education_levels)
    beta = np.array([dict(fit.params)[term] for term in design.columns], dtype=float)
    return np.asarray(expit(design.to_numpy(dtype=float) @ beta), dtype=float)


def coefficients_frame(fit: AdjustedFit) -> pd.DataFrame:
    """One row per term, with odds ratios and 95% confidence limits."""
    low = dict(fit.ci_low)
    high = dict(fit.ci_high)
    p_values = dict(fit.p_values)
    rows: list[dict[str, object]] = []
    for term in fit.terms:
        rows.append(
            {
                "model_id": fit.model_id,
                "outcome": fit.outcome,
                "analysis_set": fit.analysis_set,
                "term": term,
                "term_label": _term_label(term),
                "estimate_role": "baseline_odds" if term == TERM_INTERCEPT else "odds_ratio",
                "coef": fit.param(term),
                "odds_ratio": fit.odds_ratio(term),
                "or_ci_low": math.exp(low[term]),
                "or_ci_high": math.exp(high[term]),
                "p_value": p_values[term],
                "n_births": fit.n_births,
                "n_events": fit.n_events,
                "n_level_births": fit.n_births,
                "n_level_events": fit.n_events,
                "n_reference_births": pd.NA,
                "n_reference_events": pd.NA,
            }
        )
    return pd.DataFrame(rows)


def _outcome_rows(counts: pd.DataFrame, outcome: str) -> pd.DataFrame:
    if "outcome" not in counts.columns:
        return counts
    return counts.loc[counts["outcome"] == outcome].copy()


def _term_label(term: str) -> str:
    if term == TERM_INTERCEPT:
        return "Odds tại 30 tuổi, học vấn mốc (tốt nghiệp THPT hoặc GED)"
    if term == TERM_AGE:
        return "Thêm một tuổi (mốc đọc là 30 tuổi)"
    code = term.removeprefix("education_")
    label = EDUCATION_LABELS_VI.get(code, EDUCATION_LABELS_EN.get(code, code))
    return f"Học vấn so với tốt nghiệp THPT: {label}"
