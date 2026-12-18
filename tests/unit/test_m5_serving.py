"""Unit tests for the M5 serving tables (reshaping of notebooks/ml/results)."""

from __future__ import annotations

import pandas as pd
import pytest

from transform.viz import m5_serving as s


def _trend() -> pd.DataFrame:
    rows = []
    for scope, rate in (("all", 10.0), ("singleton", 8.0), ("multiple", 60.0)):
        for year in (2021, 2022):
            rows.append(
                dict(
                    scope=scope,
                    outcome="is_preterm",
                    row_type="year_rate",
                    data_year=year,
                    n_births=1000,
                    n_events=int(rate * 10),
                    rate_pct=rate,
                    rate_ci_low_pct=rate - 1,
                    rate_ci_high_pct=rate + 1,
                    suppressed=False,
                )
            )
        rows.append(
            dict(
                scope=scope,
                outcome="is_preterm",
                row_type="trend_or_per_year",
                data_year=None,
                n_births=2000,
                n_events=200,
                odds_ratio=0.99,
                or_ci_low=0.98,
                or_ci_high=1.0,
                suppressed=False,
            )
        )
    return pd.DataFrame(rows)


def _coefs(model_id: str = "logit_age_education_v1", scope: str | None = None) -> pd.DataFrame:
    terms = ["intercept", "age_centered", "education_1", "education_6"]
    ors = [0.14, 1.03, 0.8, 0.6]
    df = pd.DataFrame(
        dict(
            model_id=model_id,
            outcome="is_preterm",
            term=terms,
            odds_ratio=ors,
            or_ci_low=[o - 0.01 for o in ors],
            or_ci_high=[o + 0.01 for o in ors],
            n_births=1000,
            suppressed=False,
        )
    )
    if scope:
        df["scope"] = scope
    return df


def test_year_trend_is_long_and_labelled() -> None:
    out = s.year_trend(_trend())
    assert len(out) == 6  # trend rows are not year rows
    assert set(out.scope_label) == {"Tất cả ca sinh", "Sinh đơn", "Đa thai"}
    assert not out.is_safe_for_public_serving.any()


def test_year_trend_suppressed_row_shows_placeholder() -> None:
    raw = _trend()
    raw.loc[0, ["suppressed", "n_births", "rate_pct"]] = [True, None, None]
    out = s.year_trend(raw)
    row = out.loc[(out.scope == "all") & (out.data_year == 2021)].iloc[0]
    assert row.display_rate == "< 10" and pd.isna(row.rate_pct)


def test_effects_keeps_terms_in_education_order_and_drops_intercept() -> None:
    single = pd.concat([_coefs(scope="singleton"), _coefs(scope="multiple")])
    out = s.effects(_coefs(), single, _trend())
    assert "intercept" not in " ".join(out.effect_label)
    edu = out.loc[(out.effect_kind == "education") & (out.scope == "all")]
    assert edu.effect_label.tolist() == ["1. Lớp 8 trở xuống", "6. Cử nhân"]
    assert set(out.effect_kind) == {"age", "education", "trend"}


def test_age_shape_long_format_with_three_series() -> None:
    raw = pd.DataFrame(
        [
            dict(
                outcome="is_preterm",
                model_id=m,
                mother_age_years=30,
                n_births=1000,
                n_events=100,
                fitted_rate=r,
                suppressed=False,
            )
            for m, r in (
                ("logit_age_education_v1", 0.101),
                ("logit_age_quadratic_education_v2", 0.099),
            )
        ]
    )
    out = s.age_shape(raw)
    assert set(out.series) == {s.SERIES_OBSERVED, s.SERIES_V1, s.SERIES_V2}
    obs = out.loc[out.series == s.SERIES_OBSERVED].iloc[0]
    assert obs.rate_pct == pytest.approx(10.0)


def test_checks_flag_a_mismatch_with_m4_kpi() -> None:
    trend = s.year_trend(_trend())
    kpi = pd.DataFrame(
        [
            dict(cohort_id=c, outcome="ptb", data_year=y, rate_pct=r)
            for c, r in (("main", 10.0), ("cmp", 9.0))  # singleton 9.0 vs M5 8.0 -> mismatch
            for y in (2021, 2022)
        ]
    )
    metrics = pd.DataFrame(
        [
            dict(
                model_id=m,
                outcome="is_preterm",
                partition="train",
                roc_auc=a,
                average_precision=0.1,
                calibration_mae=0.002,
                observed_rate=0.1,
                mean_predicted=0.1,
                n_births=1000,
                suppressed=False,
            )
            for m, a in (
                ("logit_age_education_v1", 0.559),
                ("logit_age_quadratic_education_v2", 0.561),
            )
        ]
    )
    tables = {
        "viz_m5_year_trend": trend,
        "viz_m5_effects": s.effects(
            _coefs(), pd.concat([_coefs(scope="singleton"), _coefs(scope="multiple")]), _trend()
        ),
        "viz_m5_age_shape": pd.DataFrame(
            {"rate_pct": [1.0], "is_suppressed": [False], "is_safe_for_public_serving": [False]}
        ),
        "viz_m5_model_metrics": s.model_metrics(metrics),
    }
    by_id = {c["check_id"]: c for c in s.checks(tables, kpi, "main", "cmp")}
    assert by_id["S-16"]["ok"] and by_id["S-19"]["ok"] and by_id["S-20"]["ok"]
    assert not by_id["S-17"]["ok"]
