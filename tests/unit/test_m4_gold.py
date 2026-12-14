import json

import numpy as np
import pandas as pd
import pytest

from transform.analytics import m4_gold as g

CNT = ["n_births", "n_preterm", "n_known_ga", "n_missing_ga", "n_lbw", "n_known_bw", "n_missing_bw"]


def cell(year, cohort, births, ptb, kga, lbw, kbw, **kw):
    d = dict(
        data_year=year,
        cohort_id=cohort,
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


@pytest.fixture
def marts():
    c = "us_all_exploratory_v1"
    strata = [
        cell(2021, c, 100, 10, 98, 8, 99, stratum_type="education", stratum_key="eligible:valid:3"),
        cell(2021, c, 50, 7, 50, 6, 50, stratum_type="education", stratum_key="status:unknown"),
        cell(2021, c, 0, 0, 0, 0, 0, stratum_type="education", stratum_key="status:not_reported"),
    ]
    total = cell(2021, c, 150, 17, 148, 14, 149, stratum_type="all", stratum_key="ALL")
    rate = pd.DataFrame([total] + strata)
    months = [
        cell(
            2021,
            c,
            150 if m == 1 else 0,
            17 if m == 1 else 0,
            148 if m == 1 else 0,
            14 if m == 1 else 0,
            149 if m == 1 else 0,
            birth_month=m,
        )
        for m in range(1, 13)
    ]
    trend = pd.DataFrame(months)
    mat = [dict(r, factor_name="mother_education") for r in [total] + strata]
    for r in mat:
        if r["stratum_type"] == "education":
            r["stratum_type"] = "factor_value"
    ages = [
        cell(
            2021,
            c,
            120,
            12,
            118,
            10,
            119,
            stratum_type="factor_value",
            stratum_key="eligible:valid:30",
        ),
        cell(
            2021, c, 30, 5, 30, 4, 30, stratum_type="factor_value", stratum_key="eligible:valid:41"
        ),
    ]
    mat += [dict(total, factor_name="mother_age_years")] + [
        dict(a, factor_name="mother_age_years") for a in ages
    ]
    return rate, trend, pd.DataFrame(mat)


def test_invariants_pass_on_consistent_fixture(marts):
    res = g.invariants(*marts)
    assert all(r["ok"] for r in res), [r for r in res if not r["ok"]]


def test_invariants_catch_broken_rollup_and_rate(marts):
    rate, trend, mat = marts
    rate.loc[1, "n_preterm"] += 1  # strata khong con cong ra total, rate luu sai
    trend.loc[0, "ptb_pct"] = 99.0
    bad = {r["check_id"] for r in g.invariants(rate, trend, mat) if not r["ok"]}
    assert {"CT-03", "CT-06"} <= bad


def test_rate_null_when_no_known_and_zero_when_no_event():
    df = pd.DataFrame([cell(2021, "x", 5, 0, 0, 0, 5)])
    r = g.add_rate(df, "ptb").iloc[0]
    assert np.isnan(r.rate_pct) and np.isnan(r.ci_low)
    r = g.add_rate(df, "lbw").iloc[0]
    assert r.rate_pct == 0 and r.ci_low == 0


def test_rollup_is_sum_not_average():
    df = pd.DataFrame(
        [cell(2021, "x", 10, 1, 10, 0, 10, k="a"), cell(2021, "x", 1000, 300, 1000, 0, 1000, k="a")]
    )
    r = g.rollup(df, ["k"], "ptb").iloc[0]
    assert r.numerator == 301 and r.denominator == 1010
    assert r.rate_pct == pytest.approx(100 * 301 / 1010)  # AVG(rate) se ra 20%


def test_age_group_boundaries():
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
    assert g.age_group(None) is None


def test_wilson_and_compare():
    lo, hi = g.wilson(5, 10)
    assert (round(float(lo), 2), round(float(hi), 2)) == (23.66, 76.34)
    e = g.compare(20, 100, 10, 100)
    assert e["rr"] == pytest.approx(2.0) and e["rd_pp"] == pytest.approx(10.0)
    assert e["rr_low"] < 2 < e["rr_high"] and e["rd_low_pp"] < 10 < e["rd_high_pp"]


def test_vs_reference_has_rr_one_for_reference():
    df = g.add_rate(
        pd.DataFrame(
            [
                cell(2021, "x", 100, 20, 100, 0, 100, grp="a"),
                cell(2021, "x", 100, 10, 100, 0, 100, grp="ref"),
            ]
        ),
        "ptb",
    )
    out = g.vs_reference(df, "grp", "ref").set_index("grp")
    assert out.loc["ref", "rr"] == pytest.approx(1) and out.loc[
        "a", "excess_cases"
    ] == pytest.approx(10)


def test_suppression_primary_and_complementary():
    df = pd.DataFrame(
        [
            cell(2021, "x", 500, 50, 500, 40, 500, k=1),
            cell(2021, "x", 8, 1, 8, 1, 8, k=2),
            cell(2021, "x", 300, 30, 300, 20, 300, k=3),
            cell(2021, "x", 0, 0, 0, 0, 0, k=4),
        ]
    )
    p = g.primary_suppression(df, 10)
    assert p.tolist() == [False, True, False, False]  # structural zero khong bi che
    c = g.complementary_suppression(df, p, ["data_year"])
    assert c.tolist() == [False, False, True, False]  # che them o nho nhat con lai


def test_load_gold_checks_hash_rows_columns(tmp_path):
    csv = tmp_path / "aggregates" / "mart_birth_trend.csv"
    csv.parent.mkdir()
    csv.write_text("data_year,n_births,is_structural_zero,note\n2021,5,false,\\N\n")
    spec = {
        "row_count": 1,
        "columns": ["data_year", "n_births", "is_structural_zero", "note"],
        "sha256": g.sha256(csv),
        "column_types": [
            {"name": "data_year", "trino_type": "integer"},
            {"name": "n_births", "trino_type": "bigint"},
            {"name": "is_structural_zero", "trino_type": "boolean"},
            {"name": "note", "trino_type": "varchar"},
        ],
    }
    (tmp_path / "manifest.json").write_text(
        json.dumps({"files": {"aggregates/mart_birth_trend.csv": spec}})
    )
    marts, _, checks = g.load_gold(tmp_path / "manifest.json")
    assert all(c["ok"] for c in checks)
    df = marts["mart_birth_trend"]
    assert df.n_births.iloc[0] == 5 and not bool(df.is_structural_zero.iloc[0])
    assert df.note.iloc[0] is None
    csv.write_text(csv.read_text() + "2022,6,false,x\n")
    _, _, checks = g.load_gold(tmp_path / "manifest.json")
    assert {c["check_id"] for c in checks if not c["ok"]} == {"IN-02", "IN-03"}


def test_scope_checks_flag_other_snapshot_or_contract():
    files, marts = {}, {}
    for name, sc in g.APPROVED_SCOPE.items():
        files[f"aggregates/{name}.csv"] = {"snapshot_id": int(sc["snapshot_id"])}
        marts[name] = pd.DataFrame(
            {
                "publication_id": [sc["publication_id"]],
                **{c: [v] for c, v in sc["contracts"].items()},
            }
        )
    assert all(r["ok"] for r in g.scope_checks({"files": files}, marts))
    files["aggregates/mart_birth_trend.csv"]["snapshot_id"] = 1
    marts["mart_maternal_risk"]["factor_contract_version"] = "maternal_descriptive_0.2.0"
    bad = {
        (r["check_id"], r["desc"].split(":")[0])
        for r in g.scope_checks({"files": files}, marts)
        if not r["ok"]
    }
    assert bad == {("SC-01", "mart_birth_trend"), ("SC-03", "mart_maternal_risk")}
