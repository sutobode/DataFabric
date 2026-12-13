"""Member 6 serving layer: display-ready tables for the dashboard, built from the 4 Gold marts.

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

Reads only the aggregate marts (never ``stat_birth_analysis``). All output stays internal:
``is_safe_for_public_serving`` is FALSE until M3 publishes the release.

Usage::

    python -m transform.viz.m6_serving --manifest <gold-handoff>/manifest.json --out <dir>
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
    cells: pd.DataFrame, set_keys: Sequence[str], threshold: int = THRESHOLD
) -> pd.Series:
    """D-08 on wide cells (one row per cell, both outcomes): '', 'primary' or 'complementary'.

    ``set_keys`` identify each set of cells that adds up to a published total.
    """
    cells = cells.reset_index(drop=True)
    p = g.primary_suppression(cells, threshold)
    c = g.complementary_suppression(cells, p, set_keys) & ~p
    return pd.Series(np.where(p, "primary", np.where(c, "complementary", "")), index=cells.index)


def _long(cells: pd.DataFrame, keep: Sequence[str]) -> pd.DataFrame:
    """Wide cells -> one row per cell × outcome with numerator/denominator/rate/Wilson CI."""
    parts = []
    for o in g.OUTCOMES:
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
                outcome_label=g.OUTCOMES[o][4],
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
    out["is_notable"] = out.is_notable.fillna(False).astype(bool)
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
    return _group_table(rows, group, valid, g.AGE_GROUP_ORDER, g.AGE_REFERENCE, labels, threshold)


def _education_rows(rate: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    rows = rate[rate.stratum_type == "education"].reset_index(drop=True)
    return rows, rows.is_education_eligible.fillna(False).astype(bool)


def _missing_group(status: pd.Series) -> pd.Series:
    return status.astype(str).map(lambda s: f"{MISSING_BLOCK}: {g.MISSING_LABELS.get(s, s)}")


def maternal_education(rate: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """G-K06/K07: 4 education groups (D-07) + missing statuses; reference 'Cử nhân trở lên'."""
    rows, valid = _education_rows(rate)
    group = rows.education_code.astype(str).map(g.EDU_GROUP4)
    group = group.where(valid, _missing_group(rows.education_status))
    return _group_table(rows, group, valid, g.EDU_GROUP_ORDER, g.EDU_REFERENCE, None, threshold)


def maternal_education_code(rate: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """The 8 source codes (kept next to the 4 groups, D-07); reference code 6."""
    rows, valid = _education_rows(rate)
    code = rows.education_code.astype(str).str.replace(r"\.0$", "", regex=True)
    group = code.where(valid, _missing_group(rows.education_status))
    labels = {k: v[1] for k, v in g.EDU_LABELS.items()}
    return _group_table(rows, group, valid, list(g.EDU_LABELS), "6", labels, threshold)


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


# ------------------------------------------------------------------------------ build + checks
TABLES = (
    "viz_kpi_annual",
    "viz_kpi_trend_change",
    "viz_kpi_monthly",
    "viz_maternal_age",
    "viz_maternal_education",
    "viz_maternal_education_code",
    "viz_data_quality",
)


def build(marts: dict[str, pd.DataFrame], threshold: int = THRESHOLD) -> dict[str, pd.DataFrame]:
    """All serving tables from the 4 marts (keys as in ``m4_gold.MARTS``)."""
    rate, trend = marts["mart_ptb_lbw_rate"], marts["mart_birth_trend"]
    mat, dq = marts["mart_maternal_risk"], marts["mart_data_quality"]
    annual = kpi_annual(rate, threshold)
    return {
        "viz_kpi_annual": annual,
        "viz_kpi_trend_change": kpi_trend_change(annual),
        "viz_kpi_monthly": kpi_monthly(trend, threshold),
        "viz_maternal_age": maternal_age(mat, threshold),
        "viz_maternal_education": maternal_education(rate, threshold),
        "viz_maternal_education_code": maternal_education_code(rate, threshold),
        "viz_data_quality": data_quality(dq, threshold),
    }


def checks(tables: dict[str, pd.DataFrame], threshold: int = THRESHOLD) -> list[dict]:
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

    for name in (
        "viz_kpi_annual",
        "viz_kpi_monthly",
        "viz_maternal_age",
        "viz_maternal_education",
        "viz_maternal_education_code",
    ):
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

    for name in ("viz_maternal_age", "viz_maternal_education", "viz_maternal_education_code"):
        t = tables[name]
        miss = t[t.group_kind == "missing"]
        add(
            "S-07",
            f"{name}: khối thiếu thông tin không có RR/RD",
            miss[["rr", "rd_pp"]].isna().all().all(),
        )
        tot = a.set_index(["cohort_id", "data_year", "outcome"]).n_births
        if not t.is_suppressed.any():
            s = t.groupby(["cohort_id", "data_year", "outcome"]).n_births.sum()
            add(
                "S-08",
                f"{name}: Σ nhóm = tổng năm × cohort",
                s.sort_index().equals(tot.reindex(s.index).astype(float)),
            )
    return res


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(
    tables: dict[str, pd.DataFrame], out_dir: Path, manifest: dict, check_rows: list[dict]
) -> Path:
    """CSV (UTF-8) per table + serving_manifest.json with sha256 and source snapshots."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, df in tables.items():
        p = out_dir / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8")
        files[p.name] = dict(rows=len(df), columns=list(df.columns), sha256=_sha256(p))
    pd.DataFrame(check_rows).to_csv(out_dir / "serving_checks.csv", index=False, encoding="utf-8")
    sources = {
        Path(k).stem: dict(snapshot_id=str(v.get("snapshot_id")), sha256=v.get("sha256"))
        for k, v in manifest.get("files", {}).items()
        if Path(k).stem in g.MARTS
    }
    meta = dict(
        serving_version=SERVING_VERSION,
        release_id=g.APPROVED_RELEASE_ID,
        suppression_threshold=THRESHOLD,
        is_safe_for_public_serving=False,
        sources=sources,
        files=files,
        checks_passed=all(c["ok"] for c in check_rows),
    )
    path = out_dir / "serving_manifest.json"
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", type=Path, required=True, help="manifest.json of the Gold export")
    ap.add_argument(
        "--csv-root", type=Path, default=None, help="folder of the CSVs (default: manifest folder)"
    )
    ap.add_argument("--out", type=Path, required=True, help="output folder (keep it out of Git)")
    args = ap.parse_args(argv)

    marts, manifest, in_checks = g.load_gold(args.manifest, args.csv_root)
    in_checks += g.scope_checks(manifest, marts)
    missing = [m for m in g.MARTS if m not in marts]
    if missing or not all(c["ok"] for c in in_checks):
        for c in in_checks:
            if not c["ok"]:
                print(f"FAIL {c['check_id']} {c['desc']}: {c['observed']} != {c['expected']}")
        print(f"Input checks failed (missing marts: {missing}); nothing written.")
        return 1
    tables = build(marts)
    out_checks = checks(tables)
    path = write(tables, args.out, manifest, in_checks + out_checks)
    failed = [c for c in out_checks if not c["ok"]]
    for c in in_checks + out_checks:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['check_id']} {c['desc']}")
    print(f"{len(tables)} tables -> {args.out} ({path.name}); failed checks: {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
