"""Unit tests for the Member 5 extensions (trend, plurality split, quadratic age)."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from notebooks.ml import extend
from notebooks.ml.policy import assert_predictors_allowed


def test_wilson_interval_brackets_the_rate() -> None:
    low, high = extend.wilson_interval(100, 1000)
    assert low < 0.1 < high
    assert 0.08 < low and high < 0.125


def test_wilson_interval_handles_empty() -> None:
    low, high = extend.wilson_interval(0, 0)
    assert math.isnan(low) and math.isnan(high)


def test_scope_mask_keeps_missing_plurality_out_of_both_strata() -> None:
    frame = pd.DataFrame({"is_singleton": pd.array([True, False, None], dtype="boolean")})
    assert extend._scope_mask(frame, "singleton").tolist() == [True, False, False]
    assert extend._scope_mask(frame, "multiple").tolist() == [False, True, False]
    assert extend._scope_mask(frame, "all").tolist() == [True, True, True]


def test_trend_table_flat_series_has_unit_odds_ratio() -> None:
    rows = [
        {
            "scope": "all",
            "outcome": "is_preterm",
            "data_year": y,
            "n_births": 1_000_000,
            "n_events": 100_000 + 50 * (y - 2021) - 75,
        }
        for y in (2021, 2022, 2023, 2024)
    ]
    table = extend.trend_table(pd.DataFrame(rows))
    trend = table.loc[table["row_type"] == "trend_or_per_year"].iloc[0]
    assert trend["odds_ratio"] == pytest.approx(1.0, abs=1e-3)
    assert (table["row_type"] == "year_rate").sum() == 4


def test_quadratic_design_is_allowlisted_and_centred() -> None:
    counts = pd.DataFrame(
        {
            "mother_age_years": [20, 30, 40],
            "mother_education": ["3", "6", "1"],
            "n_births": [10, 10, 10],
            "n_events": [1, 1, 1],
        }
    )
    design = extend.quadratic_design(counts, ("1", "6"))
    assert design["age_centered"].tolist() == [-1.0, 0.0, 1.0]
    assert design["age_centered_sq"].tolist() == [1.0, 0.0, 1.0]
    assert_predictors_allowed(list(design.columns))


def test_singleton_flag_is_never_a_predictor() -> None:
    with pytest.raises(ValueError):
        assert_predictors_allowed(["intercept", "is_singleton"])
