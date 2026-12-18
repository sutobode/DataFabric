"""Serving tables for the M5 statistical results (``notebooks/ml/results/*.csv``).

The M5 tables are already aggregated and small-cell suppressed (< 10). This module only
reshapes them for Superset (long format, Vietnamese labels, display strings), cross-checks the
yearly rates against the M4 KPI table, and keeps the "descriptive, not causal" framing.

Four tables: ``viz_m5_year_trend``, ``viz_m5_effects``, ``viz_m5_age_shape`` and
``viz_m5_model_metrics``. Nothing here is a prediction or a clinical threshold.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from transform.viz.m6_serving import SERVING_VERSION, fmt_dec, fmt_int

M5_TABLES = ("viz_m5_year_trend", "viz_m5_effects", "viz_m5_age_shape", "viz_m5_model_metrics")
M5_FILES = (
    "year_trend.csv",
    "singleton_sensitivity.csv",
    "adjusted_coefficients.csv",
    "age_shape.csv",
    "model_comparison.csv",
)
SOURCE = "M5 notebooks.ml trên gói gold_release_030_r2_statistics (nội bộ)"
OUTCOME_LABEL = {"is_preterm": "Sinh non (PTB)", "is_lbw": "Nhẹ cân (LBW)"}
KPI_OUTCOME = {"is_preterm": "ptb", "is_lbw": "lbw"}
SCOPE_LABEL = {
    "all": "Tất cả ca sinh",
    "singleton": "Sinh đơn",
    "multiple": "Đa thai",
}
SCOPE_ORDER = {"all": 0, "singleton": 1, "multiple": 2}
SERIES_OBSERVED = "Quan sát"
SERIES_V1 = "Mô hình tuyến tính (v1)"
SERIES_V2 = "Mô hình bậc hai (v2)"
MODEL_LABEL = {
    "logit_age_education_v1": SERIES_V1,
    "logit_age_quadratic_education_v2": SERIES_V2,
}
PARTITION_LABEL = {
    "train": "Xây mô hình 2021–2022",
    "validation": "Kiểm tra 2023",
    "evaluation": "Đánh giá 2024",
}
EDU_SHORT = {
    "1": "Lớp 8 trở xuống",
    "2": "Lớp 9–12, chưa tốt nghiệp",
    "4": "Đại học chưa có bằng",
    "5": "Cao đẳng (associate)",
    "6": "Cử nhân",
    "7": "Thạc sĩ",
    "8": "Tiến sĩ / bằng chuyên môn",
}
EDU_REFERENCE_NOTE = "so với tốt nghiệp THPT / GED"
AGE_LABEL = "Mỗi tuổi thêm"
TREND_LABEL = "Mỗi năm (2021 → 2024)"
RATE_TOL_PP = 0.01


def _stamp(df: pd.DataFrame) -> pd.DataFrame:
    df["source"] = SOURCE
    df["is_safe_for_public_serving"] = False
    df["serving_version"] = SERVING_VERSION
    return df


def _supp(df: pd.DataFrame) -> pd.Series:
    return df["suppressed"].astype("boolean").fillna(False).astype(bool)


def year_trend(raw: pd.DataFrame) -> pd.DataFrame:
    rows = raw.loc[raw.row_type == "year_rate"].copy()
    out = pd.DataFrame(
        {
            "scope": rows.scope,
            "scope_label": rows.scope.map(SCOPE_LABEL),
            "outcome": rows.outcome,
            "outcome_label": rows.outcome.map(OUTCOME_LABEL),
            "data_year": rows.data_year.astype(int),
            "n_births": rows.n_births,
            "n_events": rows.n_events,
            "rate_pct": rows.rate_pct,
            "ci_low": rows.rate_ci_low_pct,
            "ci_high": rows.rate_ci_high_pct,
            "is_suppressed": _supp(rows),
        }
    )
    out["display_births"] = out.n_births.map(lambda v: fmt_int(v) if pd.notna(v) else "< 10")
    out["display_rate"] = out.rate_pct.map(lambda v: fmt_dec(v, 2) if pd.notna(v) else "< 10")
    out["display_ci"] = [
        f"{fmt_dec(lo, 2)}–{fmt_dec(hi, 2)}" if pd.notna(lo) else ""
        for lo, hi in zip(out.ci_low, out.ci_high, strict=True)
    ]
    out["scope_order"] = out.scope.map(SCOPE_ORDER)
    return _stamp(out.sort_values(["outcome", "scope_order", "data_year"]).reset_index(drop=True))


def _effect_rows(
    coefs: pd.DataFrame, scope: str, models: dict[str, str], trend: pd.DataFrame | None = None
) -> list[dict]:
    rows: list[dict] = []
    for r in coefs.itertuples():
        if r.term == "intercept":
            continue
        if r.term == "age_centered":
            kind, label, order = "age", AGE_LABEL, 0
        elif r.term.startswith("education_"):
            code = r.term.removeprefix("education_")
            kind, label, order = "education", f"{code}. {EDU_SHORT[code]}", int(code)
        else:
            continue
        rows.append(
            {
                "outcome": r.outcome,
                "scope": scope,
                "effect_kind": kind,
                "effect_label": label,
                "effect_order": order,
                "or_value": r.odds_ratio,
                "or_low": r.or_ci_low,
                "or_high": r.or_ci_high,
                "n_births_model": r.n_births,
                "is_suppressed": bool(r.suppressed) if pd.notna(r.suppressed) else False,
            }
        )
    return rows


def effects(adjusted: pd.DataFrame, singleton: pd.DataFrame, trend: pd.DataFrame) -> pd.DataFrame:
    """v1 odds ratios (all / singleton / multiple) plus the per-year trend odds ratio."""
    rows = _effect_rows(adjusted.loc[adjusted.model_id == "logit_age_education_v1"], "all", {})
    for scope in ("singleton", "multiple"):
        rows += _effect_rows(singleton.loc[singleton.scope == scope], scope, {})
    for r in trend.loc[trend.row_type == "trend_or_per_year"].itertuples():
        rows.append(
            {
                "outcome": r.outcome,
                "scope": r.scope,
                "effect_kind": "trend",
                "effect_label": TREND_LABEL,
                "effect_order": 99,
                "or_value": r.odds_ratio,
                "or_low": r.or_ci_low,
                "or_high": r.or_ci_high,
                "n_births_model": r.n_births,
                "is_suppressed": False,
            }
        )
    out = pd.DataFrame(rows)
    out["outcome_label"] = out.outcome.map(OUTCOME_LABEL)
    out["scope_label"] = out.scope.map(SCOPE_LABEL)
    out["scope_order"] = out.scope.map(SCOPE_ORDER)
    out["reading"] = out.effect_kind.map(
        {
            "age": "OR cho mỗi tuổi thêm (tuyến tính)",
            "education": f"OR {EDU_REFERENCE_NOTE}",
            "trend": "OR của mỗi năm, chỉ 4 điểm: không đọc là xu hướng",
        }
    )
    out["display_or"] = out.or_value.map(lambda v: fmt_dec(v, 3))
    out["display_ci"] = [
        f"{fmt_dec(lo, 3)}–{fmt_dec(hi, 3)}" for lo, hi in zip(out.or_low, out.or_high, strict=True)
    ]
    out["display_births"] = out.n_births_model.map(fmt_int)
    return _stamp(
        out.sort_values(["outcome", "effect_order", "scope_order"]).reset_index(drop=True)
    )


def age_shape(raw: pd.DataFrame) -> pd.DataFrame:
    """Observed and fitted rate by single year of age (training years), long format."""
    parts: list[pd.DataFrame] = []
    base = raw.loc[raw.model_id == "logit_age_education_v1"]
    obs = base.assign(series=SERIES_OBSERVED, rate_pct=100 * base.n_events / base.n_births)
    parts.append(obs)
    for model_id, label in MODEL_LABEL.items():
        sub = raw.loc[raw.model_id == model_id]
        parts.append(sub.assign(series=label, rate_pct=100 * sub.fitted_rate))
    out = pd.concat(parts, ignore_index=True)
    out = out.rename(columns={"mother_age_years": "mother_age"})
    out["is_suppressed"] = _supp(out)
    out.loc[out.is_suppressed, "rate_pct"] = pd.NA
    out["outcome_label"] = out.outcome.map(OUTCOME_LABEL)
    out["series_order"] = out.series.map({SERIES_OBSERVED: 0, SERIES_V1: 1, SERIES_V2: 2})
    out["display_rate"] = out.rate_pct.map(lambda v: fmt_dec(v, 2) if pd.notna(v) else "< 10")
    out["display_births"] = out.n_births.map(lambda v: fmt_int(v) if pd.notna(v) else "< 10")
    keep = [
        "outcome",
        "outcome_label",
        "mother_age",
        "series",
        "series_order",
        "n_births",
        "rate_pct",
        "display_rate",
        "display_births",
        "is_suppressed",
    ]
    return _stamp(
        out[keep].sort_values(["outcome", "series_order", "mother_age"]).reset_index(drop=True)
    )


def model_metrics(raw: pd.DataFrame) -> pd.DataFrame:
    out = raw.copy()
    out["model_label"] = out.model_id.map(MODEL_LABEL)
    out["outcome_label"] = out.outcome.map(OUTCOME_LABEL)
    out["partition_label"] = out.partition.map(PARTITION_LABEL)
    out["is_suppressed"] = _supp(out)
    out["display_auc"] = out.roc_auc.map(lambda v: fmt_dec(v, 3))
    out["display_ap"] = out.average_precision.map(lambda v: fmt_dec(v, 3))
    out["display_mae"] = out.calibration_mae.map(lambda v: fmt_dec(v, 4))
    out["display_births"] = out.n_births.map(fmt_int)
    keep = [
        "model_id",
        "model_label",
        "outcome",
        "outcome_label",
        "partition",
        "partition_label",
        "n_births",
        "roc_auc",
        "average_precision",
        "calibration_mae",
        "observed_rate",
        "mean_predicted",
        "display_auc",
        "display_ap",
        "display_mae",
        "display_births",
        "is_suppressed",
    ]
    return _stamp(out[keep].reset_index(drop=True))


def build(results: Path) -> dict[str, pd.DataFrame]:
    """The four M5 serving tables from the ``notebooks/ml/results`` folder."""
    missing = [f for f in M5_FILES if not (results / f).is_file()]
    if missing:
        raise FileNotFoundError("M5 results missing: " + ", ".join(missing))
    read = {f: pd.read_csv(results / f) for f in M5_FILES}
    trend = read["year_trend.csv"]
    return {
        "viz_m5_year_trend": year_trend(trend),
        "viz_m5_effects": effects(
            read["adjusted_coefficients.csv"], read["singleton_sensitivity.csv"], trend
        ),
        "viz_m5_age_shape": age_shape(read["age_shape.csv"]),
        "viz_m5_model_metrics": model_metrics(read["model_comparison.csv"]),
    }


def checks(
    tables: dict[str, pd.DataFrame],
    kpi_annual: pd.DataFrame,
    main_cohort: str,
    compare_cohort: str,
) -> list[dict]:
    """S-16..S-20: M5 tables are consistent with each other and with the M4 KPI table."""
    res: list[dict] = []

    def add(cid: str, desc: str, ok: object, obs: object = "", exp: object = "") -> None:
        res.append(dict(check_id=cid, desc=desc, ok=bool(ok), observed=obs, expected=exp))

    yt = tables["viz_m5_year_trend"]
    live = yt.loc[~yt.is_suppressed]
    add(
        "S-16",
        "M5 tỷ lệ theo năm: 0 ≤ CI thấp ≤ tỷ lệ ≤ CI cao ≤ 100",
        ((live.ci_low <= live.rate_pct) & (live.rate_pct <= live.ci_high)).all()
        and live.ci_low.ge(0).all()
        and live.ci_high.le(100).all(),
    )
    k = kpi_annual.set_index(["cohort_id", "outcome", "data_year"]).rate_pct
    worst = 0.0
    for scope, cohort in (("all", main_cohort), ("singleton", compare_cohort)):
        for r in yt.loc[yt.scope == scope].itertuples():
            key = (cohort, KPI_OUTCOME[r.outcome], r.data_year)
            if key in k.index:
                worst = max(worst, abs(float(k.loc[key]) - r.rate_pct))
    add(
        "S-17",
        f"M5 tỷ lệ theo năm khớp KPI của M4 (tất cả, sinh đơn) ±{RATE_TOL_PP} điểm %",
        worst <= RATE_TOL_PP,
        round(worst, 4),
        RATE_TOL_PP,
    )
    ok_supp = True
    for name in M5_TABLES:
        t = tables[name]
        numeric = [c for c in ("rate_pct", "roc_auc") if c in t.columns]
        for c in numeric:
            ok_supp &= bool(t.loc[t.is_suppressed, c].isna().all())
    add("S-18", "Ô bị che (< 10) không còn giá trị số trong bảng M5", ok_supp)
    mm = tables["viz_m5_model_metrics"]
    live_m = mm.loc[~mm.is_suppressed]
    add(
        "S-19",
        "AUC của mô hình chỉ tuổi + học vấn nằm trong (0,5; 0,7): không phải công cụ dự báo",
        live_m.roc_auc.between(0.5, 0.7, inclusive="neither").all(),
        f"{live_m.roc_auc.min():.3f}–{live_m.roc_auc.max():.3f}",
        "0,5 < AUC < 0,7",
    )
    piv = live_m.pivot_table(
        index=["outcome", "partition"], columns="model_id", values="roc_auc", aggfunc="first"
    )
    add(
        "S-20",
        "Mô hình bậc hai (v2) có AUC ≥ tuyến tính (v1) trên mọi kết cục và phần dữ liệu",
        (piv["logit_age_quadratic_education_v2"] >= piv["logit_age_education_v1"]).all(),
    )
    flags = all(~tables[n].is_safe_for_public_serving.astype(bool).any() for n in M5_TABLES)
    add("S-21", "is_safe_for_public_serving = FALSE ở mọi bảng M5", flags)
    return res
