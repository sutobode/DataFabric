"""Member 4 analytics on the Gold aggregate marts (descriptive EDA and KPI helpers).

Reads only the four aggregate marts exported by ``docs/gold/handoff/export-tools``:
``mart_ptb_lbw_rate``, ``mart_birth_trend``, ``mart_maternal_risk``, ``mart_data_quality``.
It never reads ``stat_birth_analysis`` (Member 5 microdata), runs no hypothesis test or model
(Member 5) and draws no dashboard (Member 6).

Roll-up rule everywhere: SUM(numerator) / SUM(denominator). Never AVG(rate), never add
overlapping cohorts, totals to strata, or one factor to another.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

ENGINE_VERSION = "gold-1.0.0"
Z95 = 1.959963984540054

MARTS = ("mart_ptb_lbw_rate", "mart_birth_trend", "mart_maternal_risk", "mart_data_quality")

# Scope approved by Member 4 (docs/analytics/m4-business-approval.md). A different snapshot or
# contract means the approval does not apply and the notebook must be re-run and re-approved.
APPROVED_RELEASE_ID = "gold_release_2021_2024_r1"
APPROVED_SCOPE = {
    "mart_ptb_lbw_rate": {
        "product_id": "core.mart_ptb_lbw_rate",
        "publication_id": "gold_test_marts_2021_2024_01",
        "snapshot_id": "9065534424054956328",
        "contracts": {"kpi_contract_version": "exploratory_0.1.0"},
    },
    "mart_birth_trend": {
        "product_id": "core.mart_birth_trend",
        "publication_id": "gold_test_marts_2021_2024_01",
        "snapshot_id": "1577082761990391575",
        "contracts": {"kpi_contract_version": "exploratory_0.1.0"},
    },
    "mart_maternal_risk": {
        "product_id": "maternal.mart_maternal_risk",
        "publication_id": "gold_test_maternal_2021_2024_01",
        "snapshot_id": "3066056493354283186",
        "contracts": {
            "kpi_contract_version": "exploratory_0.1.0",
            "factor_contract_version": "maternal_descriptive_0.1.0",
        },
    },
    "mart_data_quality": {
        "product_id": "dq.mart_data_quality",
        "publication_id": "gold_test_dq_2021_2024_01",
        "snapshot_id": "8869597602217907275",
        "contracts": {"metric_contract_version": "dq_exploratory_0.1.0"},
    },
}

COHORTS = {
    "us_all_exploratory_v1": "US (in_us_total), mọi plurality",
    "us_resident_exploratory_v1": "US, chỉ cư dân Mỹ",
    "us_singleton_exploratory_v1": "US, chỉ sinh đơn",
}
# outcome -> (numerator, denominator, missing, stored rate column, label)
OUTCOMES = {
    "ptb": ("n_preterm", "n_known_ga", "n_missing_ga", "ptb_pct", "Sinh non (<37 tuần, OE)"),
    "lbw": ("n_lbw", "n_known_bw", "n_missing_bw", "lbw_pct", "Nhẹ cân (<2500 g)"),
}
COUNTS = [
    "n_births",
    "n_preterm",
    "n_known_ga",
    "n_missing_ga",
    "n_lbw",
    "n_known_bw",
    "n_missing_bw",
]
EDU_LABELS = {  # ref__nchs_code, variable meduc; source codes kept as-is
    "1": ("8th grade or less", "Lớp 8 trở xuống"),
    "2": ("9th-12th grade, no diploma", "Lớp 9–12, chưa tốt nghiệp"),
    "3": ("High school graduate / GED", "Tốt nghiệp THPT / GED"),
    "4": ("Some college, no degree", "Học CĐ/ĐH, chưa có bằng"),
    "5": ("Associate degree", "Bằng cao đẳng (associate)"),
    "6": ("Bachelor's degree", "Cử nhân"),
    "7": ("Master's degree", "Thạc sĩ"),
    "8": ("Doctorate / professional degree", "Tiến sĩ / bằng chuyên môn"),
}
# Decision D-07: display groups; the 8 source codes stay available.
EDU_GROUP4 = {
    "1": "Dưới THPT",
    "2": "Dưới THPT",
    "3": "THPT / GED",
    "4": "CĐ/ĐH chưa bằng / Associate",
    "5": "CĐ/ĐH chưa bằng / Associate",
    "6": "Cử nhân trở lên",
    "7": "Cử nhân trở lên",
    "8": "Cử nhân trở lên",
}
EDU_GROUP_ORDER = ["Dưới THPT", "THPT / GED", "CĐ/ĐH chưa bằng / Associate", "Cử nhân trở lên"]
EDU_REFERENCE = "Cử nhân trở lên"
AGE_GROUP_ORDER = ["<20", "20-24", "25-29", "30-34", "35-39", "40+"]  # decision D-06
AGE_REFERENCE = "25-29"
MISSING_LABELS = {
    "unknown": "Không rõ (unknown)",
    "not_reported": "Không báo cáo (not_reported)",
    "not_applicable": "Không áp dụng",
    "invalid": "Không hợp lệ",
    "not_in_layout": "Không có trong layout",
}


def age_group(age: float | None) -> str | None:
    """Map a source age code to the D-06 group. Code 12 means <=12 and 50 means >=50."""
    if age is None or pd.isna(age):
        return None
    a = int(age)
    if a < 20:
        return "<20"
    if a >= 40:
        return "40+"
    lo = 20 + 5 * ((a - 20) // 5)
    return f"{lo}-{lo + 4}"


# ----------------------------------------------------------------------------------- loading
_PANDAS_TYPE = {"bigint": "Int64", "integer": "Int64", "double": "float64"}


def sha256(path: Path, chunk: int = 1 << 22) -> str:
    """SHA-256 of a file, read in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def _cast(df: pd.DataFrame, column_types: list[dict]) -> pd.DataFrame:
    for c in column_types:
        name, t = c["name"], c["trino_type"]
        if name not in df.columns:
            continue
        if t == "boolean":
            mapping = {"true": True, "false": False, True: True, False: False}
            df[name] = df[name].map(mapping).astype("boolean")
        elif t in _PANDAS_TYPE:
            df[name] = pd.to_numeric(df[name], errors="raise").astype(_PANDAS_TYPE[t])
        elif t.startswith("timestamp"):
            df[name] = pd.to_datetime(df[name], utc=True, errors="raise")
        else:
            df[name] = df[name].astype("object").where(df[name].notna(), None)
    return df


def load_gold(
    manifest_path: Path, csv_root: Path | None = None
) -> tuple[dict[str, pd.DataFrame], dict, list[dict]]:
    """Read the export manifest and the 4 mart CSVs; check sha256, row count, column order.

    The export writes NULL as ``\\N``.
    """
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    root = Path(csv_root) if csv_root else Path(manifest_path).parent
    marts: dict[str, pd.DataFrame] = {}
    checks: list[dict] = []

    def add(cid: str, desc: str, ok: bool, observed: object, expected: object) -> None:
        checks.append(
            dict(check_id=cid, desc=desc, ok=bool(ok), observed=observed, expected=expected)
        )

    for rel, spec in manifest["files"].items():
        name = Path(rel).stem
        if name not in MARTS:
            continue
        found = sorted(root.rglob(Path(rel).name))
        if not found:
            add("IN-01", f"{name}: có file CSV", False, "missing", rel)
            continue
        path = found[0]
        digest = sha256(path)
        add(
            "IN-02",
            f"{name}: sha256 khớp manifest",
            digest == spec["sha256"],
            digest[:16],
            spec["sha256"][:16],
        )
        df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=["\\N"])
        add(
            "IN-03",
            f"{name}: số dòng = manifest",
            len(df) == spec["row_count"],
            len(df),
            spec["row_count"],
        )
        add(
            "IN-04",
            f"{name}: tên và thứ tự cột = manifest",
            list(df.columns) == spec["columns"],
            len(df.columns),
            len(spec["columns"]),
        )
        marts[name] = _cast(df, spec["column_types"])
    return marts, manifest, checks


def scope_checks(manifest: dict, marts: dict[str, pd.DataFrame]) -> list[dict]:
    """Compare snapshot, publication and contract versions with the approved scope."""
    res: list[dict] = []
    by_name = {Path(k).stem: v for k, v in manifest.get("files", {}).items()}
    for name, scope in APPROVED_SCOPE.items():
        spec, df = by_name.get(name, {}), marts.get(name)
        snap = str(spec.get("snapshot_id"))
        res.append(
            dict(
                check_id="SC-01",
                desc=f"{name}: snapshot = phạm vi đã duyệt",
                ok=snap == scope["snapshot_id"],
                observed=snap,
                expected=scope["snapshot_id"],
            )
        )
        if df is None:
            continue
        pubs = sorted(df.publication_id.dropna().unique())
        res.append(
            dict(
                check_id="SC-02",
                desc=f"{name}: publication_id = phạm vi đã duyệt",
                ok=pubs == [scope["publication_id"]],
                observed=pubs,
                expected=scope["publication_id"],
            )
        )
        for col, ver in scope["contracts"].items():
            got = sorted(df[col].dropna().unique()) if col in df else []
            res.append(
                dict(
                    check_id="SC-03",
                    desc=f"{name}: {col} = phạm vi đã duyệt",
                    ok=got == [ver],
                    observed=got,
                    expected=ver,
                )
            )
    return res


# ----------------------------------------------------------------------- descriptive statistics
def wilson(k: object, n: object, z: float = Z95) -> tuple[np.ndarray, np.ndarray]:
    """Wilson 95% interval in percent; NaN where n = 0."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        den = 1 + z**2 / n
        c = (p + z**2 / (2 * n)) / den
        h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
        return np.where(n > 0, 100 * (c - h), np.nan), np.where(n > 0, 100 * (c + h), np.nan)


def compare(k1: object, n1: object, k0: object, n0: object, z: float = Z95) -> dict:
    """Risk ratio (log CI) and risk difference in points (Newcombe hybrid score CI).

    Descriptive magnitude of a difference, not a hypothesis test.
    """
    k1, n1, k0, n0 = (np.asarray(x, float) for x in (k1, n1, k0, n0))
    with np.errstate(divide="ignore", invalid="ignore"):
        p1, p0 = k1 / n1, k0 / n0
        rr = p1 / p0
        se = np.sqrt(1 / k1 - 1 / n1 + 1 / k0 - 1 / n0)
        l1, u1 = (x / 100 for x in wilson(k1, n1, z))
        l0, u0 = (x / 100 for x in wilson(k0, n0, z))
        rd = p1 - p0
        return dict(
            rr=rr,
            rr_low=np.exp(np.log(rr) - z * se),
            rr_high=np.exp(np.log(rr) + z * se),
            rd_pp=100 * rd,
            rd_low_pp=100 * (rd - np.sqrt((p1 - l1) ** 2 + (u0 - p0) ** 2)),
            rd_high_pp=100 * (rd + np.sqrt((u1 - p1) ** 2 + (p0 - l0) ** 2)),
        )


def add_rate(df: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Add standard numerator/denominator columns, a rate recomputed from counts, Wilson CI."""
    num, den, miss, _, label = OUTCOMES[outcome]
    out = df.copy()
    out["outcome"], out["outcome_label"] = outcome, label
    out["numerator"], out["denominator"], out["n_missing_outcome"] = out[num], out[den], out[miss]
    n, d = out.numerator.astype(float), out.denominator.astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out["rate_pct"] = np.where(d > 0, 100 * n / d, np.nan)
    out["ci_low"], out["ci_high"] = wilson(n, d)
    return out


def rollup(df: pd.DataFrame, by: list[str], outcome: str) -> pd.DataFrame:
    """Valid roll-up over disjoint cells: SUM counts, then recompute the rate."""
    num, den, miss, _, _ = OUTCOMES[outcome]
    g = df.groupby(by, dropna=False, as_index=False)[["n_births", num, den, miss]].sum()
    return add_rate(g, outcome)


def vs_reference(
    df: pd.DataFrame, group_col: str, ref: str, by: Sequence[str] = ("data_year",)
) -> pd.DataFrame:
    """Compare every group with an a-priori reference group (same keys in ``by``)."""
    keys = list(by)
    r = df[df[group_col] == ref][keys + ["numerator", "denominator", "rate_pct"]].rename(
        columns={
            "numerator": "ref_numerator",
            "denominator": "ref_denominator",
            "rate_pct": "ref_rate_pct",
        }
    )
    out = df.merge(r, on=keys, how="left")
    for k, v in compare(
        out.numerator, out.denominator, out.ref_numerator, out.ref_denominator
    ).items():
        out[k] = v
    out["reference_group"] = ref
    out["excess_cases"] = out.numerator - out.denominator * out.ref_rate_pct / 100
    return out


# ------------------------------------------------------------------------------- invariants
def _rate_diff(df: pd.DataFrame, num: str, den: str, pct: str) -> tuple[float, bool]:
    d = df[den].astype(float)
    calc = np.where(d > 0, 100 * df[num].astype(float) / d.replace(0, np.nan), np.nan)
    stored = df[pct].astype(float).to_numpy()
    same_null = bool((np.isnan(calc) == np.isnan(stored)).all())
    diff = np.where(np.isnan(calc) | np.isnan(stored), 0.0, np.abs(calc - stored))
    return float(diff.max()) if len(diff) else 0.0, same_null


def invariants(
    rate: pd.DataFrame, trend: pd.DataFrame, maternal: pd.DataFrame, tol: float = 1e-9
) -> list[dict]:
    """Re-check the Phase 3A/3B contract invariants on the copy Member 4 received."""
    res: list[dict] = []

    def add(cid: str, desc: str, ok: object, obs: object = "", exp: object = "") -> None:
        res.append(dict(check_id=cid, desc=desc, ok=bool(ok), observed=obs, expected=exp))

    for name, df in (("rate", rate), ("trend", trend), ("maternal", maternal)):
        for o, (num, den, miss, pct, _) in OUTCOMES.items():
            bad = int(((df[num] < 0) | (df[num] > df[den]) | (df[den] > df.n_births)).sum())
            add("CT-01", f"{name}/{o}: 0 ≤ numerator ≤ known ≤ births", bad == 0, bad, 0)
            bad = int((df[miss] + df[den] != df.n_births).sum())
            add("CT-02", f"{name}/{o}: missing + known = births", bad == 0, bad, 0)
            diff, same_null = _rate_diff(df, num, den, pct)
            add(
                "CT-03",
                f"{name}/{o}: rate lưu = 100·num/known (NULL khi known=0)",
                diff < tol and same_null,
                f"{diff:.1e}",
                f"<{tol}",
            )
        bad = int((df.is_structural_zero.astype(bool) != (df.n_births == 0)).sum())
        add("CT-04", f"{name}: is_structural_zero ⇔ n_births = 0", bad == 0, bad, 0)
        unsafe = int(df.is_safe_for_public_serving.astype(bool).sum())
        add(
            "CT-05",
            f"{name}: is_safe_for_public_serving = FALSE (chỉ dùng nội bộ)",
            unsafe == 0,
            unsafe,
            0,
        )

    keys = ["data_year", "cohort_id"]
    tot = rate[rate.stratum_type == "all"].set_index(keys)[COUNTS].sort_index()
    edu = rate[rate.stratum_type == "education"].groupby(keys)[COUNTS].sum().sort_index()
    add("CT-06", "rate: Σ education strata = total (mọi count, năm × cohort)", tot.equals(edu))
    mon = trend.groupby(keys)[COUNTS].sum().sort_index()
    add("CT-07", "trend: Σ 12 tháng = total năm của rate mart", tot.equals(mon))
    add("CT-08", "trend: đủ 12 tháng mỗi năm × cohort", (trend.groupby(keys).size() == 12).all())
    for f in ("mother_age_years", "mother_education"):
        m = maternal[maternal.factor_name == f]
        ft = m[m.stratum_type == "all"].set_index(keys)[COUNTS].sort_index()
        fs = m[m.stratum_type == "factor_value"].groupby(keys)[COUNTS].sum().sort_index()
        add("CT-09", f"maternal/{f}: Σ strata = factor total", ft.equals(fs))
        add("CT-10", f"maternal/{f}: factor total = total của rate mart", ft.equals(tot))
    k3 = keys + ["stratum_key"]
    me = maternal[
        (maternal.factor_name == "mother_education") & (maternal.stratum_type == "factor_value")
    ]
    a = me.set_index(k3)[COUNTS].sort_index()
    b = rate[rate.stratum_type == "education"].set_index(k3)[COUNTS].sort_index()
    add("CT-11", "maternal education strata = education strata của rate mart (từng ô)", a.equals(b))
    return res


# ------------------------------------------------------------------- suppression (D-08)
def primary_suppression(df: pd.DataFrame, threshold: int = 10) -> pd.Series:
    """Sensitive cells: births, PTB, non-PTB, LBW or non-LBW in 1..threshold-1.

    Structural zeros (births = 0) are not suppressed: they disclose no individual.
    """
    parts = [
        df.n_births,
        df.n_preterm,
        df.n_known_ga - df.n_preterm,
        df.n_lbw,
        df.n_known_bw - df.n_lbw,
    ]
    small = pd.concat([(p > 0) & (p < threshold) for p in parts], axis=1).any(axis=1)
    return small & (df.n_births > 0)


def complementary_suppression(
    df: pd.DataFrame, primary: pd.Series, group_keys: Iterable[str]
) -> pd.Series:
    """In each set of cells adding up to a published total, if exactly one cell is suppressed,
    also suppress the smallest remaining non-zero cell so it cannot be derived by subtraction."""
    comp = pd.Series(False, index=df.index)
    for pos in df.groupby(list(group_keys), sort=False).indices.values():
        idx = df.index[pos]
        p = primary.loc[idx]
        if p.sum() == 1:
            rest = df.loc[idx][~p & (df.loc[idx].n_births > 0)]
            if len(rest):
                comp.loc[rest.n_births.idxmin()] = True
    return comp
