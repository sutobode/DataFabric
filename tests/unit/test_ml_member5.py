"""Member 5 policy tests on synthetic rows. They do not read the handoff parquet files."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from notebooks.ml.associate import crude_effects
from notebooks.ml.evaluate import calibration_bins, discrimination_scores, evaluate_fit
from notebooks.ml.export_tables import suppress_birth_counts, suppress_effect_rows
from notebooks.ml.logistic import (
    design_matrix,
    education_levels_from_train,
    fit_adjusted,
    select_analysis_counts,
)
from notebooks.ml.policy import (
    EVALUATION_YEARS,
    FORBIDDEN_COLUMNS,
    MODEL_ADJUSTED,
    MODEL_ADJUSTED_VALID_AGE,
    READ_COLUMNS,
    TRAIN_YEARS,
    VALIDATION_YEARS,
    assert_predictors_allowed,
)
from notebooks.ml.prepare import aggregate_counts, exclusion_counts, verify_sha256
from transform.jobs.stat_contract import validate_temporal_plan


def birth_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "data_year": 2021,
        "in_us_total": True,
        "mother_age_years": 30,
        "mother_age_status": "valid",
        "is_mother_age_eligible": True,
        "mother_education": "3",
        "mother_education_status": "valid",
        "is_education_eligible": True,
        "is_preterm": False,
        "is_preterm_observed": True,
        "is_lbw": False,
        "is_lbw_observed": True,
    }
    row.update(overrides)
    return row


def count_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "outcome": "is_preterm",
        "data_year": 2021,
        "mother_age_years": 30,
        "mother_education": "3",
        "mother_age_status": "valid",
        "n_births": 100,
        "n_events": 10,
    }
    row.update(overrides)
    return row


def test_null_outcome_is_not_coded_as_a_negative() -> None:
    frame = pd.DataFrame(
        [
            birth_row(is_preterm=None, is_preterm_observed=False),
            birth_row(is_preterm=True, is_preterm_observed=True),
        ]
    )
    counts = aggregate_counts(frame, "is_preterm")
    excluded = exclusion_counts(frame, "is_preterm")
    assert int(counts["n_births"].sum()) == 1
    assert int(counts["n_events"].sum()) == 1
    assert int(excluded.loc[0, "outcome_unobserved"]) == 1
    assert int(excluded.loc[0, "included"]) == 1


def test_ineligible_education_with_a_code_is_excluded() -> None:
    frame = pd.DataFrame(
        [
            birth_row(
                mother_education="4",
                mother_education_status="not_reported",
                is_education_eligible=False,
                is_preterm=True,
            )
        ]
    )
    excluded = exclusion_counts(frame, "is_preterm")
    assert int(excluded.loc[0, "education_ineligible"]) == 1
    assert int(excluded.loc[0, "included"]) == 0
    assert aggregate_counts(frame, "is_preterm").empty


def test_unknown_education_code_is_excluded_even_if_flagged_eligible() -> None:
    frame = pd.DataFrame(
        [
            birth_row(
                mother_education="9", mother_education_status="unknown", is_education_eligible=True
            )
        ]
    )
    excluded = exclusion_counts(frame, "is_preterm")
    assert int(excluded.loc[0, "education_ineligible"]) == 1
    assert aggregate_counts(frame, "is_preterm").empty


def test_one_outcome_does_not_require_the_other() -> None:
    frame = pd.DataFrame(
        [birth_row(is_preterm=True, is_preterm_observed=True, is_lbw=None, is_lbw_observed=False)]
    )
    assert int(aggregate_counts(frame, "is_preterm")["n_births"].sum()) == 1
    assert aggregate_counts(frame, "is_lbw").empty


def test_missing_age_is_not_replaced_with_the_center() -> None:
    frame = pd.DataFrame(
        [
            birth_row(
                mother_age_years=None, is_mother_age_eligible=False, mother_age_status="unknown"
            ),
            birth_row(mother_age_years=22),
        ]
    )
    counts = aggregate_counts(frame, "is_preterm")
    assert counts["mother_age_years"].tolist() == [22]


def test_repeated_rows_are_both_counted() -> None:
    frame = pd.DataFrame([birth_row(is_preterm=True), birth_row(is_preterm=False)])
    counts = aggregate_counts(frame, "is_preterm")
    assert int(counts["n_births"].sum()) == 2
    assert int(counts["n_events"].sum()) == 1


def test_exclusion_reasons_cover_every_row() -> None:
    frame = pd.DataFrame(
        [
            birth_row(),
            birth_row(in_us_total=False),
            birth_row(is_preterm=None, is_preterm_observed=False),
            birth_row(mother_age_years=None, is_mother_age_eligible=False),
            birth_row(is_education_eligible=False),
        ]
    )
    excluded = exclusion_counts(frame, "is_preterm").iloc[0]
    covered = sum(
        int(excluded[reason])
        for reason in (
            "not_us_total",
            "outcome_unobserved",
            "age_ineligible",
            "education_ineligible",
            "included",
        )
    )
    assert covered == int(excluded["n_rows"]) == 5
    assert int(excluded["included"]) == 1


def test_education_code_with_decimal_text_is_normalized() -> None:
    counts = aggregate_counts(pd.DataFrame([birth_row(mother_education="3.0")]), "is_preterm")
    assert counts.loc[0, "mother_education"] == "3"


def test_forbidden_columns_and_raw_fields_are_rejected() -> None:
    with pytest.raises(ValueError, match="Forbidden"):
        assert_predictors_allowed(["age_centered", "is_lbw"])
    with pytest.raises(ValueError, match="Forbidden"):
        assert_predictors_allowed(["gestational_age_status"])
    with pytest.raises(ValueError, match="Forbidden"):
        assert_predictors_allowed(["mother_age_years"])
    assert "is_preterm" in READ_COLUMNS
    assert "is_preterm" in FORBIDDEN_COLUMNS


def test_design_matrix_uses_only_train_education_codes() -> None:
    counts = pd.DataFrame(
        [
            count_row(data_year=2021, mother_education="1"),
            count_row(data_year=2021, mother_education="3"),
            count_row(data_year=2024, mother_education="8", n_births=50, n_events=10),
        ]
    )
    levels = education_levels_from_train(counts)
    assert levels == ("1",)
    design = design_matrix(counts.loc[counts["data_year"] == 2021], levels)
    assert set(design.columns) == {"intercept", "age_centered", "education_1"}
    assert set(design.columns).isdisjoint(FORBIDDEN_COLUMNS)
    with pytest.raises(ValueError, match="not learned"):
        design_matrix(counts.loc[counts["mother_education"] == "8"], levels)
    selected, dropped = select_analysis_counts(counts, drop_imputed_age=False, levels=levels)
    assert dropped == 50
    assert set(selected["mother_education"].astype(str)) <= {"1", "3"}


def test_year_partitions_are_disjoint_and_ordered() -> None:
    validate_temporal_plan(list(TRAIN_YEARS), list(VALIDATION_YEARS), list(EVALUATION_YEARS))
    assert set(TRAIN_YEARS).isdisjoint(VALIDATION_YEARS)
    assert set(VALIDATION_YEARS).isdisjoint(EVALUATION_YEARS)
    assert set(TRAIN_YEARS).isdisjoint(EVALUATION_YEARS)
    assert max(TRAIN_YEARS) < min(VALIDATION_YEARS)
    assert max(VALIDATION_YEARS) < min(EVALUATION_YEARS)


def test_small_birth_counts_are_hidden() -> None:
    frame = pd.DataFrame(
        [
            {"n_births": 9, "n_events": 2, "observed_rate": 0.2},
            {"n_births": 100, "n_events": 4, "observed_rate": 0.04},
            {"n_births": 100, "n_events": 40, "observed_rate": 0.4},
        ]
    )
    hidden = suppress_birth_counts(frame, rate_columns=("observed_rate",))
    assert pd.isna(hidden.loc[0, "n_births"])
    assert pd.isna(hidden.loc[0, "observed_rate"])
    assert hidden.loc[1, "n_births"] == 100
    assert pd.isna(hidden.loc[1, "n_events"])
    assert pd.isna(hidden.loc[1, "observed_rate"])
    assert hidden.loc[2, "n_events"] == 40
    assert hidden.loc[2, "observed_rate"] == pytest.approx(0.4)
    assert hidden["suppressed"].tolist() == [True, True, False]


def test_small_support_hides_the_odds_ratio() -> None:
    frame = pd.DataFrame(
        [
            {
                "n_births": 100,
                "n_events": 40,
                "n_level_births": 5,
                "n_level_events": 1,
                "n_reference_births": 100,
                "n_reference_events": 40,
                "odds_ratio": 2.0,
                "risk_difference_pp": 5.0,
            }
        ]
    )
    hidden = suppress_effect_rows(frame)
    assert pd.isna(hidden.loc[0, "odds_ratio"])
    assert pd.isna(hidden.loc[0, "risk_difference_pp"])
    assert bool(hidden.loc[0, "suppressed"])


def test_adjusted_model_moves_in_the_constructed_direction() -> None:
    counts = pd.DataFrame(
        [
            count_row(
                mother_age_years=age, mother_education=education, n_births=200, n_events=events
            )
            for age, education, events in (
                (20, "3", 20),
                (40, "3", 80),
                (20, "1", 60),
                (40, "1", 140),
            )
        ]
    )
    fit = fit_adjusted(counts, "is_preterm", drop_imputed_age=False, model_id=MODEL_ADJUSTED)
    assert fit.odds_ratio("age_centered") > 1
    assert fit.odds_ratio("education_1") > 1
    low = math.exp(dict(fit.ci_low)["age_centered"])
    high = math.exp(dict(fit.ci_high)["age_centered"])
    assert low < fit.odds_ratio("age_centered") < high
    assert "is_lbw" not in fit.terms
    assert "education_3" not in fit.terms
    assert set(fit.terms).isdisjoint(FORBIDDEN_COLUMNS)


def test_crude_associations_move_in_the_constructed_direction() -> None:
    counts = pd.DataFrame(
        [
            count_row(
                mother_age_years=age, mother_education=education, n_births=200, n_events=events
            )
            for age, education, events in (
                (20, "3", 20),
                (30, "3", 40),
                (40, "3", 80),
                (20, "1", 60),
                (30, "1", 90),
                (40, "1", 140),
            )
        ]
    )
    effects = crude_effects(counts, "is_preterm")
    age = effects.loc[effects["term"] == "age_centered"].iloc[0]
    education = effects.loc[effects["term"] == "education_1"].iloc[0]
    assert age["odds_ratio"] > 1
    assert education["odds_ratio"] > 1
    assert education["risk_difference_pp"] > 0


def test_sensitivity_drops_imputed_age() -> None:
    rows = [
        count_row(mother_age_years=age, mother_education=education, n_births=200, n_events=events)
        for age, education, events in (
            (20, "3", 20),
            (40, "3", 80),
            (20, "1", 60),
            (40, "1", 140),
        )
    ]
    rows.append(
        count_row(
            mother_age_years=30,
            mother_education="3",
            mother_age_status="imputed",
            n_births=200,
            n_events=180,
        )
    )
    counts = pd.DataFrame(rows)
    primary = fit_adjusted(counts, "is_preterm", drop_imputed_age=False, model_id=MODEL_ADJUSTED)
    sensitivity = fit_adjusted(
        counts,
        "is_preterm",
        drop_imputed_age=True,
        model_id=MODEL_ADJUSTED_VALID_AGE,
    )
    assert primary.n_births == 1000
    assert sensitivity.n_births == 800
    assert sensitivity.analysis_set == "valid_age_only"


def test_threshold_is_locked_on_the_training_years() -> None:
    train = [
        count_row(mother_age_years=age, mother_education=education, n_births=200, n_events=events)
        for age, education, events in ((20, "3", 20), (40, "3", 80), (20, "1", 60), (40, "1", 140))
    ]
    later = [
        count_row(
            data_year=2024,
            mother_age_years=age,
            mother_education=education,
            n_births=200,
            n_events=10,
        )
        for age, education in ((20, "3"), (40, "3"), (20, "1"), (40, "1"))
    ]
    counts = pd.DataFrame([*train, *later])
    fit = fit_adjusted(counts, "is_preterm", drop_imputed_age=False, model_id=MODEL_ADJUSTED)
    metrics, _calibration = evaluate_fit(counts, fit)
    train_row = metrics.loc[metrics["partition"] == "train"].iloc[0]
    evaluation_row = metrics.loc[metrics["partition"] == "evaluation"].iloc[0]
    validation_row = metrics.loc[metrics["partition"] == "validation"].iloc[0]
    assert train_row["threshold"] == pytest.approx(train_row["n_events"] / train_row["n_births"])
    assert evaluation_row["threshold"] == pytest.approx(train_row["threshold"])
    assert int(validation_row["n_births"]) == 0


def test_calibration_bins_follow_cell_weights() -> None:
    births = np.array([10, 10, 10, 10])
    events = np.array([1, 2, 3, 4])
    predicted = np.array([0.1, 0.2, 0.3, 0.4])
    table, mae = calibration_bins(births, events, predicted, n_bins=2)
    assert table["n_births"].tolist() == [20, 20]
    assert table["n_events"].tolist() == [3, 7]
    assert table.loc[0, "mean_predicted"] == pytest.approx(0.15)
    assert table.loc[0, "observed_rate"] == pytest.approx(0.15)
    assert mae == pytest.approx(0.0)


def test_weighted_scores_separate_events_from_non_events() -> None:
    scores = discrimination_scores(
        np.array([10, 10]),
        np.array([10, 0]),
        np.array([0.9, 0.1]),
    )
    assert scores["roc_auc"] == pytest.approx(1.0)


def test_sha256_accepts_the_file_that_was_hashed(tmp_path: Path) -> None:
    path = tmp_path / "sample.bin"
    payload = b"member5"
    path.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    assert verify_sha256(path, digest) == digest
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_sha256(path, "0" * 64)
