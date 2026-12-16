"""Member 4 analytics on the Gold release R2 handoff package (descriptive EDA and KPI helpers).

Input is the immutable internal package ``gold_release_030_r2_handoff_02`` (26 aggregate CSV,
``manifest.json``, ``release-manifest.json``, ``column-dictionary.json``, ``SHA256SUMS``).
The module never reads record-level products (``stat_birth_analysis`` belongs to Member 5),
runs no hypothesis test or model (Member 5) and draws no dashboard (Member 6).

Roll-up rule everywhere: SUM(numerator) / SUM(denominator). Never AVG(rate), never add
overlapping cohorts, totals to strata, one factor to another, or different source series.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

ENGINE_VERSION = "gold-r2-1.0.0"
Z95 = 1.959963984540054

# Scope approved by Member 4 (docs/analytics/m4-business-approval.md). The package manifest pins
# every product snapshot, row count, schema and SHA-256, so its own hash pins the whole scope.
APPROVED_SCOPE = {
    "package_id": "gold_release_030_r2",
    "release_id": "gold_release_030_r2",
    "manifest_sha256": "c8fbd99263c8f9f4e89d239030c9c5122898c4b1851ea83c96031dd5d02b210d",
    "release_manifest_sha256": "6a76960a5ffb1665ec08bea2fd9da249b2034394d5d390f5d40a5a5d651e91ab",
}

COHORTS = {
    "us_all_exploratory_v1": "US (in_us_total), mọi plurality",
    "us_resident_exploratory_v1": "US, chỉ cư dân Mỹ",
    "us_singleton_exploratory_v1": "US, chỉ sinh đơn",
}
MAIN_COHORT, COMPARE_COHORT = "us_all_exploratory_v1", "us_singleton_exploratory_v1"

# outcome -> (numerator, denominator, missing, label)
OUTCOMES = {
    "ptb": ("n_preterm", "n_known_ga", "n_missing_ga", "Sinh non (<37 tuần)"),
    "lbw": ("n_lbw", "n_known_bw", "n_missing_bw", "Nhẹ cân (<2.500 g)"),
    "vlbw": ("n_vlbw", "n_known_bw", "n_missing_bw", "Rất nhẹ cân (<1.500 g)"),
    "elbw": ("n_elbw", "n_known_bw", "n_missing_bw", "Cực nhẹ cân (<1.000 g)"),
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

EDU_GROUP4 = {
    "1": "Dưới THPT",
    "2": "Dưới THPT",
    "3": "THPT / GED",
    "4": "CĐ/ĐH chưa bằng / associate",
    "5": "CĐ/ĐH chưa bằng / associate",
    "6": "Cử nhân trở lên",
    "7": "Cử nhân trở lên",
    "8": "Cử nhân trở lên",
}
AGE_GROUP_ORDER = ["<20", "20-24", "25-29", "30-34", "35-39", "40+"]
RACE_HISP = {
    "1": "Da trắng không Hispanic",
    "2": "Da đen không Hispanic",
    "3": "Thổ dân Mỹ/Alaska không Hispanic",
    "4": "Châu Á không Hispanic",
    "5": "Hawaii/TBD không Hispanic",
    "6": "Đa chủng tộc không Hispanic",
    "7": "Hispanic",
}
PAYMENT = {"1": "Medicaid", "2": "Bảo hiểm tư", "3": "Tự chi trả", "4": "Khác"}
PLURALITY = {"1": "Sinh đơn", "2": "Sinh đôi", "3": "Sinh ba trở lên", "4": "Sinh ba trở lên"}
SEX = {"F": "Nữ", "M": "Nam"}
BOOL = {"false": "Không", "true": "Có"}

# Factor display specification (decisions D-06, D-07, D-12): mapping of source value -> group,
# a-priori reference group, and display order. Groups are roll-ups of disjoint source cells.
FACTORS = {
    "mother_age_years": dict(label="Tuổi mẹ", ref="25-29", order=AGE_GROUP_ORDER),
    "mother_education": dict(
        label="Học vấn mẹ",
        map=EDU_GROUP4,
        ref="Cử nhân trở lên",
        order=["Dưới THPT", "THPT / GED", "CĐ/ĐH chưa bằng / associate", "Cử nhân trở lên"],
    ),
    "smoked_during_pregnancy": dict(label="Hút thuốc khi mang thai", map=BOOL, ref="Không"),
    "prior_preterm_birth": dict(label="Tiền sử sinh non", map=BOOL, ref="Không"),
    "prepregnancy_diabetes": dict(label="Tiểu đường trước thai kỳ", map=BOOL, ref="Không"),
    "gestational_diabetes": dict(label="Tiểu đường thai kỳ", map=BOOL, ref="Không"),
    "prepregnancy_hypertension": dict(label="Tăng huyết áp trước thai kỳ", map=BOOL, ref="Không"),
    "gestational_hypertension": dict(label="Tăng huyết áp thai kỳ", map=BOOL, ref="Không"),
    "eclampsia": dict(label="Sản giật", map=BOOL, ref="Không"),
    "prior_cesarean": dict(label="Từng mổ lấy thai", map=BOOL, ref="Không"),
    "infertility_treatment": dict(label="Điều trị vô sinh", map=BOOL, ref="Không"),
    "wic": dict(label="Nhận trợ cấp WIC", map=BOOL, ref="Không"),
    "marital_status": dict(
        label="Tình trạng hôn nhân",
        map={"married": "Đã kết hôn", "unmarried": "Chưa kết hôn"},
        ref="Đã kết hôn",
    ),
    "payment_source": dict(
        label="Nguồn chi trả",
        map=PAYMENT,
        ref="Bảo hiểm tư",
        order=list(dict.fromkeys(PAYMENT.values())),
    ),
    "mother_race_hispanic": dict(
        label="Chủng tộc / gốc Hispanic của mẹ",
        map=RACE_HISP,
        ref="Da trắng không Hispanic",
        order=list(RACE_HISP.values()),
    ),
    "prenatal_care_start_month": dict(
        label="Thời điểm bắt đầu khám thai",
        ref="Quý 1",
        order=["Không khám", "Quý 1", "Quý 2", "Quý 3"],
    ),
    "prepregnancy_bmi_recode6": dict(
        label="BMI trước mang thai (BMI_R)", ref="2", source_labels=True
    ),
    "pregnancy_weight_gain_recode5": dict(
        label="Tăng cân thai kỳ, tuyệt đối (WTGAIN_REC)", ref="3", source_labels=True
    ),
    "infant_sex": dict(label="Giới tính trẻ", map=SEX, ref="Nữ"),
    "plurality": dict(
        label="Số con trong lần sinh",
        map=PLURALITY,
        ref="Sinh đơn",
        order=["Sinh đơn", "Sinh đôi", "Sinh ba trở lên"],
    ),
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


def pnc_group(month: object) -> str | None:
    """Prenatal care start month (0 = no care, 1..10) -> trimester group (D-12)."""
    if month is None or pd.isna(month):
        return None
    m = int(float(month))
    if m == 0:
        return "Không khám"
    return "Quý 1" if m <= 3 else ("Quý 2" if m <= 6 else "Quý 3")


def group_value(factor: str, value: object) -> str | None:
    """Display group of an eligible source value for a factor in ``FACTORS``."""
    if value is None or pd.isna(value):
        return None
    v = str(value)
    if v.endswith(".0"):
        v = v[:-2]
    if factor == "mother_age_years":
        return age_group(float(v))
    if factor == "prenatal_care_start_month":
        return pnc_group(v)
    spec = FACTORS[factor]
    if spec.get("source_labels"):
        return v
    return spec["map"].get(v, v)


# ----------------------------------------------------------------------------------- loading
_PANDAS_TYPE = {"bigint": "Int64", "integer": "Int64", "double": "float64", "real": "float64"}


def sha256(path: Path, chunk: int = 1 << 22) -> str:
    """SHA-256 of a file, read in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def _cast(df: pd.DataFrame, columns: list[dict]) -> pd.DataFrame:
    for c in columns:
        name, t = c["name"], str(c["type"]).lower()
        if name not in df.columns:
            continue
        if t == "boolean":
            m = {"true": True, "false": False, "True": True, "False": False}
            df[name] = df[name].map(m).astype("boolean")
        elif t in _PANDAS_TYPE or t.startswith("decimal"):
            df[name] = pd.to_numeric(df[name], errors="raise").astype(
                _PANDAS_TYPE.get(t, "float64")
            )
        elif t.startswith("timestamp"):
            df[name] = pd.to_datetime(df[name], utc=True, errors="coerce")
        else:
            df[name] = df[name].astype("object").where(df[name].notna(), None)
    return df


def table_name(path: str) -> str:
    """Short name: 'natality_core__mart_ptb_lbw_rate.csv' -> 'mart_ptb_lbw_rate'."""
    return Path(path).stem.split("__")[-1]


def verify_package(root: Path) -> tuple[dict, dict, list[dict]]:
    """Verify the package against SHA256SUMS, manifest and column dictionary (no data parsing)."""
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    release = json.loads((root / "release-manifest.json").read_text(encoding="utf-8"))
    dictionary = json.loads((root / "column-dictionary.json").read_text(encoding="utf-8"))
    checks: list[dict] = []

    def add(cid: str, desc: str, ok: object, observed: object = "", expected: object = "") -> None:
        checks.append(
            dict(check_id=cid, desc=desc, ok=bool(ok), observed=observed, expected=expected)
        )

    sums = {}
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(maxsplit=1)
            sums[rel.strip().lstrip("*")] = digest
    bad = [rel for rel, d in sums.items() if not (root / rel).exists() or sha256(root / rel) != d]
    add(
        "IN-01",
        "SHA256SUMS: mọi file khớp checksum",
        not bad,
        f"{len(sums) - len(bad)}/{len(sums)}",
        f"{len(sums)}/{len(sums)}",
    )
    files = manifest["files"]
    add(
        "IN-02",
        "manifest: số file = file_count",
        len(files) == manifest["file_count"],
        len(files),
        manifest["file_count"],
    )
    rows = 0
    for f in files:
        path = root / f["path"]
        with open(path, encoding="utf-8") as fh:
            header = fh.readline().rstrip("\r\n").split(",")
            n = sum(1 for _ in fh)
        rows += n
        cols = [c["name"] for c in f["columns"]]
        dict_cols = [c["name"] for c in dictionary.get(f["path"], {}).get("columns", [])]
        ok = (
            n == f["row_count"]
            and header == cols == dict_cols
            and sums.get(f["path"]) == f["sha256"]
        )
        add(
            "IN-03",
            f"{f['path']}: dòng, header, dictionary, sha256 = manifest",
            ok,
            n,
            f["row_count"],
        )
    add(
        "IN-04",
        "manifest: tổng dòng = total_rows",
        rows == manifest["total_rows"],
        rows,
        manifest["total_rows"],
    )
    return manifest, release, checks


def scope_checks(root: Path, manifest: dict, release: dict) -> list[dict]:
    """Compare the package with the scope approved by Member 4."""
    root = Path(root)
    obs = {
        "package_id": manifest.get("package_id"),
        "release_id": release.get("release_id"),
        "manifest_sha256": sha256(root / "manifest.json"),
        "release_manifest_sha256": sha256(root / "release-manifest.json"),
    }
    res = [
        dict(
            check_id="SC-01",
            desc=f"{k} = phạm vi M4 đã duyệt",
            ok=obs[k] == v,
            observed=str(obs[k])[:16],
            expected=str(v)[:16],
        )
        for k, v in APPROVED_SCOPE.items()
    ]
    res.append(
        dict(
            check_id="SC-02",
            desc="manifest trỏ đúng release-manifest (sha256)",
            ok=manifest.get("source_release_manifest_sha256") == obs["release_manifest_sha256"],
            observed="",
            expected="",
        )
    )
    return res


def load_table(
    root: Path, manifest: dict, name: str, usecols: Sequence[str] | None = None
) -> pd.DataFrame:
    """Read one package CSV by short name, typed by the manifest. ``\\N`` = NULL."""
    spec = next(f for f in manifest["files"] if table_name(f["path"]) == name)
    df = pd.read_csv(
        Path(root) / spec["path"],
        dtype=str,
        keep_default_na=False,
        na_values=["\\N"],
        usecols=usecols,
    )
    return _cast(df, spec["columns"])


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
    num, den, miss, label = OUTCOMES[outcome]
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
    num, den, miss, _ = OUTCOMES[outcome]
    cols = list(dict.fromkeys(["n_births", num, den, miss]))
    g = df.groupby(by, dropna=False, as_index=False)[cols].sum()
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


def consistency(df: pd.DataFrame, keys: list[str], latest: int) -> pd.Series:
    """Number of years in which RD has the latest year's direction with a CI excluding 0."""
    s = np.where(df.rd_low_pp > 0, 1, np.where(df.rd_high_pp < 0, -1, 0))
    d = df.assign(_s=s)
    ref = d[d.data_year == latest].set_index(keys)._s.rename("_ref")
    d = d.join(ref, on=keys)
    return d.assign(_ok=(d._s == d._ref) & (d._s != 0)).groupby(keys)._ok.sum().astype(int)


# ------------------------------------------------------------------------------- invariants
def count_checks(
    name: str, df: pd.DataFrame, outcomes: Sequence[str], tol: float = 1e-9
) -> list[dict]:
    """Per-row count and rate invariants of a natality aggregate."""
    res = []
    for o in outcomes:
        num, den, miss, _ = OUTCOMES[o]
        bad = int(((df[num] < 0) | (df[num] > df[den]) | (df[den] > df.n_births)).sum())
        res.append(
            dict(
                check_id="CT-01",
                desc=f"{name}/{o}: 0 ≤ numerator ≤ known ≤ births",
                ok=bad == 0,
                observed=bad,
                expected=0,
            )
        )
        bad = int((df[miss] + df[den] != df.n_births).sum())
        res.append(
            dict(
                check_id="CT-02",
                desc=f"{name}/{o}: missing + known = births",
                ok=bad == 0,
                observed=bad,
                expected=0,
            )
        )
        pct = f"{o}_pct"
        if pct in df:
            d = df[den].astype(float)
            calc = np.where(d > 0, 100 * df[num].astype(float) / d.replace(0, np.nan), np.nan)
            stored = df[pct].astype(float).to_numpy()
            same_null = bool((np.isnan(calc) == np.isnan(stored)).all())
            diff = np.where(np.isnan(calc) | np.isnan(stored), 0.0, np.abs(calc - stored))
            mx = float(diff.max()) if len(diff) else 0.0
            res.append(
                dict(
                    check_id="CT-03",
                    desc=f"{name}/{o}: rate lưu = 100·num/known",
                    ok=mx < tol and same_null,
                    observed=f"{mx:.1e}",
                    expected=f"<{tol}",
                )
            )
    bad = int((df.is_structural_zero.astype(bool) != (df.n_births == 0)).sum())
    res.append(
        dict(
            check_id="CT-04",
            desc=f"{name}: is_structural_zero ⇔ n_births = 0",
            ok=bad == 0,
            observed=bad,
            expected=0,
        )
    )
    unsafe = int(df.is_safe_for_public_serving.astype(bool).sum())
    res.append(
        dict(
            check_id="CT-05",
            desc=f"{name}: is_safe_for_public_serving = FALSE",
            ok=unsafe == 0,
            observed=unsafe,
            expected=0,
        )
    )
    return res


def totals_match(
    desc: str,
    total: pd.DataFrame,
    parts: pd.DataFrame,
    keys: list[str],
    cols: Sequence[str] = tuple(COUNTS),
    cid: str = "CT-10",
) -> dict:
    """Check that disjoint parts add up exactly to the total on every key."""
    t = total.groupby(keys)[list(cols)].sum().sort_index()
    p = parts.groupby(keys)[list(cols)].sum().reindex(t.index)
    diff = int((t != p).to_numpy().sum())
    return dict(check_id=cid, desc=desc, ok=diff == 0, observed=diff, expected=0)


# ------------------------------------------------------------------- suppression (D-08)
def primary_suppression(
    df: pd.DataFrame,
    pairs: Sequence[tuple[str, str]] = (("n_preterm", "n_known_ga"), ("n_lbw", "n_known_bw")),
    threshold: int = 10,
    births: str = "n_births",
) -> pd.Series:
    """Sensitive cells: births, an event count, or its complement (known - event) in 1..threshold-1.

    Structural zeros (births = 0) are not suppressed: they disclose no individual.
    """
    parts = [df[births]]
    for num, den in pairs:
        if num in df and den in df:
            parts += [df[num], df[den] - df[num]]
    small = pd.concat([(p > 0) & (p < threshold) for p in parts], axis=1).any(axis=1)
    return small & (df[births] > 0)


def complementary_suppression(
    df: pd.DataFrame, primary: pd.Series, group_keys: Iterable[str], size: str = "n_births"
) -> pd.Series:
    """In each set of cells adding up to a published total, if exactly one cell is suppressed,
    also suppress the smallest remaining non-zero cell so it cannot be derived by subtraction."""
    comp = pd.Series(False, index=df.index)
    for pos in df.groupby(list(group_keys), sort=False, dropna=False).indices.values():
        idx = df.index[pos]
        p = primary.loc[idx]
        if p.sum() == 1:
            rest = df.loc[idx][~p & (df.loc[idx][size] > 0)]
            if len(rest):
                comp.loc[rest[size].idxmin()] = True
    return comp


def mask_small(df: pd.DataFrame, flag: pd.Series, cols: Sequence[str]) -> pd.DataFrame:
    """Blank count/rate columns of suppressed rows (for any output that leaves the notebook)."""
    out = df.copy()
    for c in cols:
        if c in out:
            out[c] = out[c].astype("float64")
            out.loc[flag.to_numpy(), c] = np.nan
    out["suppressed"] = flag.to_numpy()
    return out
