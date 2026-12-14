import numpy as np
import pandas as pd
import pytest

from transform.viz import m6_serving as s

ALL = "us_all_exploratory_v1"


def cell(year, births, ptb, lbw, kga=None, kbw=None, **kw):
    kga = births if kga is None else kga
    kbw = births if kbw is None else kbw
    d = dict(
        data_year=year,
        cohort_id=ALL,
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


def edu(year, code, status, eligible, births, ptb, lbw):
    key = f"eligible:valid:{code}" if eligible else f"status:{status}"
    return cell(
        year,
        births,
        ptb,
        lbw,
        stratum_type="education",
        stratum_key=key,
        education_code=code,
        education_status=status,
        is_education_eligible=eligible,
    )


def age(year, value, eligible, births, ptb, lbw, status="valid"):
    return cell(
        year,
        births,
        ptb,
        lbw,
        factor_name="mother_age_years",
        stratum_type="factor_value",
        factor_value=value,
        factor_status=status,
        is_factor_eligible=eligible,
    )


@pytest.fixture
def marts():
    rate, trend, mat = [], [], []
    for y in (2021, 2022):
        # Total matches the published 2021 values: PTB 10.48 %, LBW 8.52 %.
        rate.append(cell(y, 10000, 1048, 852, stratum_type="all", stratum_key="ALL"))
        rate += [
            edu(y, "1", "valid", True, 5, 1, 1),  # small cell -> primary suppression
            edu(y, "3", "valid", True, 3000, 400, 300),
            edu(y, "6", "valid", True, 6000, 500, 400),
            edu(y, None, "unknown", False, 995, 147, 151),
            edu(y, None, "not_reported", False, 0, 0, 0),  # structural zero
        ]
        trend += [cell(y, 6000, 600, 500, birth_month=1), cell(y, 4000, 448, 352, birth_month=2)]
        trend += [cell(y, 0, 0, 0, birth_month=m) for m in range(3, 13)]
        mat += [
            age(y, "18", True, 1000, 150, 120),
            age(y, "27", True, 5000, 450, 380),
            age(y, "33", True, 3000, 300, 250),
            age(y, None, False, 1000, 148, 102, status="unknown"),
        ]
    dq = pd.DataFrame(
        [
            dict(
                metric_id="gold.missing_pct.is_preterm",
                numerator=500,
                denominator=1000,
                metric_value=50.0,
                unit="pct",
                cohort_id=ALL,
                data_year=2021,
            ),
            dict(
                metric_id="gold.quality_flag_pct.x",
                numerator=3,
                denominator=1000,
                metric_value=0.3,
                unit="pct",
                cohort_id=ALL,
                data_year=2021,
            ),
            dict(
                metric_id="silver.row_count.x",
                numerator=23458,
                denominator=None,
                metric_value=23458.0,
                unit="records",
                cohort_id=ALL,
                data_year=2021,
            ),
        ]
    )
    return {
        "mart_ptb_lbw_rate": pd.DataFrame(rate),
        "mart_birth_trend": pd.DataFrame(trend),
        "mart_maternal_risk": pd.DataFrame(mat),
        "mart_data_quality": dq,
    }


@pytest.fixture
def tables(marts):
    return s.build(marts)


def row(df, **kw):
    m = pd.Series(True, index=df.index)
    for k, v in kw.items():
        m &= df[k] == v
    assert m.sum() == 1, kw
    return df[m].iloc[0]


def test_vietnamese_number_format():
    assert s.fmt_int(3619990) == "3.619.990"
    assert s.fmt_dec(10.4848, 2) == "10,48"
    assert s.fmt_dec(1234.5, 2) == "1.234,50"
    assert s.fmt_int(np.nan) == "" and s.fmt_dec(None, 2) == ""
    assert s.fmt_dec(-0.001, 2) == "0,00"
    assert s.fmt_signed(-0.004, 2) == "0,00" and s.fmt_signed(0.004, 1) == "0,0"
    assert s.fmt_signed(1.66, 1) == "+1,7" and s.fmt_signed(-0.3, 1) == "-0,3"


def test_annual_rate_and_display(tables):
    r = row(tables["viz_kpi_annual"], outcome="ptb", data_year=2021)
    assert r.rate_pct == pytest.approx(10.48)
    assert r.display_rate == "10,48" and r.display_births == "10.000"
    assert r.ci_low < r.rate_pct < r.ci_high
    assert r.is_default_cohort and not r.is_safe_for_public_serving


def test_primary_and_complementary_suppression(tables):
    t = tables["viz_maternal_education"]
    small = row(t, outcome="ptb", data_year=2021, group="Dưới THPT")
    assert small.suppression == "primary" and small.is_suppressed
    assert np.isnan(small.n_births) and np.isnan(small.rate_pct) and np.isnan(small.rr)
    assert small.display_births == small.display_rate == s.SUPPRESSED_TEXT
    # Only one primary cell in the set -> the smallest other non-zero cell is hidden too.
    comp = t[(t.suppression == "complementary") & (t.data_year == 2021) & (t.outcome == "ptb")]
    assert list(comp.group) == ["Thiếu thông tin: Không rõ (unknown)"]


def test_structural_zero_is_shown_not_suppressed(tables):
    z = row(
        tables["viz_maternal_education"],
        outcome="lbw",
        data_year=2021,
        group="Thiếu thông tin: Không báo cáo (not_reported)",
    )
    assert not z.is_suppressed and z.is_structural_zero
    assert z.display_births == s.STRUCTURAL_ZERO_TEXT and np.isnan(z.rate_pct)
    months = tables["viz_kpi_monthly"]
    assert (months[months.birth_month > 2].display_births == "0 ca").all()


def test_missing_block_has_no_comparison(tables):
    t = tables["viz_maternal_age"]
    miss = t[t.group_kind == "missing"]
    assert set(miss.group) == {s.MISSING_BLOCK}
    assert miss[["rr", "rd_pp"]].isna().all().all() and not miss.is_notable.any()


def test_age_groups_reference_and_notable(tables):
    t = tables["viz_maternal_age"]
    assert set(t[t.group_kind == "valid"].group) == {"<20", "25-29", "30-34"}
    ref = row(t, outcome="ptb", data_year=2021, group="25-29")
    assert ref.rr == pytest.approx(1.0) and ref.is_reference
    assert ref.axis_label == "3. 25–29"
    young = row(t, outcome="ptb", data_year=2021, group="<20")
    assert young.axis_label == "1. <20"
    assert young.rd_pp == pytest.approx(6.0) and young.display_rd == "+6,0"
    assert young.is_notable  # RD 6 points, RR 1.67, same direction both years
    assert young.display_notable == "Có" and young.display_excess == "+60"
    assert not row(t, outcome="ptb", data_year=2021, group="30-34").is_notable  # RR 1.11


def test_reference_suppressed_hides_comparisons():
    rows = pd.DataFrame(
        [
            cell(2021, 5, 1, 1, factor_value="a"),
            cell(2021, 4, 1, 1, factor_value="b"),
            cell(2021, 900, 90, 80, factor_value="c"),
        ]
    )
    t = s._group_table(rows, rows.factor_value, pd.Series([True] * 3), ["a", "b", "c"], "a")
    assert t.rr.isna().all() and t.rd_pp.isna().all()


def test_trend_change_classification(tables):
    t = tables["viz_kpi_trend_change"]
    assert (t.direction == "không đổi (CI chứa 0)").all()  # identical years
    assert s.classify_trend(-0.08, -0.13, -0.04, -0.008) == "giảm nhẹ (dưới ngưỡng thực tế)"
    assert s.classify_trend(0.5, 0.2, 0.8, 0.05) == "tăng"


def test_data_quality_small_counts_hidden(tables):
    dq = tables["viz_data_quality"]
    ok = row(dq, metric_id="gold.missing_pct.is_preterm")
    assert ok.display_value == "50,000 %" and not ok.is_suppressed
    count = row(dq, metric_id="silver.row_count.x")
    assert count.display_value == "23.458"
    small = row(dq, metric_id="gold.quality_flag_pct.x")
    assert small.is_suppressed and np.isnan(small.numerator) and np.isnan(small.denominator)
    assert small.display_value == s.SUPPRESSED_TEXT


def test_checks_pass_except_unmatched_reference(tables):
    res = pd.DataFrame(s.checks(tables))
    failed = res[~res.ok]
    # The fixture repeats 2021 numbers in 2022, so only the 2022 CDC comparisons must fail.
    assert set(failed.check_id) == {"S-01"}
    assert failed.desc.str.contains("2022").all()
    assert {"S-03", "S-04", "S-05", "S-06", "S-07"} <= set(res.check_id)


def test_months_add_up_to_year(tables):
    m = tables["viz_kpi_monthly"].groupby(["data_year", "outcome"]).numerator.sum()
    a = tables["viz_kpi_annual"].set_index(["data_year", "outcome"]).numerator
    assert m.sort_index().equals(a.sort_index())
