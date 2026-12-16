import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from transform.analytics import m4_gold as g


def cell(births, ptb, kga, lbw, kbw, **kw):
    d = dict(
        n_births=births,
        n_preterm=ptb,
        n_known_ga=kga,
        n_missing_ga=births - kga,
        n_lbw=lbw,
        n_known_bw=kbw,
        n_missing_bw=births - kbw,
        is_structural_zero=births == 0,
        is_safe_for_public_serving=False,
    )
    d["ptb_pct"] = 100 * ptb / kga if kga else np.nan
    d["lbw_pct"] = 100 * lbw / kbw if kbw else np.nan
    d.update(kw)
    return d


def test_count_checks_pass_and_catch_errors():
    df = pd.DataFrame([cell(100, 10, 98, 8, 99), cell(0, 0, 0, 0, 0)])
    assert all(r["ok"] for r in g.count_checks("x", df, ["ptb", "lbw"]))
    df.loc[0, "ptb_pct"] = 50.0
    df.loc[0, "n_missing_bw"] = 5
    bad = {r["check_id"] for r in g.count_checks("x", df, ["ptb", "lbw"]) if not r["ok"]}
    assert bad == {"CT-02", "CT-03"}


def test_totals_match():
    total = pd.DataFrame([cell(150, 17, 148, 14, 149, data_year=2021)])
    parts = pd.DataFrame(
        [cell(100, 10, 98, 8, 99, data_year=2021), cell(50, 7, 50, 6, 50, data_year=2021)]
    )
    assert g.totals_match("t", total, parts, ["data_year"])["ok"]
    parts.loc[1, "n_preterm"] = 8
    assert not g.totals_match("t", total, parts, ["data_year"])["ok"]


def test_rollup_is_sum_not_average():
    df = pd.DataFrame([cell(10, 1, 10, 0, 10, k="a"), cell(1000, 300, 1000, 0, 1000, k="a")])
    r = g.rollup(df, ["k"], "ptb").iloc[0]
    assert (r.numerator, r.denominator) == (301, 1010)
    assert r.rate_pct == pytest.approx(100 * 301 / 1010)


def test_rate_null_when_no_known_and_zero_when_no_event():
    df = pd.DataFrame([cell(5, 0, 0, 0, 5)])
    assert np.isnan(g.add_rate(df, "ptb").iloc[0].rate_pct)
    assert g.add_rate(df, "lbw").iloc[0].rate_pct == 0


def test_group_mappings():
    assert [g.age_group(a) for a in (12, 19, 20, 24, 25, 39, 40, 50)] == [
        "<20",
        "<20",
        "20-24",
        "20-24",
        "25-29",
        "35-39",
        "40+",
        "40+",
    ]
    assert [g.pnc_group(m) for m in (0, 1, 3, 4, 6, 7, 10)] == [
        "Không khám",
        "Quý 1",
        "Quý 1",
        "Quý 2",
        "Quý 2",
        "Quý 3",
        "Quý 3",
    ]
    assert g.group_value("mother_education", "2") == "Dưới THPT"
    assert g.group_value("plurality", "4") == "Sinh ba trở lên"
    assert g.group_value("smoked_during_pregnancy", "true") == "Có"
    assert g.group_value("prepregnancy_bmi_recode6", 2.0) == "2"
    assert g.group_value("payment_source", None) is None


def test_wilson_and_compare():
    lo, hi = g.wilson(5, 10)
    assert (round(float(lo), 2), round(float(hi), 2)) == (23.66, 76.34)
    e = g.compare(20, 100, 10, 100)
    assert e["rr"] == pytest.approx(2.0) and e["rd_pp"] == pytest.approx(10.0)
    assert e["rr_low"] < 2 < e["rr_high"] and e["rd_low_pp"] < 10 < e["rd_high_pp"]


def test_vs_reference_and_consistency():
    rows = []
    for y in (2021, 2022):
        rows += [
            cell(100, 20, 100, 0, 100, grp="a", data_year=y),
            cell(100, 10, 100, 0, 100, grp="ref", data_year=y),
        ]
    df = g.add_rate(pd.DataFrame(rows), "ptb")
    out = g.vs_reference(df, "grp", "ref")
    assert out[out.grp == "ref"].rr.eq(1).all() and out[out.grp == "a"].excess_cases.eq(10).all()
    big = out.assign(
        rd_low_pp=np.where(out.grp == "a", 1.0, -1.0), rd_high_pp=np.where(out.grp == "a", 2.0, 1.0)
    )
    assert g.consistency(big, ["grp"], 2022).to_dict() == {"a": 2, "ref": 0}


def test_suppression_primary_complementary_and_mask():
    df = pd.DataFrame(
        [
            cell(500, 50, 500, 40, 500, k=1),
            cell(8, 1, 8, 1, 8, k=2),
            cell(300, 30, 300, 20, 300, k=3),
            cell(0, 0, 0, 0, 0, k=4),
        ]
    )
    p = g.primary_suppression(df, threshold=10)
    assert p.tolist() == [False, True, False, False]
    c = g.complementary_suppression(df.assign(s=1), p, ["s"])
    assert c.tolist() == [False, False, True, False]
    m = g.mask_small(df, p | c, ["n_births", "ptb_pct"])
    assert m.n_births.isna().tolist() == [False, True, True, False] and m.suppressed.sum() == 2
    vl = pd.DataFrame([cell(500, 50, 500, 40, 500, n_vlbw=3)])
    assert g.primary_suppression(vl, pairs=[("n_vlbw", "n_known_bw")]).tolist() == [True]


def _package(tmp_path, rows):
    root = tmp_path / "pkg"
    (root / "dashboard-review").mkdir(parents=True)
    csv = root / "dashboard-review" / "natality_core__mart_birth_trend.csv"
    csv.write_text("data_year,n_births,is_structural_zero,note\n" + rows, encoding="utf-8")
    cols = [
        {"name": "data_year", "type": "integer"},
        {"name": "n_births", "type": "bigint"},
        {"name": "is_structural_zero", "type": "boolean"},
        {"name": "note", "type": "varchar"},
    ]
    sha = hashlib.sha256(csv.read_bytes()).hexdigest()
    path = "dashboard-review/natality_core__mart_birth_trend.csv"
    (root / "release-manifest.json").write_text(json.dumps({"release_id": "r"}), encoding="utf-8")
    rel_sha = hashlib.sha256((root / "release-manifest.json").read_bytes()).hexdigest()
    man = {
        "package_id": "p",
        "file_count": 1,
        "total_rows": 1,
        "source_release_manifest_sha256": rel_sha,
        "files": [{"path": path, "row_count": 1, "sha256": sha, "columns": cols}],
    }
    (root / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    (root / "column-dictionary.json").write_text(
        json.dumps({path: {"columns": cols}}), encoding="utf-8"
    )
    (root / "SHA256SUMS").write_text(f"{sha}  {path}\n", encoding="utf-8")
    return root, csv


def test_verify_package_load_and_scope(tmp_path):
    root, csv = _package(tmp_path, "2021,5,false,\\N\n")
    manifest, release, checks = g.verify_package(root)
    assert all(c["ok"] for c in checks)
    df = g.load_table(root, manifest, "mart_birth_trend")
    assert (
        df.n_births.iloc[0] == 5
        and not bool(df.is_structural_zero.iloc[0])
        and df.note.iloc[0] is None
    )
    sc = g.scope_checks(root, manifest, release)
    assert [c["ok"] for c in sc if c["check_id"] == "SC-01"] == [
        False
    ] * 4  # not the approved package
    assert [c["ok"] for c in sc if c["check_id"] == "SC-02"] == [True]
    csv.write_text(csv.read_text(encoding="utf-8") + "2022,6,false,x\n", encoding="utf-8")
    _, _, checks = g.verify_package(root)
    assert {c["check_id"] for c in checks if not c["ok"]} == {"IN-01", "IN-03", "IN-04"}
