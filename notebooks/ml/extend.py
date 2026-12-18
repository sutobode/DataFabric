"""Extensions to the Member 5 age and education analysis (R2 statistics package).

Three additions, none of which changes the locked v1 results:

* ``year_trend.csv``: observed rates by year, Wilson intervals, and a per-year trend odds ratio.
* ``singleton_sensitivity.csv``: v1 refit on singleton births only and on multiple births only.
* ``age_shape.csv`` and ``model_comparison.csv``: a quadratic-in-age model (v2) against linear v1.

``is_singleton`` is used to split the rows. It is never a predictor. Descriptive association only.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.special import expit

from notebooks.ml.evaluate import calibration_bins, discrimination_scores
from notebooks.ml.export_tables import suppress_birth_counts, with_provenance, write_table
from notebooks.ml.logistic import (
    AdjustedFit,
    coefficients_frame,
    collapse_for_model,
    education_levels_from_train,
    fit_adjusted,
    fit_binomial,
    predict_probability,
)
from notebooks.ml.policy import (
    AGE_CENTER,
    AGE_COLUMN,
    DEFAULT_DATA_DIR,
    EDUCATION_COLUMN,
    EDUCATION_REFERENCE,
    INPUT_FILENAMES,
    INPUT_SHA256,
    MODEL_ADJUSTED,
    MODEL_ADJUSTED_MULTIPLE,
    MODEL_ADJUSTED_QUADRATIC,
    MODEL_ADJUSTED_SINGLETON,
    OUTCOME_OBSERVED,
    OUTCOMES,
    PARTITION_YEARS,
    READ_COLUMNS,
    RESULTS_DIR,
    TERM_AGE,
    TERM_AGE_SQ,
    TERM_INTERCEPT,
    TRAIN_YEARS,
    assert_predictors_allowed,
    format_years,
)
from notebooks.ml.prepare import aggregate_counts, normalize_frame, verify_sha256

SINGLETON_COLUMN = "is_singleton"
SCOPES: tuple[str, ...] = ("all", "singleton", "multiple")
Z95 = 1.959963984540054


def wilson_interval(events: int, births: int) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if births <= 0:
        return (float("nan"), float("nan"))
    p = events / births
    denom = 1 + Z95**2 / births
    centre = (p + Z95**2 / (2 * births)) / denom
    half = Z95 * math.sqrt(p * (1 - p) / births + Z95**2 / (4 * births**2)) / denom
    return (centre - half, centre + half)


def _scope_mask(frame: pd.DataFrame, scope: str) -> pd.Series:
    single = frame[SINGLETON_COLUMN]
    if scope == "all":
        return pd.Series(True, index=frame.index)
    if scope == "singleton":
        return single.fillna(False).astype(bool)
    return (~single.fillna(True).astype(bool)) & single.notna()


def read_year_with_plurality(path: Path) -> pd.DataFrame:
    """Allowlisted columns plus ``is_singleton`` (stratifier only)."""
    raw = pd.read_parquet(path, columns=[*READ_COLUMNS, SINGLETON_COLUMN], engine="pyarrow")
    frame = normalize_frame(raw)
    frame[SINGLETON_COLUMN] = raw[SINGLETON_COLUMN].astype("boolean")
    return frame


def year_rows(frame: pd.DataFrame, year: int) -> list[dict[str, object]]:
    """Observed rate in the US cohort by scope, without the age or education filter."""
    rows: list[dict[str, object]] = []
    in_us = frame["in_us_total"].astype("boolean").fillna(False).astype(bool)
    for scope in SCOPES:
        scoped = frame.loc[in_us & _scope_mask(frame, scope)]
        for outcome in OUTCOMES:
            seen = scoped[OUTCOME_OBSERVED[outcome]].astype("boolean").fillna(False).astype(bool)
            seen &= scoped[outcome].notna()
            part = scoped.loc[seen]
            births = int(len(part))
            events = int(part[outcome].astype("boolean").astype("int64").sum())
            rows.append(
                {
                    "scope": scope,
                    "outcome": outcome,
                    "data_year": year,
                    "n_births": births,
                    "n_events": events,
                }
            )
    return rows


def trend_table(year_counts: pd.DataFrame) -> pd.DataFrame:
    """Per-year rates with Wilson intervals, plus one trend odds ratio per scope and outcome."""
    rows: list[dict[str, object]] = []
    for (scope, outcome), part in year_counts.groupby(["scope", "outcome"], sort=False):
        part = part.sort_values("data_year")
        for record in part.itertuples():
            low, high = wilson_interval(int(record.n_events), int(record.n_births))
            rows.append(
                {
                    "scope": scope,
                    "outcome": outcome,
                    "row_type": "year_rate",
                    "data_year": int(record.data_year),
                    "n_births": int(record.n_births),
                    "n_events": int(record.n_events),
                    "rate_pct": 100 * record.n_events / record.n_births,
                    "rate_ci_low_pct": 100 * low,
                    "rate_ci_high_pct": 100 * high,
                }
            )
        design = pd.DataFrame(
            {"const": 1.0, "year_since_2021": part["data_year"].to_numpy(dtype=float) - 2021.0}
        )
        endog = np.column_stack(
            [
                part["n_events"].to_numpy(float),
                (part["n_births"] - part["n_events"]).to_numpy(float),
            ]
        )
        fit = sm.GLM(endog, design, family=sm.families.Binomial()).fit()
        low, high = fit.conf_int().loc["year_since_2021"]
        rows.append(
            {
                "scope": scope,
                "outcome": outcome,
                "row_type": "trend_or_per_year",
                "data_year": pd.NA,
                "n_births": int(part["n_births"].sum()),
                "n_events": int(part["n_events"].sum()),
                "odds_ratio": math.exp(fit.params["year_since_2021"]),
                "or_ci_low": math.exp(low),
                "or_ci_high": math.exp(high),
                "p_value": float(fit.pvalues["year_since_2021"]),
            }
        )
    return pd.DataFrame(rows)


def quadratic_design(counts: pd.DataFrame, levels: tuple[str, ...]) -> pd.DataFrame:
    """Intercept, age, age squared (both centred and scaled to decades) and education dummies."""
    age = (counts[AGE_COLUMN].astype(float).to_numpy() - float(AGE_CENTER)) / 10.0
    codes = counts[EDUCATION_COLUMN].astype(str).to_numpy()
    columns: dict[str, np.ndarray] = {
        TERM_INTERCEPT: np.ones(len(counts)),
        TERM_AGE: age,
        TERM_AGE_SQ: age**2,
    }
    for code in levels:
        columns[f"education_{code}"] = (codes == code).astype(float)
    design = pd.DataFrame(columns, index=counts.index)
    assert_predictors_allowed(list(design.columns))
    return design


def fit_quadratic(counts: pd.DataFrame, outcome: str) -> tuple[object, tuple[str, ...]]:
    """Fit v2 on the training years only."""
    part = counts.loc[(counts["outcome"] == outcome) & counts["data_year"].isin(TRAIN_YEARS)]
    levels = education_levels_from_train(part)
    collapsed = collapse_for_model(part)
    design = quadratic_design(collapsed, levels)
    return fit_binomial(design, collapsed["n_events"], collapsed["n_births"]), levels


def _predict_linear(counts: pd.DataFrame, fit: AdjustedFit) -> np.ndarray:
    return predict_probability(counts, fit)


def model_comparison(counts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compare v1 (linear age) with v2 (quadratic age). Later years are scored, never refit."""
    metrics: list[dict[str, object]] = []
    shape: list[pd.DataFrame] = []
    coefs: list[pd.DataFrame] = []
    for outcome in OUTCOMES:
        sub = counts.loc[counts["outcome"] == outcome]
        linear = fit_adjusted(sub, outcome, drop_imputed_age=False, model_id=MODEL_ADJUSTED)
        quad, levels = fit_quadratic(counts, outcome)
        quad_terms = list(quad.params.index)
        bounds = quad.conf_int()
        for term in quad_terms:
            coefs.append(
                pd.DataFrame(
                    [
                        {
                            "model_id": MODEL_ADJUSTED_QUADRATIC,
                            "outcome": outcome,
                            "term": term,
                            "coef": float(quad.params[term]),
                            "odds_ratio": math.exp(float(quad.params[term])),
                            "or_ci_low": math.exp(float(bounds.loc[term].iloc[0])),
                            "or_ci_high": math.exp(float(bounds.loc[term].iloc[1])),
                            "p_value": float(quad.pvalues[term]),
                        }
                    ]
                )
            )
        for model_id, predict in (
            (MODEL_ADJUSTED, lambda cells, fit=linear: _predict_linear(cells, fit)),
            (
                MODEL_ADJUSTED_QUADRATIC,
                lambda cells, q=quad, lv=levels: expit(
                    quadratic_design(cells, lv).to_numpy(float) @ q.params.to_numpy(float)
                ),
            ),
        ):
            for partition, years in PARTITION_YEARS.items():
                cells = collapse_for_model(sub.loc[sub["data_year"].isin(years)])
                cells = cells.loc[
                    cells[EDUCATION_COLUMN]
                    .astype(str)
                    .isin(set(linear.train_education_levels) | {EDUCATION_REFERENCE})
                ]
                pred = np.asarray(predict(cells), dtype=float)
                births = cells["n_births"].to_numpy()
                events = cells["n_events"].to_numpy()
                disc = discrimination_scores(births, events, pred)
                _bins, mae = calibration_bins(births, events, pred)
                metrics.append(
                    {
                        "model_id": model_id,
                        "outcome": outcome,
                        "partition": partition,
                        "data_years": format_years(years),
                        "n_births": int(births.sum()),
                        "n_events": int(events.sum()),
                        "roc_auc": disc["roc_auc"],
                        "average_precision": disc["average_precision"],
                        "calibration_mae": mae,
                        "mean_predicted": float(np.average(pred, weights=births)),
                        "observed_rate": float(events.sum() / births.sum()),
                    }
                )
                if partition == "train":
                    by_age = (
                        cells.assign(_p=pred * births)
                        .groupby(AGE_COLUMN)
                        .agg(
                            n_births=("n_births", "sum"),
                            n_events=("n_events", "sum"),
                            _p=("_p", "sum"),
                        )
                    )
                    by_age["fitted_rate"] = by_age["_p"] / by_age["n_births"]
                    by_age = by_age.drop(columns="_p").reset_index()
                    by_age.insert(0, "model_id", model_id)
                    by_age.insert(0, "outcome", outcome)
                    shape.append(by_age)
    return pd.DataFrame(metrics), pd.concat(shape, ignore_index=True), pd.concat(coefs)


def sensitivity_tables(counts_by_scope: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Refit v1 within singleton and within multiple births."""
    frames: list[pd.DataFrame] = []
    model_ids = {"singleton": MODEL_ADJUSTED_SINGLETON, "multiple": MODEL_ADJUSTED_MULTIPLE}
    for scope, counts in counts_by_scope.items():
        for outcome in OUTCOMES:
            sub = counts.loc[counts["outcome"] == outcome]
            fit = fit_adjusted(sub, outcome, drop_imputed_age=False, model_id=model_ids[scope])
            frame = coefficients_frame(fit)
            frame.insert(2, "scope", scope)
            frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def run(data_dir: Path, results_dir: Path) -> None:
    for year, filename in INPUT_FILENAMES.items():
        verify_sha256(data_dir / filename, INPUT_SHA256[year])
    year_rows_all: list[dict[str, object]] = []
    scope_counts: dict[str, list[pd.DataFrame]] = {scope: [] for scope in SCOPES}
    for year, filename in INPUT_FILENAMES.items():
        print(f"Reading {filename}", flush=True)
        frame = read_year_with_plurality(data_dir / filename)
        year_rows_all.extend(year_rows(frame, year))
        for scope in SCOPES:
            sub = frame.loc[_scope_mask(frame, scope)]
            for outcome in OUTCOMES:
                scope_counts[scope].append(aggregate_counts(sub, outcome))
        del frame
    counts = {scope: pd.concat(parts, ignore_index=True) for scope, parts in scope_counts.items()}
    trend = trend_table(pd.DataFrame(year_rows_all))
    metrics, shape, quad_coefs = model_comparison(counts["all"])
    sensitivity = sensitivity_tables({k: counts[k] for k in ("singleton", "multiple")})
    outputs = {
        "year_trend.csv": suppress_birth_counts(trend),
        "singleton_sensitivity.csv": suppress_birth_counts(sensitivity),
        "model_comparison.csv": suppress_birth_counts(
            metrics,
            rate_columns=(
                "roc_auc",
                "average_precision",
                "calibration_mae",
                "mean_predicted",
                "observed_rate",
            ),
        ),
        "age_shape.csv": suppress_birth_counts(shape, rate_columns=("fitted_rate",)),
        "quadratic_coefficients.csv": quad_coefs,
    }
    for name, table in outputs.items():
        out = with_provenance(table) if "suppressed" in table.columns else table
        write_table(out, results_dir / name)
        print(f"Wrote {results_dir / name}", flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Member 5 extensions on the R2 package")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    run(args.data_dir, args.results_dir)


if __name__ == "__main__":
    main()
