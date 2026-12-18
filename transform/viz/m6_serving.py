"""Member 6 serving layer: display-ready tables for the dashboard, built from the Gold R2 package.

The dashboard must not compute anything (docs/team-guide.md B4). Every roll-up, rate, CI, RR/RD
and small-cell suppression is done here, once, with tests; the BI tool only filters and draws.

Rules implemented (docs/analytics/m4-decisions.md, m4-display-spec-m6.json):
- D-01 headline cohort ``us_all``, group comparisons on ``us_singleton``; cohorts never added.
- D-03 missing/ineligible groups are a separate "Thiếu thông tin" block: no rank, no RR/RD.
- D-04 rates kept unrounded; display strings: rate/CI 2 decimals, RR 2, RD 1, counts integer.
- D-05 roll-up = SUM(numerator) / SUM(denominator), via ``m4_gold.rollup``.
- D-06 age 6 groups (reference 25-29); D-07 education 4 groups (reference "Cử nhân trở lên")
  plus the 8 source codes (reference code 6).
- D-08 threshold 10: primary + complementary suppression; suppressed cells lose every count,
  rate and comparison and show "< 10"; structural zeros show "0 ca" and are never suppressed.
- D-09 "notable" difference and trend classification.

Reads only the aggregate CSVs of ``gold_release_030_r2_handoff_02`` (never record-level data,
never ``stat_birth_analysis``). Suppression is applied here, never in the BI tool: files in
``restricted-small-cell-review/`` are only read as input. All output stays internal:
``is_safe_for_public_serving`` is FALSE until the release is published (``public_serving_approved``
is FALSE in the package manifest).

Usage::

    python -m transform.viz.m6_serving --package <gold_release_030_r2_handoff_02> --out <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from transform.analytics import m4_gold as g

SERVING_VERSION = "m6-serving-0.1.0"
THRESHOLD = 10
MAIN_COHORT = "us_all_exploratory_v1"
COMPARE_COHORT = "us_singleton_exploratory_v1"
RD_MIN_PP, RR_MIN = 1.0, 1.25  # D-09 groups
TREND_MIN_PP, TREND_MIN_REL = 0.10, 0.02  # D-09 trend
MISSING_BLOCK = "Thiếu thông tin"
RATE_OUTCOMES = ("ptb", "lbw")  # outcomes of the mart_*_rate / factor marts
AGE_REFERENCE = g.FACTORS["mother_age_years"]["ref"]
EDU_GROUP_ORDER = g.FACTORS["mother_education"]["order"]
EDU_REFERENCE = g.FACTORS["mother_education"]["ref"]
# Source codes of dim_mother_education (label_vi, verified by check S-10 against the package).
EDU_LABELS = {
    "1": "Lớp 8 trở xuống",
    "2": "Lớp 9-12, chưa tốt nghiệp",
    "3": "Tốt nghiệp THPT hoặc GED",
    "4": "Học cao đẳng/đại học, chưa có bằng",
    "5": "Bằng cao đẳng (associate)",
    "6": "Cử nhân",
    "7": "Thạc sĩ",
    "8": "Tiến sĩ hoặc bằng chuyên môn",
}
MISSING_LABELS = {
    "unknown": "Không rõ (unknown)",
    "not_reported": "Không báo cáo (not_reported)",
    "not_applicable": "Không áp dụng (not_applicable)",
    "invalid": "Không hợp lệ (invalid)",
}
SUPPRESSED_TEXT = "< 10"
STRUCTURAL_ZERO_TEXT = "0 ca"
# Published CDC/NCHS values (ref__kpi_reference, D-10): main cohort, tolerance ±0.02 points.
REFERENCE_PCT = {
    ("ptb", 2021): 10.48,
    ("ptb", 2022): 10.38,
    ("ptb", 2023): 10.40,
    ("ptb", 2024): 10.40,
    ("lbw", 2021): 8.52,
    ("lbw", 2022): 8.60,
    ("lbw", 2023): 8.58,
    ("lbw", 2024): 8.52,
}
REFERENCE_TOL = 0.02
CNT = g.COUNTS
MEASURES = [
    "n_births",
    "numerator",
    "denominator",
    "n_missing_outcome",
    "missing_pct",
    "rate_pct",
    "ci_low",
    "ci_high",
]
COMPARISON = [
    "rr",
    "rr_low",
    "rr_high",
    "rd_pp",
    "rd_low_pp",
    "rd_high_pp",
    "excess_cases",
    "share_of_cases_pct",
]


# ------------------------------------------------------------------------------ formatting
def fmt_int(x: object) -> str:
    """Integer with Vietnamese thousands separator: 3619990 -> '3.619.990'."""
    if x is None or pd.isna(x):
        return ""
    return f"{int(round(float(x))):,}".replace(",", ".")


def fmt_dec(x: object, decimals: int) -> str:
    """Decimal with Vietnamese separators: 10.4848 -> '10,48'; 1234.5 -> '1.234,50'."""
    if x is None or pd.isna(x):
        return ""
    v = round(float(x), decimals) + 0.0  # + 0.0 turns -0.0 into 0.0
    s = f"{v:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_signed(x: object, decimals: int) -> str:
    """Signed difference: '+1,7', '-0,3', and '0,0' (no sign) when it rounds to zero."""
    if x is None or pd.isna(x):
        return ""
    v = round(float(x), decimals) + 0.0
    return ("+" if v > 0 else "") + fmt_dec(v, decimals)


# ----------------------------------------------------------------------------- suppression
def flag_cells(
    cells: pd.DataFrame,
    set_keys: Sequence[str],
    threshold: int = THRESHOLD,
    pairs: Sequence[tuple[str, str]] | None = None,
) -> pd.Series:
    """D-08 on wide cells (one row per cell, both outcomes): '', 'primary' or 'complementary'.

    ``set_keys`` identify each set of cells that adds up to a published total.
    """
    cells = cells.reset_index(drop=True)
    kw = {} if pairs is None else {"pairs": pairs}
    p = g.primary_suppression(cells, threshold=threshold, **kw)
    c = g.complementary_suppression(cells, p, set_keys) & ~p
    return pd.Series(np.where(p, "primary", np.where(c, "complementary", "")), index=cells.index)


def _long(
    cells: pd.DataFrame, keep: Sequence[str], outcomes: Sequence[str] = RATE_OUTCOMES
) -> pd.DataFrame:
    """Wide cells -> one row per cell × outcome with numerator/denominator/rate/Wilson CI."""
    parts = []
    for o in outcomes:
        d = g.add_rate(cells, o)
        with np.errstate(divide="ignore", invalid="ignore"):
            d["missing_pct"] = np.where(
                d.n_births > 0, 100 * d.n_missing_outcome / d.n_births.astype(float), np.nan
            )
        parts.append(d[[*keep, "outcome", "outcome_label", *MEASURES]])
    return pd.concat(parts, ignore_index=True)


def _finish(df: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """Mask suppressed cells, write display strings and the serving metadata columns."""
    out = df.copy()
    sup = out.suppression != ""
    structural = (out.n_births == 0) & ~sup
    num_cols = [c for c in MEASURES + COMPARISON if c in out.columns]
    out[num_cols] = out[num_cols].astype(float)
    out.loc[sup, num_cols] = np.nan
    out["is_suppressed"] = sup
    out["is_structural_zero"] = structural

    def show(values: pd.Series, f: object) -> pd.Series:
        s = values.map(f)
        s[sup] = SUPPRESSED_TEXT
        return s

    out["display_births"] = show(out.n_births, fmt_int)
    out.loc[structural, "display_births"] = STRUCTURAL_ZERO_TEXT
    out["display_numerator"] = show(out.numerator, fmt_int)
    out["display_denominator"] = show(out.denominator, fmt_int)
    out["display_missing"] = show(out.n_missing_outcome, fmt_int)
    out["display_rate"] = show(out.rate_pct, lambda x: fmt_dec(x, 2))
    ci = out.ci_low.map(lambda x: fmt_dec(x, 2)) + "–" + out.ci_high.map(lambda x: fmt_dec(x, 2))
    out["display_ci"] = ci.where(out.ci_low.notna(), "")
    out.loc[sup, "display_ci"] = SUPPRESSED_TEXT
    if "rr" in out.columns:
        out["display_rr"] = out.rr.map(lambda x: fmt_dec(x, 2))
        out["display_rd"] = out.rd_pp.map(lambda x: fmt_signed(x, 1))
        out.loc[out.rd_pp.isna(), "display_rd"] = ""
        out["display_excess"] = out.excess_cases.map(lambda x: fmt_signed(x, 0))
        out["display_share"] = out.share_of_cases_pct.map(lambda x: fmt_dec(x, 1))
    out["suppression_threshold"] = threshold
    out["is_safe_for_public_serving"] = False
    out["serving_version"] = SERVING_VERSION
    return out


def _cohort_cols(df: pd.DataFrame) -> pd.DataFrame:
    df["cohort_label"] = df.cohort_id.map(g.COHORTS).fillna(df.cohort_id)
    df["is_default_cohort"] = df.cohort_id == MAIN_COHORT
    return df


# --------------------------------------------------------------------------------- UC1 tables
def kpi_annual(rate: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """G-K01..K03, K08: year × cohort × outcome (stratum 'all')."""
    cells = rate[rate.stratum_type == "all"].reset_index(drop=True)
    cells = cells.assign(suppression=flag_cells(cells, ["cohort_id", "data_year"], threshold))
    out = _long(cells, ["cohort_id", "data_year", "suppression"])
    return _cohort_cols(_finish(out, threshold)).sort_values(["outcome", "cohort_id", "data_year"])


def classify_trend(rd: float, lo: float, hi: float, rel: float) -> str:
    """D-09 trend label (same wording as the M4 report)."""
    if lo <= 0 <= hi:
        return "không đổi (CI chứa 0)"
    big = abs(rd) >= TREND_MIN_PP or abs(rel) >= TREND_MIN_REL
    if big:
        return "tăng" if rd > 0 else "giảm"
    return ("tăng nhẹ" if rd > 0 else "giảm nhẹ") + " (dưới ngưỡng thực tế)"


def kpi_trend_change(annual: pd.DataFrame) -> pd.DataFrame:
    """First vs latest year per cohort × outcome, with D-09 direction."""
    rows = []
    for (o, coh), d in annual.groupby(["outcome", "cohort_id"]):
        d = d.sort_values("data_year")
        a, b = d.iloc[-1], d.iloc[0]
        if a.is_suppressed or b.is_suppressed or not (a.denominator > 0 and b.denominator > 0):
            continue
        e = {
            k: float(v)
            for k, v in g.compare(a.numerator, a.denominator, b.numerator, b.denominator).items()
        }
        rel = e["rr"] - 1
        rows.append(
            dict(
                outcome=o,
                outcome_label=g.OUTCOMES[o][3],
                cohort_id=coh,
                year_first=int(b.data_year),
                year_last=int(a.data_year),
                rate_first=b.rate_pct,
                rate_last=a.rate_pct,
                change_pp=e["rd_pp"],
                change_low_pp=e["rd_low_pp"],
                change_high_pp=e["rd_high_pp"],
                relative_change=rel,
                direction=classify_trend(e["rd_pp"], e["rd_low_pp"], e["rd_high_pp"], rel),
                display_change=f"{fmt_signed(e['rd_pp'], 2)} điểm % "
                f"(CI {fmt_dec(e['rd_low_pp'], 2)} đến {fmt_dec(e['rd_high_pp'], 2)})",
            )
        )
    out = pd.DataFrame(rows)
    if len(out):
        out = _cohort_cols(out)
        out["serving_version"] = SERVING_VERSION
    return out


def kpi_monthly(trend: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """G-K04: year × month × cohort × outcome; suppression sets = 12 months of a year."""
    cells = trend.reset_index(drop=True)
    cells = cells.assign(suppression=flag_cells(cells, ["cohort_id", "data_year"], threshold))
    out = _long(cells, ["cohort_id", "data_year", "birth_month", "suppression"])
    out = _cohort_cols(_finish(out, threshold))
    return out.sort_values(["outcome", "cohort_id", "data_year", "birth_month"])


# --------------------------------------------------------------------------------- UC2 tables
def _group_table(
    rows: pd.DataFrame,
    group: pd.Series,
    is_valid: pd.Series,
    order: Sequence[str],
    reference: str,
    labels: dict[str, str] | None = None,
    threshold: int = THRESHOLD,
) -> pd.DataFrame:
    """Roll factor rows up to display groups, suppress, compare valid groups with ``reference``.

    Every row of ``rows`` must belong to one group (valid or missing block), so the groups of a
    cohort × year add up to the cohort total: that is the complementary-suppression set.
    """
    r = rows.assign(group=group.to_numpy(), group_kind=np.where(is_valid, "valid", "missing"))
    cells = r.groupby(["cohort_id", "data_year", "group", "group_kind"], as_index=False)[CNT].sum()
    cells = cells.assign(suppression=flag_cells(cells, ["cohort_id", "data_year"], threshold))
    long = _long(cells, ["cohort_id", "data_year", "group", "group_kind", "suppression"])

    valid = long[long.group_kind == "valid"]
    parts = []
    for _, d in valid.groupby(["cohort_id", "outcome"]):
        parts.append(g.vs_reference(d, "group", reference, by=("data_year",)))
    cmp = (
        pd.concat(parts, ignore_index=True) if parts else valid.assign(**dict.fromkeys(COMPARISON))
    )
    cmp["share_of_cases_pct"] = (
        100
        * cmp.numerator
        / cmp.groupby(["cohort_id", "outcome", "data_year"]).numerator.transform("sum")
    )
    # A comparison discloses the reference cell too: hide it when either side is suppressed.
    ref_sup = cmp.merge(
        valid[valid.group == reference][
            ["cohort_id", "outcome", "data_year", "suppression"]
        ].rename(columns={"suppression": "ref_suppression"}),
        on=["cohort_id", "outcome", "data_year"],
        how="left",
    ).ref_suppression.fillna("")
    cmp.loc[(ref_sup != "").to_numpy(), COMPARISON] = np.nan
    cmp["reference_group"] = reference
    cmp["is_reference"] = cmp.group == reference

    miss = long[long.group_kind == "missing"].assign(reference_group=reference, is_reference=False)
    out = pd.concat([cmp, miss], ignore_index=True)
    out = out.drop(
        columns=[c for c in ("ref_numerator", "ref_denominator", "ref_rate_pct") if c in out]
    )
    out["group_order"] = out.group.map({k: i for i, k in enumerate(order)}).fillna(len(order) + 1)
    names = labels or {}
    out["group_label"] = [names.get(x, x) for x in out.group]
    # Charts sort categories alphabetically: a numbered label keeps the D-06/D-07 order.
    out["axis_label"] = [
        f"{int(o) + 1}. {lab}" if k == "valid" else lab
        for o, lab, k in zip(out.group_order, out.group_label, out.group_kind, strict=True)
    ]
    out = _finish(out, threshold)
    out = out.merge(_notable(out), on=["cohort_id", "outcome", "group"], how="left")
    out["is_notable"] = out.is_notable.eq(True)
    out["display_notable"] = np.where(out.is_notable, "Có", "")
    return _cohort_cols(out).sort_values(
        ["outcome", "cohort_id", "data_year", "group_order", "group"]
    )


def _notable(df: pd.DataFrame) -> pd.DataFrame:
    """D-09: |RD| ≥ 1 point, RR ≥ 1.25 or ≤ 0.80, RD CI excludes 0, same sign, every year."""
    v = df[(df.group_kind == "valid") & ~df.is_reference]
    rows = []
    for (coh, o, grp), d in v.groupby(["cohort_id", "outcome", "group"]):
        d = d.sort_values("data_year")
        sign = np.where(d.rd_low_pp > 0, 1, np.where(d.rd_high_pp < 0, -1, 0))
        big = (d.rd_pp.abs() >= RD_MIN_PP) & ((d.rr >= RR_MIN) | (d.rr <= 1 / RR_MIN))
        same = len(set(sign)) == 1 and sign[0] != 0
        rows.append(
            dict(
                cohort_id=coh,
                outcome=o,
                group=grp,
                n_years_consistent=int((sign == sign[-1]).sum()) if sign[-1] != 0 else 0,
                is_notable=bool(same and big.all() and d.rd_pp.notna().all()),
            )
        )
    return pd.DataFrame(
        rows, columns=["cohort_id", "outcome", "group", "n_years_consistent", "is_notable"]
    )


def maternal_age(mat: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """G-K05/K07: 6 age groups (D-06) + one missing block; reference 25-29."""
    rows = mat[(mat.factor_name == "mother_age_years") & (mat.stratum_type == "factor_value")]
    rows = rows.reset_index(drop=True)
    valid = rows.is_factor_eligible.fillna(False).astype(bool)
    age = pd.to_numeric(rows.factor_value, errors="coerce")
    group = pd.Series(
        [g.age_group(a) if e else MISSING_BLOCK for a, e in zip(age, valid, strict=True)]
    )
    labels = {k: k.replace("-", "–") for k in g.AGE_GROUP_ORDER}
    return _group_table(rows, group, valid, g.AGE_GROUP_ORDER, AGE_REFERENCE, labels, threshold)


def _education_rows(rate: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    rows = rate[rate.stratum_type == "education"].reset_index(drop=True)
    return rows, rows.is_education_eligible.fillna(False).astype(bool)


def _missing_group(status: pd.Series) -> pd.Series:
    return status.astype(str).map(lambda s: f"{MISSING_BLOCK}: {MISSING_LABELS.get(s, s)}")


def maternal_education(rate: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """G-K06/K07: 4 education groups (D-07) + missing statuses; reference 'Cử nhân trở lên'."""
    rows, valid = _education_rows(rate)
    group = rows.education_code.astype(str).map(g.EDU_GROUP4)
    group = group.where(valid, _missing_group(rows.education_status))
    return _group_table(rows, group, valid, EDU_GROUP_ORDER, EDU_REFERENCE, None, threshold)


def maternal_education_code(rate: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """The 8 source codes (kept next to the 4 groups, D-07); reference code 6."""
    rows, valid = _education_rows(rate)
    code = rows.education_code.astype(str).str.replace(r"\.0$", "", regex=True)
    group = code.where(valid, _missing_group(rows.education_status))
    return _group_table(rows, group, valid, list(EDU_LABELS), "6", EDU_LABELS, threshold)


# --------------------------------------------------------------------------------- UC3 table
DQ_KEEP = [
    "metric_family",
    "metric_id",
    "data_year",
    "source_layer",
    "scope_kind",
    "scope_id",
    "cohort_id",
    "subject_table",
    "variable",
    "category",
    "stage",
    "run_id",
    "measured_at",
    "time_basis",
    "numerator",
    "denominator",
    "metric_value",
    "unit",
    "denominator_basis",
    "status",
    "rule_id",
    "upstream_threshold",
]


def data_quality(dq: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """DQ observations, one row per observation (never summed across runs, flags, variables).

    A count of records (numerator, or denominator - numerator) in 1..threshold-1 is hidden
    together with the value derived from it.
    """
    out = dq[[c for c in DQ_KEEP if c in dq.columns]].copy()
    num = pd.to_numeric(out.numerator, errors="coerce")
    den = pd.to_numeric(out.denominator, errors="coerce")
    small = ((num > 0) & (num < threshold)) | ((den - num > 0) & (den - num < threshold))
    out["is_suppressed"] = small.fillna(False).astype(bool)
    for c in ("numerator", "denominator", "metric_value"):
        out[c] = pd.to_numeric(out[c], errors="coerce").astype(float)
    out.loc[out.is_suppressed, ["numerator", "metric_value"]] = np.nan
    # Complement of the hidden count is derivable from the denominator: hide it as well.
    out.loc[out.is_suppressed, "denominator"] = np.nan
    pct = out.unit.astype(str).str.contains("pct|percent|%", case=False, regex=True)
    whole = out.unit.astype(str).isin(["records", "rows", "count"])
    out["display_value"] = [
        "" if pd.isna(v) else fmt_int(v) if w else fmt_dec(v, 3) + (" %" if p else "")
        for v, p, w in zip(out.metric_value, pct, whole, strict=True)
    ]
    out.loc[out.is_suppressed, "display_value"] = SUPPRESSED_TEXT
    out["display_numerator"] = out.numerator.map(fmt_int)
    out["display_denominator"] = out.denominator.map(fmt_int)
    out.loc[out.is_suppressed, ["display_numerator", "display_denominator"]] = SUPPRESSED_TEXT
    out["suppression_threshold"] = threshold
    out["is_safe_for_public_serving"] = False
    out["serving_version"] = SERVING_VERSION
    return out


# ------------------------------------------------------------ VLBW / ELBW (birth_weight_outcome)
BW_OUTCOMES = ("lbw", "vlbw", "elbw")
BW_PAIRS = (("n_lbw", "n_known_bw"), ("n_vlbw", "n_known_bw"), ("n_elbw", "n_known_bw"))


def birth_weight(bw: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """LBW / VLBW / ELBW per year and per month (D-11): nested outcomes, same denominator.

    The three outcomes are never added up (ELBW ⊂ VLBW ⊂ LBW). Suppression sets: the 12 months
    of one cohort-year; an annual cell is its own set.
    """
    cells = bw.copy()
    cells["birth_month"] = cells.birth_month.where(cells.period_type == "monthly")
    cells = cells.reset_index(drop=True)
    cells = cells.assign(
        suppression=flag_cells(
            cells, ["cohort_id", "data_year", "period_type"], threshold, pairs=BW_PAIRS
        )
    )
    keep = ["cohort_id", "data_year", "period_type", "birth_month", "suppression"]
    out = _long(cells, keep, BW_OUTCOMES)
    out = _cohort_cols(_finish(out, threshold))
    out["nesting_note"] = "ELBW ⊂ VLBW ⊂ LBW: cùng mẫu số (ca biết cân nặng), không cộng"
    return out.sort_values(["outcome", "cohort_id", "period_type", "data_year", "birth_month"])


# ------------------------------------------------------------- all risk factors (UC2, D-12/13)
FACTOR_BOOL_ORDER = ["Không", "Có"]


def _factor_order(f: str, labels: dict[str, str]) -> list[str]:
    spec = g.FACTORS[f]
    if spec.get("source_labels"):
        return list(labels.values())
    if spec.get("order"):
        return list(spec["order"])
    return list(dict.fromkeys(spec["map"].values()))


def _source_labels(anth: pd.DataFrame) -> dict[str, dict[str, str]]:
    """BMI / weight-gain category labels exactly as the mart gives them (category_label_vi)."""
    el = anth[anth.is_factor_eligible.fillna(False).astype(bool)].copy()
    el["code"] = pd.to_numeric(el.category_code).astype("Int64").astype(str)
    el = el.sort_values(["factor_name", "category_order"])
    out: dict[str, dict[str, str]] = {}
    for f, d in el.groupby("factor_name"):
        out[f] = dict(zip(d.code, d.category_label_vi, strict=True))
    return out


def factor_comparison(marts: dict[str, pd.DataFrame], threshold: int = THRESHOLD) -> pd.DataFrame:
    """Every approved factor (D-12/13) × year: PTB/LBW per group, RR/RD vs the reference group.

    Group comparisons use the singleton cohort (D-01); plurality uses the all-births cohort.
    Missing groups form a separate block with no RR/RD (D-03).
    """
    mat, ext, anth = marts["mart_maternal_risk"], marts["mart_extended_factor_outcome"], None
    anth = marts.get("mart_maternal_anthropometry_outcome")
    inf = marts.get("mart_infant_factor_outcome")
    src_labels = _source_labels(anth) if anth is not None else {}
    specs: list[tuple[pd.DataFrame, str, str]] = [
        (mat, "mother_age_years", "factor_value"),
        (mat, "mother_education", "factor_value"),
    ]
    specs += [(ext, f, "factor_value") for f in g.FACTORS if f in set(ext.factor_name)]
    if anth is not None:
        specs += [(anth, f, "category_code") for f in src_labels]
    if inf is not None:
        specs += [(inf, f, "factor_value") for f in ("infant_sex", "plurality")]
    parts = []
    for df, f, col in specs:
        d = df[df.factor_name == f]
        if "stratum_type" in d:
            d = d[d.stratum_type == "factor_value"]
        cohort = MAIN_COHORT if f == "plurality" else COMPARE_COHORT
        rows = d[d.cohort_id == cohort].reset_index(drop=True)
        if rows.empty:
            continue
        valid = rows.is_factor_eligible.fillna(False).astype(bool)
        labels = src_labels.get(f, {})
        if f in src_labels:
            code = pd.to_numeric(rows[col], errors="coerce").astype("Int64").astype(str)
            grp = code.map(labels)
            ref = labels[g.FACTORS[f]["ref"]]
        else:
            grp = pd.Series([g.group_value(f, v) for v in rows[col]], index=rows.index)
            ref = g.FACTORS[f]["ref"]
        group = grp.where(valid, _missing_group(rows.factor_status)).fillna(MISSING_BLOCK)
        order = _factor_order(f, labels)
        t = _group_table(rows, group, valid, order, ref, None, threshold)
        t["factor"], t["factor_label"] = f, g.FACTORS[f]["label"]
        t = _with_valid_pool(t)
        parts.append(t)
    out = pd.concat(parts, ignore_index=True)
    out["factor_label"] = out.factor_label.astype(str)
    return out.sort_values(["outcome", "factor", "data_year", "group_order", "group"])


def _with_valid_pool(t: pd.DataFrame) -> pd.DataFrame:
    """Rate of all groups with data pooled (Σ numerator / Σ denominator), beside each row.

    Lets the "Thiếu thông tin" block be read against the rest of the same factor, without
    ranking it. Left empty when any valid group is suppressed (it would reveal that cell).
    """
    keys = ["cohort_id", "data_year", "outcome"]
    v = t[t.group_kind == "valid"]
    num = v.groupby(keys).numerator.sum(min_count=1)
    den = v.groupby(keys).denominator.sum(min_count=1)
    hidden = v.groupby(keys).is_suppressed.any()
    pool = (100 * num / den).where(~hidden).rename("valid_pool_rate_pct")
    t = t.join(pool, on=keys)
    t["display_valid_pool"] = t.valid_pool_rate_pct.map(lambda x: fmt_dec(x, 2))
    return t


def factor_ranking(fc: pd.DataFrame) -> pd.DataFrame:
    """Latest year, PTB or LBW: one row per factor group with RR, RD, excess cases and share.

    Rows suppressed or in the missing block are kept (labelled) but carry no comparison.
    """
    latest = int(fc.data_year.max())
    d = fc[(fc.data_year == latest) & (fc.group_kind == "valid") & ~fc.is_reference].copy()
    d["name"] = d.factor_label + ": " + d.group.astype(str)
    # Top-N charts filter on these ranks: the BI tool sorts only after the row limit is applied.
    rankable = ~d.is_suppressed & ~d.factor.isin(["plurality", "infant_sex"])
    for col, new in (("rr", "rank_rr"), ("excess_cases", "rank_excess")):
        d[new] = d[col].where(rankable).groupby(d.outcome).rank(ascending=False, method="first")
    cols = [
        "outcome",
        "outcome_label",
        "factor",
        "factor_label",
        "group",
        "name",
        "reference_group",
        "data_year",
        "n_births",
        "numerator",
        "denominator",
        "rate_pct",
        "rr",
        "rr_low",
        "rr_high",
        "rd_pp",
        "excess_cases",
        "share_of_cases_pct",
        "n_years_consistent",
        "is_notable",
        "is_suppressed",
        "rank_rr",
        "rank_excess",
        "display_births",
        "display_rate",
        "display_rr",
        "display_rd",
        "display_excess",
        "display_share",
        "display_notable",
        "cohort_id",
        "cohort_label",
        "suppression_threshold",
        "is_safe_for_public_serving",
        "serving_version",
    ]
    return d[cols].sort_values(["outcome", "rr"], ascending=[True, False])


# ------------------------------------------------------------- age × factor cross-tab (UC2, G-K08)
XTAB_LABEL = {
    "smoked_during_pregnancy": "Hút thuốc khi mang thai",
    "diabetes": "Tiểu đường trước thai kỳ",
    "prepregnancy_diabetes": "Tiểu đường trước thai kỳ",
    "prior_preterm_birth": "Tiền sử sinh non",
}


def crosstab_age(xt: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """PTB/LBW of exposed vs unexposed within each age group, pooled over the years (singleton).

    Only eligible, mutually exclusive cells of one pair are summed. A pair cell below the
    threshold hides both sides of the comparison (D-08).
    """
    x = xt[
        (xt.cohort_id == COMPARE_COHORT)
        & xt.is_left_eligible.fillna(False).astype(bool)
        & xt.is_right_eligible.fillna(False).astype(bool)
        & (xt.pair_name != "infant_sex_x_plurality")
    ].copy()
    x["age_group"] = x.left_value.astype(str)
    x["exposed"] = x.right_value.astype(str).str.lower().map({"true": "yes", "false": "no"})
    cells = (
        x.groupby(["pair_name", "right_factor_name", "age_group", "exposed"], as_index=False)[CNT]
        .sum()
        .reset_index(drop=True)
    )
    cells = cells.assign(suppression=flag_cells(cells, ["pair_name"], threshold))
    rows = []
    for o in RATE_OUTCOMES:
        d = g.add_rate(cells, o)
        yes = d[d.exposed == "yes"].set_index(["pair_name", "age_group"])
        no = d[d.exposed == "no"].set_index(["pair_name", "age_group"]).reindex(yes.index)
        e = g.compare(yes.numerator, yes.denominator, no.numerator, no.denominator)
        hide = ((yes.suppression != "") | (no.suppression != "")).to_numpy()
        r = pd.DataFrame(
            dict(
                outcome=o,
                outcome_label=g.OUTCOMES[o][3],
                factor=yes.right_factor_name.to_numpy(),
                factor_label=yes.right_factor_name.map(
                    lambda f: g.FACTORS.get(f, {}).get("label", XTAB_LABEL.get(f, f))
                ).to_numpy(),
                age_group=[a.replace("-", "–") for a in yes.index.get_level_values("age_group")],
                age_order=[
                    g.AGE_GROUP_ORDER.index(a) for a in yes.index.get_level_values("age_group")
                ],
                period=f"{int(x.data_year.min())}–{int(x.data_year.max())}",
                births_exposed=yes.n_births.to_numpy(float),
                births_unexposed=no.n_births.to_numpy(float),
                rate_exposed_pct=yes.rate_pct.to_numpy(),
                rate_unexposed_pct=no.rate_pct.to_numpy(),
                rr=np.asarray(e["rr"], float),
                rr_low=np.asarray(e["rr_low"], float),
                rr_high=np.asarray(e["rr_high"], float),
                rd_pp=np.asarray(e["rd_pp"], float),
            )
        )
        r["is_suppressed"] = hide
        num = ["births_exposed", "births_unexposed", "rate_exposed_pct", "rate_unexposed_pct"]
        num += ["rr", "rr_low", "rr_high", "rd_pp"]
        r.loc[hide, num] = np.nan
        rows.append(r)
    out = pd.concat(rows, ignore_index=True)
    sup = out.is_suppressed
    out["display_exposed"] = out.rate_exposed_pct.map(lambda v: fmt_dec(v, 2))
    out["display_unexposed"] = out.rate_unexposed_pct.map(lambda v: fmt_dec(v, 2))
    out["display_rr"] = out.rr.map(lambda v: fmt_dec(v, 2))
    out["display_rd"] = out.rd_pp.map(lambda v: fmt_signed(v, 1))
    for c in ("display_exposed", "display_unexposed", "display_rr", "display_rd"):
        out.loc[sup, c] = SUPPRESSED_TEXT
    out["axis_label"] = [f"{o + 1}. {a}" for o, a in zip(out.age_order, out.age_group, strict=True)]
    out["cohort_id"], out["cohort_label"] = COMPARE_COHORT, g.COHORTS[COMPARE_COHORT]
    out["suppression_threshold"] = threshold
    out["is_safe_for_public_serving"] = False
    out["serving_version"] = SERVING_VERSION
    return out.sort_values(["outcome", "factor", "age_order"])


# --------------------------------------------------------------- infant mortality (UC3, D-14)
IMR_LABELS = {
    ("infant_total", "all"): "Tổng tử vong dưới 1 tuổi",
    ("death_age_group", "early_neonatal"): "Sơ sinh sớm (< 7 ngày)",
    ("death_age_group", "late_neonatal"): "Sơ sinh muộn (7–27 ngày)",
    ("death_age_group", "postneonatal"): "Sau sơ sinh (28–364 ngày)",
    ("preterm_status", "term"): "Trẻ đủ tháng (≥ 37 tuần)",
    ("preterm_status", "preterm"): "Trẻ sinh non (< 37 tuần)",
    ("preterm_status", "unknown"): f"{MISSING_BLOCK}: tuổi thai",
    ("lbw_status", "not_lbw"): "Không nhẹ cân (≥ 2.500 g)",
    ("lbw_status", "lbw"): "Trẻ nhẹ cân (< 2.500 g)",
    ("lbw_status", "unknown"): f"{MISSING_BLOCK}: cân nặng",
}
IMR_TYPE_LABEL = {
    "infant_total": "Tổng",
    "death_age_group": "Theo tuổi tử vong",
    "preterm_status": "Theo tuổi thai",
    "lbw_status": "Theo cân nặng",
}
IMR_REFERENCE = {"preterm_status": "term", "lbw_status": "not_lbw"}


def infant_mortality(imr: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """US period infant mortality per 1.000 live births (D-14, ‰ with 2 decimals).

    Rate = Σ RECWT deaths / live births × 1.000, recomputed here from the two counts. Territory
    rows and cause-of-death views are not served. No confidence interval: the numerator is a
    weighted estimate. Group rate ratios are descriptive and exclude the missing block.
    """
    d = imr[imr.population_scope == "US_PERIOD"].copy()
    d["category_label"] = [
        IMR_LABELS[(t, c)] for t, c in zip(d.rate_type, d.category_code, strict=True)
    ]
    d["rate_type_label"] = d.rate_type.map(IMR_TYPE_LABEL)
    d["group_kind"] = np.where(d.category_code == "unknown", "missing", "valid")
    d["deaths_weighted"] = d.weighted_period_death_estimate.astype(float)
    d["deaths_observed"] = d.observed_linked_deaths.astype(float)
    d["live_births"] = d.live_birth_denominator.astype(float)
    d["rate_per_1000"] = 1000 * d.deaths_weighted / d.live_births
    ref = d[d.category_code == d.rate_type.map(IMR_REFERENCE)]
    ref = ref.rename(columns={"rate_per_1000": "ref_rate"})[["data_year", "rate_type", "ref_rate"]]
    d = d.merge(ref, on=["data_year", "rate_type"], how="left")
    comparable = (d.group_kind == "valid") & d.ref_rate.notna()
    d["is_reference"] = d.category_code == d.rate_type.map(IMR_REFERENCE)
    d["rate_ratio"] = np.where(comparable & ~d.is_reference, d.rate_per_1000 / d.ref_rate, np.nan)
    d["share_of_deaths_pct"] = np.where(
        d.rate_type.isin(["death_age_group", "preterm_status", "lbw_status"]),
        100
        * d.deaths_weighted
        / d.groupby(["data_year", "rate_type"]).deaths_weighted.transform("sum"),
        np.nan,
    )
    small = ((d.deaths_observed > 0) & (d.deaths_observed < threshold)) | (
        (d.live_births > 0) & (d.live_births < threshold)
    )
    d["is_suppressed"] = small
    num = ["deaths_observed", "deaths_weighted", "live_births", "rate_per_1000", "rate_ratio"]
    num += ["share_of_deaths_pct"]
    d.loc[small, num] = np.nan
    d["display_deaths"] = d.deaths_weighted.map(fmt_int)
    d["display_births"] = d.live_births.map(fmt_int)
    d["display_rate"] = d.rate_per_1000.map(lambda v: fmt_dec(v, 2))
    d["display_ratio"] = d.rate_ratio.map(lambda v: fmt_dec(v, 1) + " lần" if pd.notna(v) else "")
    d["display_share"] = d.share_of_deaths_pct.map(lambda v: fmt_dec(v, 1))
    for c in ("display_deaths", "display_births", "display_rate", "display_ratio", "display_share"):
        d.loc[small, c] = SUPPRESSED_TEXT
    d["axis_label"] = d.category_label
    d["unit"] = "‰ (trên 1.000 ca sinh sống)"
    d["method_note"] = (
        "Tỷ suất giai đoạn (period), không phải theo đoàn hệ sinh; tử số ước tính có trọng số RECWT"
    )
    d["suppression_threshold"] = threshold
    d["is_safe_for_public_serving"] = False
    d["serving_version"] = SERVING_VERSION
    keep = [
        "data_year",
        "rate_type",
        "rate_type_label",
        "category_code",
        "category_label",
        "axis_label",
        "group_kind",
        "is_reference",
        "deaths_observed",
        "deaths_weighted",
        "live_births",
        "rate_per_1000",
        "rate_ratio",
        "share_of_deaths_pct",
        "is_suppressed",
        "display_deaths",
        "display_births",
        "display_rate",
        "display_ratio",
        "display_share",
        "unit",
        "method_note",
        "suppression_threshold",
        "is_safe_for_public_serving",
        "serving_version",
    ]
    return d[keep].sort_values(["rate_type", "data_year", "category_code"])


def infant_deaths(itrend: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """Linked infant deaths per year and scope. Territories: counts only, no rate (D-14)."""
    d = itrend.copy()
    d["scope_label"] = d.population_scope.map(
        {"US_PERIOD": "Mỹ (50 bang + DC)", "LINKED_TERRITORIES_PERIOD": "Lãnh thổ (chỉ số ca)"}
    )
    d["deaths_observed"] = d.observed_linked_deaths.astype(float)
    d["deaths_weighted"] = d.weighted_period_death_estimate.astype(float)
    d["deaths_neonatal"] = d.weighted_neonatal_death_estimate.astype(float)
    d["deaths_postneonatal"] = d.weighted_postneonatal_death_estimate.astype(float)
    small = (d.deaths_observed > 0) & (d.deaths_observed < threshold)
    d["is_suppressed"] = small
    d.loc[small, ["deaths_observed", "deaths_weighted", "deaths_neonatal"]] = np.nan
    d.loc[small, "deaths_postneonatal"] = np.nan
    d["display_deaths"] = d.deaths_weighted.map(fmt_int)
    d.loc[small, "display_deaths"] = SUPPRESSED_TEXT
    d["suppression_threshold"] = threshold
    d["is_safe_for_public_serving"] = False
    d["serving_version"] = SERVING_VERSION
    keep = [
        "data_year",
        "population_scope",
        "scope_label",
        "deaths_observed",
        "deaths_weighted",
        "deaths_neonatal",
        "deaths_postneonatal",
        "is_suppressed",
        "display_deaths",
        "suppression_threshold",
        "is_safe_for_public_serving",
        "serving_version",
    ]
    return d[keep].sort_values(["population_scope", "data_year"])


# ------------------------------------------------------------- country indicators (UC4, G-K11)
SOURCE_LABEL = {"who_gho": "WHO", "unicef": "UNICEF", "worldbank_wdi": "World Bank"}
SERIES_VI = {
    ("who_gho", "PRETERMBIRTH_RATE"): "Tỷ lệ sinh non (%)",
    ("who_gho", "PRETERMBIRTH_NUMBER"): "Số ca sinh non (ca)",
    ("unicef", "NT_BW_LBW"): "Tỷ lệ nhẹ cân (%)",
    ("who_gho", "LBW_PREVALENCE"): "Tỷ lệ nhẹ cân (%)",
    ("worldbank_wdi", "SP.DYN.IMRT.IN"): "Tử vong dưới 1 tuổi (/1.000 ca sinh sống)",
    ("worldbank_wdi", "SH.DYN.NMRT"): "Tử vong sơ sinh < 28 ngày (/1.000 ca sinh sống)",
    ("worldbank_wdi", "SH.DYN.MORT"): "Tử vong dưới 5 tuổi (/1.000 ca sinh sống)",
    ("worldbank_wdi", "SH.STA.MMRT"): "Tử vong mẹ (ước tính mô hình, /100.000 ca sinh sống)",
    ("worldbank_wdi", "SH.STA.BRTC.ZS"): "Ca sinh có nhân viên y tế có kỹ năng đỡ (% tổng ca sinh)",
    ("worldbank_wdi", "SH.STA.ANVC.ZS"): "Phụ nữ mang thai được khám thai (%)",
    ("worldbank_wdi", "SH.PRG.ANEM"): "Thiếu máu ở phụ nữ mang thai (%)",
    ("worldbank_wdi", "SH.ANM.ALLW.ZS"): "Thiếu máu ở phụ nữ 15–49 tuổi (% phụ nữ)",
    ("worldbank_wdi", "SP.ADO.TFRT"): "Sinh con ở tuổi vị thành niên (/1.000 phụ nữ 15–19 tuổi)",
}
UNIT_VI = {"percent": "%", "births": "ca"}
WDI_UNIT_NOTE = "đơn vị theo tên chỉ số nguồn (WDI không có trường đơn vị)"
AREA_LABEL = {
    "country": "Quốc gia",
    "region": "Khu vực",
    "world": "Toàn cầu",
    "income_group": "Nhóm thu nhập",
}


def country_trend(
    trend: pd.DataFrame, indicators: pd.DataFrame, threshold: int = THRESHOLD
) -> pd.DataFrame:
    """One row per source series × area × year. Series stay separate (source system + code).

    Nothing is averaged or added across countries or sources. Rank among countries is given
    within one series and year only. WDI has no unit in the data: the unit is the one in the
    indicator name (``unit_label`` says so).
    """
    dim = indicators[["source_system", "source_indicator_code", "indicator_name", "silver_unit"]]
    d = trend.merge(
        dim.drop_duplicates(), on=["source_system", "source_indicator_code"], how="left"
    )
    d["series_id"] = d.source_system + ":" + d.source_indicator_code
    d["source_label"] = d.source_system.map(SOURCE_LABEL)
    d["indicator_vi"] = [
        SERIES_VI.get((a, b), n)
        for a, b, n in zip(d.source_system, d.source_indicator_code, d.indicator_name, strict=True)
    ]
    d["series_label"] = d.indicator_vi + " — " + d.source_label
    d["unit_label"] = d.silver_unit.map(UNIT_VI).fillna(WDI_UNIT_NOTE)
    d["area_type_label"] = d.area_type.map(AREA_LABEL).fillna(d.area_type)
    d["value"] = d.indicator_value.astype(float)
    ctry = d.area_type == "country"
    grp = ["series_id", "data_year"]
    cval = d.value.where(ctry)
    by = [d[k] for k in grp]
    d["rank_desc"] = cval.groupby(by).rank(ascending=False, method="min")
    d["n_countries"] = cval.groupby(by).transform("count").where(ctry)
    last = d.groupby(["series_id", "area_type"]).data_year.transform("max")
    d["is_latest_year"] = d.data_year == last
    d["is_vietnam"] = d.country_iso3 == "VNM"
    d["is_usa"] = d.country_iso3 == "USA"
    world = d.area_type == "world"
    d["highlight"] = np.where(
        d.is_vietnam, "Việt Nam", np.where(d.is_usa, "Mỹ", np.where(world, "Toàn cầu", "Khác"))
    )
    d["area_display"] = np.where(d.highlight != "Khác", d.highlight, d.area_name)
    d["display_value"] = d.value.map(lambda v: fmt_dec(v, 2))
    d["display_rank"] = [
        f"{int(r)}/{int(n)}" if pd.notna(r) else ""
        for r, n in zip(d.rank_desc, d.n_countries, strict=True)
    ]
    d["has_consecutive_previous_year"] = d.has_consecutive_previous_year.astype(bool)
    d["change_from_previous_year"] = d.change_from_previous_year.astype(float).where(
        d.has_consecutive_previous_year
    )
    d["suppression_threshold"] = threshold
    d["is_safe_for_public_serving"] = False
    d["serving_version"] = SERVING_VERSION
    keep = [
        "series_id",
        "source_system",
        "source_label",
        "source_indicator_code",
        "series_label",
        "indicator_vi",
        "estimate_type",
        "area_type",
        "area_type_label",
        "area_code",
        "country_iso3",
        "area_name",
        "area_display",
        "data_year",
        "value",
        "value_low",
        "value_high",
        "unit_label",
        "rank_desc",
        "n_countries",
        "highlight",
        "is_latest_year",
        "is_vietnam",
        "is_usa",
        "change_from_previous_year",
        "display_value",
        "display_rank",
        "suppression_threshold",
        "is_safe_for_public_serving",
        "serving_version",
    ]
    out = d[keep].copy()
    out["country_iso3"] = out.country_iso3.fillna("")
    return out.sort_values(["series_id", "area_type", "area_name", "data_year"])


def country_coverage(cov: pd.DataFrame, indicators: pd.DataFrame | None = None) -> pd.DataFrame:
    """Coverage per source series × area type, labelled; WHO–UNICEF overlap stays conditional.

    ``in_trend`` marks the 12 series of the M4 analytical scope (the ones in viz_country_trend);
    the others are context series kept for completeness, labelled with the source name.
    """
    d = cov.copy()
    d["series_id"] = d.source_system + ":" + d.source_indicator_code
    d["source_label"] = d.source_system.map(SOURCE_LABEL)
    names = {}
    if indicators is not None:
        names = dict(
            zip(
                zip(indicators.source_system, indicators.source_indicator_code, strict=True),
                indicators.indicator_name,
                strict=True,
            )
        )
    d["indicator_vi"] = [
        SERIES_VI.get((a, b), names.get((a, b), b))
        for a, b in zip(d.source_system, d.source_indicator_code, strict=True)
    ]
    d["in_trend"] = [
        (a, b) in SERIES_VI for a, b in zip(d.source_system, d.source_indicator_code, strict=True)
    ]
    d["series_label"] = d.indicator_vi + " — " + d.source_label
    d["area_type_label"] = d.area_type.map(AREA_LABEL).fillna(d.area_type)
    keep = [
        "series_id",
        "series_label",
        "source_label",
        "source_indicator_code",
        "in_trend",
        "area_type",
        "area_type_label",
        "n_observations",
        "n_valid",
        "n_country_iso3",
        "n_years",
        "first_year",
        "last_year",
        "n_comparable_country_years",
        "n_equal_values",
        "n_different_values",
        "mean_absolute_difference",
        "max_absolute_difference",
    ]
    out = d[keep].copy()
    out["is_safe_for_public_serving"] = False
    out["serving_version"] = SERVING_VERSION
    return out.sort_values(["series_id", "area_type"])


# ---------------------------------------------------------------------------- TPEHG coverage
def tpehg_coverage(tp: pd.DataFrame) -> pd.DataFrame:
    """Three callout metrics: recordings with a full signal, observed sample points, share."""
    r = tp.iloc[0]
    rec, ok = int(r.recordings), int(r.streamed_recordings)
    obs, exp = int(r.observed_points), int(r.expected_points)
    rows = [
        ("recordings", "Số bản ghi có tín hiệu đầy đủ", ok, rec, 100 * ok / rec, f"{ok}/{rec}"),
        (
            "sample_points",
            "Điểm mẫu quan sát / kỳ vọng",
            obs,
            exp,
            100 * obs / exp,
            f"{fmt_int(obs)} / {fmt_int(exp)}",
        ),
    ]
    out = pd.DataFrame(
        rows, columns=["metric", "metric_label", "numerator", "denominator", "pct", "display"]
    )
    out["display_pct"] = out.pct.map(lambda v: fmt_dec(v, 2) + " %")
    out["note"] = "Độ phủ dữ liệu exploratory; không phải kết quả mô hình hay phủ toàn cohort"
    out["source"] = "PhysioNet TPEHG (ODC-By)"
    out["is_safe_for_public_serving"] = False
    out["serving_version"] = SERVING_VERSION
    return out


# ------------------------------------------------------------------------------ build + checks
CORE_TABLES = (
    "viz_kpi_annual",
    "viz_kpi_trend_change",
    "viz_kpi_monthly",
    "viz_maternal_age",
    "viz_maternal_education",
    "viz_maternal_education_code",
    "viz_data_quality",
)
EXTRA_TABLES = (
    "viz_birth_weight",
    "viz_factor_comparison",
    "viz_factor_ranking",
    "viz_crosstab_age",
    "viz_infant_mortality",
    "viz_infant_deaths",
    "viz_country_trend",
    "viz_country_coverage",
    "viz_tpehg_coverage",
)
TABLES = CORE_TABLES + EXTRA_TABLES
FACTOR_MARTS = (
    "mart_maternal_risk",
    "mart_extended_factor_outcome",
    "mart_maternal_anthropometry_outcome",
    "mart_infant_factor_outcome",
)


def build(marts: dict[str, pd.DataFrame], threshold: int = THRESHOLD) -> dict[str, pd.DataFrame]:
    """All serving tables (keys of ``marts`` are the short mart names of the package).

    The 4 natality marts are required; every other table is built when its inputs are present.
    """
    rate, trend = marts["mart_ptb_lbw_rate"], marts["mart_birth_trend"]
    mat, dq = marts["mart_maternal_risk"], marts["mart_data_quality"]
    annual = kpi_annual(rate, threshold)
    out = {
        "viz_kpi_annual": annual,
        "viz_kpi_trend_change": kpi_trend_change(annual),
        "viz_kpi_monthly": kpi_monthly(trend, threshold),
        "viz_maternal_age": maternal_age(mat, threshold),
        "viz_maternal_education": maternal_education(rate, threshold),
        "viz_maternal_education_code": maternal_education_code(rate, threshold),
        "viz_data_quality": data_quality(dq, threshold),
    }
    if "mart_birth_weight_outcome" in marts:
        out["viz_birth_weight"] = birth_weight(marts["mart_birth_weight_outcome"], threshold)
    if all(m in marts for m in FACTOR_MARTS):
        fc = factor_comparison(marts, threshold)
        out["viz_factor_comparison"] = fc
        out["viz_factor_ranking"] = factor_ranking(fc)
    if "mart_factor_cross_tab" in marts:
        out["viz_crosstab_age"] = crosstab_age(marts["mart_factor_cross_tab"], threshold)
    if "mart_infant_mortality_rate" in marts:
        out["viz_infant_mortality"] = infant_mortality(
            marts["mart_infant_mortality_rate"], threshold
        )
    if "mart_infant_death_trend" in marts:
        out["viz_infant_deaths"] = infant_deaths(marts["mart_infant_death_trend"], threshold)
    if "mart_country_health_trend" in marts and "dim_health_indicator" in marts:
        out["viz_country_trend"] = country_trend(
            marts["mart_country_health_trend"], marts["dim_health_indicator"], threshold
        )
    if "mart_country_indicator_coverage" in marts:
        out["viz_country_coverage"] = country_coverage(
            marts["mart_country_indicator_coverage"], marts.get("dim_health_indicator")
        )
    if "tpehg_overall_coverage_summary" in marts:
        out["viz_tpehg_coverage"] = tpehg_coverage(marts["tpehg_overall_coverage_summary"])
    return out


def checks(
    tables: dict[str, pd.DataFrame],
    threshold: int = THRESHOLD,
    marts: dict[str, pd.DataFrame] | None = None,
) -> list[dict]:
    """Display-correctness checks run on every build (S-xx). All must pass before serving."""
    res: list[dict] = []

    def add(cid: str, desc: str, ok: object, obs: object = "", exp: object = "") -> None:
        res.append(dict(check_id=cid, desc=desc, ok=bool(ok), observed=obs, expected=exp))

    a = tables["viz_kpi_annual"]
    main = a[a.cohort_id == MAIN_COHORT].set_index(["outcome", "data_year"]).rate_pct
    for (o, y), ref in REFERENCE_PCT.items():
        if (o, y) in main.index:
            got = float(main.loc[(o, y)])
            add(
                "S-01",
                f"{o} {y} (us_all) ≈ CDC/NCHS ±{REFERENCE_TOL}",
                abs(got - ref) <= REFERENCE_TOL,
                round(got, 4),
                ref,
            )

    m = (
        tables["viz_kpi_monthly"]
        .groupby(["cohort_id", "data_year", "outcome"])[["n_births", "numerator", "denominator"]]
        .sum()
    )
    y = a.set_index(["cohort_id", "data_year", "outcome"])[["n_births", "numerator", "denominator"]]
    if not tables["viz_kpi_monthly"].is_suppressed.any():
        add(
            "S-02",
            "Σ 12 tháng = năm (births, tử số, mẫu số)",
            m.sort_index().equals(y.sort_index()),
        )

    count_tables = [
        "viz_kpi_annual",
        "viz_kpi_monthly",
        "viz_maternal_age",
        "viz_maternal_education",
        "viz_maternal_education_code",
        "viz_birth_weight",
        "viz_factor_comparison",
    ]
    for name in count_tables:
        if name not in tables:
            continue
        t = tables[name]
        shown = t[~t.is_suppressed & (t.n_births > 0)]
        parts = [shown.n_births, shown.numerator, shown.denominator - shown.numerator]
        bad = int(pd.concat([(p > 0) & (p < threshold) for p in parts], axis=1).any(axis=1).sum())
        add("S-03", f"{name}: không còn ô hiển thị có count 1..{threshold - 1}", bad == 0, bad, 0)
        sz = t[t.n_births.fillna(-1) == 0]
        add(
            "S-04",
            f"{name}: structural zero không bị che, hiện '{STRUCTURAL_ZERO_TEXT}'",
            (~sz.is_suppressed).all() and (sz.display_births == STRUCTURAL_ZERO_TEXT).all(),
            len(sz),
        )
        add(
            "S-05",
            f"{name}: is_safe_for_public_serving = FALSE",
            (~t.is_safe_for_public_serving).all(),
        )
        hidden = t[t.is_suppressed]
        add(
            "S-06",
            f"{name}: ô bị che không lộ số",
            hidden[["n_births", "numerator", "rate_pct"]].isna().all().all()
            and (hidden.display_rate == SUPPRESSED_TEXT).all(),
            len(hidden),
        )

    tot = a.set_index(["cohort_id", "data_year", "outcome"]).n_births
    for name in (
        "viz_maternal_age",
        "viz_maternal_education",
        "viz_maternal_education_code",
        "viz_factor_comparison",
    ):
        if name not in tables:
            continue
        t = tables[name]
        miss = t[t.group_kind == "missing"]
        add(
            "S-07",
            f"{name}: khối thiếu thông tin không có RR/RD",
            miss[["rr", "rd_pp"]].isna().all().all(),
        )
        keys = ["cohort_id", "data_year", "outcome"] + (
            ["factor"] if name == "viz_factor_comparison" else []
        )
        if not t.is_suppressed.any():
            s = t.groupby(keys).n_births.sum()
            add(
                "S-08",
                f"{name}: Σ nhóm = tổng năm × cohort",
                _aligned(s.sort_index(), tot, "factor" in keys),
            )

    if "viz_birth_weight" in tables:
        b = tables["viz_birth_weight"]
        add(
            "S-09",
            "viz_birth_weight: ELBW ≤ VLBW ≤ LBW (lồng nhau) và cùng mẫu số",
            _nested(b),
        )
        yr = b[(b.period_type == "annual") & (b.outcome == "lbw") & ~b.is_suppressed]
        ann = a[a.outcome == "lbw"].set_index(["cohort_id", "data_year"])
        same = yr.set_index(["cohort_id", "data_year"])[["numerator", "denominator"]].astype(float)
        add(
            "S-09b",
            "viz_birth_weight: LBW năm = viz_kpi_annual (tử số, mẫu số)",
            same.equals(ann.loc[same.index, ["numerator", "denominator"]].astype(float)),
        )
        mo = b[(b.period_type == "monthly") & ~b.is_suppressed]
        ms = mo.groupby(["cohort_id", "data_year", "outcome"])[["numerator", "denominator"]].sum()
        ys = (
            b[b.period_type == "annual"]
            .set_index(["cohort_id", "data_year", "outcome"])[["numerator", "denominator"]]
            .reindex(ms.index)
        )
        if not b.is_suppressed.any():
            add(
                "S-09c",
                "viz_birth_weight: Σ 12 tháng = năm",
                ms.astype(float).equals(ys.astype(float)),
            )

    if "viz_infant_mortality" in tables:
        t = tables["viz_infant_mortality"]
        v = t[~t.is_suppressed]
        tot_i = v[v.rate_type == "infant_total"].set_index("data_year")
        ok_sum = True
        for rt in ("death_age_group", "preterm_status", "lbw_status"):
            s = v[v.rate_type == rt].groupby("data_year").deaths_weighted.sum()
            ok_sum &= bool(np.allclose(s, tot_i.deaths_weighted.reindex(s.index)))
        add("S-12", "viz_infant_mortality: Σ thành phần = tổng tử vong (RECWT)", ok_sum)
        add(
            "S-12b",
            "viz_infant_mortality: tỷ suất = 1.000 × tử số / ca sinh sống",
            np.allclose(v.rate_per_1000, 1000 * v.deaths_weighted / v.live_births),
        )
        add(
            "S-12c",
            "viz_infant_mortality: khối thiếu thông tin không có tỷ số",
            t[t.group_kind == "missing"].rate_ratio.isna().all(),
        )
        add(
            "S-12d",
            "viz_infant_mortality: chỉ phạm vi US_PERIOD, không dòng lãnh thổ/nguyên nhân",
            set(t.rate_type) <= set(IMR_TYPE_LABEL),
            sorted(set(t.rate_type)),
        )

    if "viz_country_trend" in tables and marts is not None:
        c = tables["viz_country_trend"]
        src = marts["mart_country_health_trend"]
        add("S-13", "viz_country_trend: số dòng = mart nguồn", len(c) == len(src), len(c), len(src))
        add(
            "S-13b",
            "viz_country_trend: giá trị = nguồn (không làm tròn/trung bình)",
            np.allclose(
                c.sort_values(["series_id", "area_code", "data_year"]).value.to_numpy(float),
                src.assign(series_id=src.source_system + ":" + src.source_indicator_code)
                .sort_values(["series_id", "area_code", "data_year"])
                .indicator_value.to_numpy(float),
            ),
        )
        add(
            "S-13c",
            "viz_country_trend: chuỗi WHO và UNICEF LBW tách riêng (series_id khác nhau)",
            c.series_id.nunique()
            == src.drop_duplicates(["source_system", "source_indicator_code"]).shape[0],
        )
        wdi = c[c.source_system == "worldbank_wdi"]
        add(
            "S-13d",
            "viz_country_trend: WDI không tự gán đơn vị",
            (wdi.unit_label == WDI_UNIT_NOTE).all(),
        )

    if "viz_tpehg_coverage" in tables:
        tp = tables["viz_tpehg_coverage"]
        rec = tp[tp.metric == "recordings"].iloc[0]
        pts = tp[tp.metric == "sample_points"].iloc[0]
        add(
            "S-14",
            "viz_tpehg_coverage: 3/300 bản ghi, 0,9923% điểm mẫu",
            (rec.numerator, rec.denominator) == (3, 300) and abs(pts.pct - 0.9923) < 1e-4,
            f"{int(rec.numerator)}/{int(rec.denominator)}",
            "3/300",
        )

    if "viz_crosstab_age" in tables:
        x = tables["viz_crosstab_age"]
        hid = x[x.is_suppressed]
        add(
            "S-15",
            "viz_crosstab_age: ô bị che không lộ số",
            hid[["births_exposed", "rate_exposed_pct", "rr"]].isna().all().all(),
            len(hid),
        )

    if (
        "viz_maternal_education_code" in tables
        and marts is not None
        and "dim_mother_education" in marts
    ):
        dim = marts["dim_mother_education"]
        dim = dim[dim.is_education_eligible.fillna(False).astype(bool)]
        got = {
            str(int(float(k))): v
            for k, v in dim.drop_duplicates("education_code")
            .set_index("education_code")
            .label_vi.to_dict()
            .items()
        }
        add("S-10", "EDU_LABELS = label_vi của dim_mother_education", got == EDU_LABELS)
    return res


def _aligned(s: pd.Series, tot: pd.Series, by_factor: bool) -> bool:
    """Σ n_births of every factor × cohort × year × outcome equals the annual cohort total."""
    idx = s.index
    if by_factor:
        idx = idx.droplevel("factor")
    exp = tot.reindex(idx).to_numpy(float)
    return bool(np.allclose(s.to_numpy(float), exp))


def _nested(b: pd.DataFrame) -> bool:
    v = b[~b.is_suppressed].assign(month=b.birth_month.fillna(0))
    v = v.pivot_table(
        index=["cohort_id", "period_type", "data_year", "month"],
        columns="outcome",
        values="numerator",
    )
    return bool(((v.elbw <= v.vlbw) & (v.vlbw <= v.lbw)).all()) and len(v) > 0


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(
    tables: dict[str, pd.DataFrame],
    out_dir: Path,
    package: dict,
    check_rows: list[dict],
) -> Path:
    """CSV (UTF-8) per table + serving_manifest.json with sha256 and source snapshots.

    ``package`` is the package manifest (``manifest.json``); its files are the pinned sources.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, df in tables.items():
        p = out_dir / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8")
        files[p.name] = dict(rows=len(df), columns=list(df.columns), sha256=_sha256(p))
    pd.DataFrame(check_rows).to_csv(out_dir / "serving_checks.csv", index=False, encoding="utf-8")
    sources = {
        g.table_name(f["path"]): dict(
            path=f["path"], snapshot_id=str(f.get("snapshot_id")), sha256=f.get("sha256")
        )
        for f in package.get("files", [])
    }
    meta = dict(
        serving_version=SERVING_VERSION,
        package_id=package.get("package_id"),
        suppression_threshold=THRESHOLD,
        is_safe_for_public_serving=False,
        public_serving_approved=package.get("public_serving_approved"),
        sources=sources,
        files=files,
        checks_passed=all(c["ok"] for c in check_rows),
    )
    path = out_dir / "serving_manifest.json"
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


INPUT_MARTS = (
    "mart_ptb_lbw_rate",
    "mart_birth_trend",
    "mart_birth_weight_outcome",
    "mart_maternal_risk",
    "mart_extended_factor_outcome",
    "mart_maternal_anthropometry_outcome",
    "mart_infant_factor_outcome",
    "mart_factor_cross_tab",
    "mart_data_quality",
    "mart_infant_mortality_rate",
    "mart_infant_death_trend",
    "mart_country_health_trend",
    "mart_country_indicator_coverage",
    "dim_health_indicator",
    "dim_mother_education",
    "tpehg_overall_coverage_summary",
)


def load_package(root: Path) -> tuple[dict[str, pd.DataFrame], dict, list[dict]]:
    """Verify the R2 package (checksums, manifest, scope) and load the aggregate tables."""
    manifest, release, in_checks = g.verify_package(root)
    in_checks += g.scope_checks(root, manifest, release)
    for flag in ("publication_activated", "public_serving_approved", "external_upload_authorized"):
        in_checks.append(
            dict(
                check_id="IN-05",
                desc=f"{flag} = FALSE (chỉ dùng nội bộ)",
                ok=manifest.get(flag) is False,
                observed=manifest.get(flag),
                expected=False,
            )
        )
    marts = {n: g.load_table(root, manifest, n) for n in INPUT_MARTS}
    return marts, manifest, in_checks


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--package", type=Path, required=True, help="gold_release_030_r2_handoff_02")
    ap.add_argument("--out", type=Path, required=True, help="output folder (keep it out of Git)")
    ap.add_argument(
        "--m5-results",
        type=Path,
        default=None,
        help="notebooks/ml/results: add the M5 statistical tables (viz_m5_*)",
    )
    args = ap.parse_args(argv)

    marts, manifest, in_checks = load_package(args.package)
    if not all(c["ok"] for c in in_checks):
        for c in in_checks:
            if not c["ok"]:
                print(f"FAIL {c['check_id']} {c['desc']}: {c['observed']} != {c['expected']}")
        print("Input checks failed; nothing written.")
        return 1
    tables = build(marts)
    out_checks = checks(tables, marts=marts)
    if args.m5_results is not None:
        from transform.viz import m5_serving

        tables |= m5_serving.build(args.m5_results)
        out_checks += m5_serving.checks(
            tables, tables["viz_kpi_annual"], MAIN_COHORT, COMPARE_COHORT
        )
    path = write(tables, args.out, manifest, in_checks + out_checks)
    failed = [c for c in out_checks if not c["ok"]]
    for c in out_checks:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['check_id']} {c['desc']}")
    print(f"{len(tables)} tables -> {args.out} ({path.name}); failed checks: {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
