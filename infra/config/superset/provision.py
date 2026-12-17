"""Provision the M6 dashboards in Superset from code (run by the one-shot `superset-init`).

Creates (or replaces) the Trino connection, one dataset per serving table of
``gold_viz_2021_2024_r2`` (Gold release R2), the charts and 6 dashboards, one per persona
question (docs/viz/m6-report.md):

    0. Bắt đầu: chọn câu hỏi, phương pháp & quy tắc hiển thị   (everyone)
    1. Tổng quan sinh non / nhẹ cân (PTB, LBW, VLBW, ELBW)      (UC1, Program Manager)
    2. Yếu tố mẹ và trẻ: nhóm nào nguy cơ cao hơn               (UC2, Public Health Analyst)
    3. Tử vong sơ sinh                                          (UC3, Program Manager)
    4. Bối cảnh quốc tế: Việt Nam, Mỹ và thế giới               (UC4, Public Health Analyst)
    5. Chất lượng dữ liệu, dữ liệu thiếu và TPEHG               (UC5, Data Quality Analyst)

Charts only filter and draw: every number comes pre-computed (and small cells pre-suppressed)
from transform/viz/m6_serving.py; a metric is MAX(x) over exactly one row per cell. The story
text (question -> insight -> recommendation) is read from the same tables through Trino.

Idempotent: dashboards with our slugs and their charts are deleted and recreated, so manual
edits in the UI are overwritten on the next run (change this file instead).
"""

# SQL below is built only from constants and VIZ_SCHEMA (validated as snake_case at start);
# the Trino cursor and requests kwargs are untyped third-party objects.
# ruff: noqa: S608, ANN401, E501  (long Vietnamese story text)
from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from typing import Any

import requests
import trino

URL = os.environ.get("SUPERSET_URL", "http://superset:8088").rstrip("/")
ADMIN_PASSWORD = os.environ["SUPERSET_ADMIN_PASSWORD"]
TRINO_URI = os.environ.get("TRINO_URI", "trino://superset@trino:8080/lakehouse")
SCHEMA = os.environ.get("VIZ_SCHEMA", "gold_viz_2021_2024_r2")
if not re.fullmatch(r"[a-z_][a-z0-9_]*", SCHEMA):
    sys.exit(f"VIZ_SCHEMA must be snake_case, got {SCHEMA!r}")
DB_NAME = "Lakehouse (Trino)"
MAIN = "us_all_exploratory_v1"
COMPARE = "us_singleton_exploratory_v1"
PTB, LBW = "Sinh non (<37 tuần, OE)", "Nhẹ cân (<2500 g)"
VLBW, ELBW = "Rất nhẹ cân (<1500 g)", "Cực nhẹ cân (<1000 g)"
# One hue per measure (lecture 7/8: hue is for categories, position for quantities).
BLUE, ORANGE, GREEN, RED, GREY = "#2a78d1", "#e8772e", "#2a9d8f", "#c0392b", "#8a8f98"
LABEL_COLORS = {
    PTB: BLUE,
    LBW: ORANGE,
    VLBW: GREEN,
    ELBW: RED,
    "Việt Nam": RED,
    "Mỹ": BLUE,
    "Toàn cầu": GREY,
    "World": GREY,
}
TABLES = [
    "viz_kpi_annual",
    "viz_kpi_trend_change",
    "viz_kpi_monthly",
    "viz_birth_weight",
    "viz_maternal_age",
    "viz_maternal_education",
    "viz_maternal_education_code",
    "viz_factor_comparison",
    "viz_factor_ranking",
    "viz_crosstab_age",
    "viz_infant_mortality",
    "viz_infant_deaths",
    "viz_country_trend",
    "viz_country_coverage",
    "viz_data_quality",
    "viz_tpehg_coverage",
]
VERBOSE = {
    "data_year": "Năm",
    "birth_month": "Tháng sinh",
    "outcome_label": "Chỉ số",
    "cohort_label": "Cohort",
    "display_births": "Số ca sinh",
    "display_numerator": "Tử số (ca có sự kiện)",
    "display_denominator": "Mẫu số (ca biết outcome)",
    "display_missing": "Thiếu outcome",
    "display_rate": "Tỷ lệ",
    "display_ci": "CI 95% (%)",
    "display_rr": "RR (lần)",
    "display_rd": "RD (điểm %)",
    "axis_label": "Nhóm",
    "group_label": "Nhóm",
    "factor_label": "Yếu tố",
    "is_notable": "Đáng chú ý (D-09)",
    "n_years_consistent": "Số năm cùng hướng",
    "excess_cases": "Số ca vượt",
    "share_of_cases_pct": "% tổng số ca của nhóm",
    "display_excess": "Số ca vượt",
    "display_share": "% tổng số ca",
    "display_notable": "Đáng chú ý (D-09)",
    "display_valid_pool": "Tỷ lệ chung của các nhóm có dữ liệu",
    "display_change": "Thay đổi 2021→2024",
    "direction": "Xếp loại (D-09)",
    "metric_family": "Nhóm chỉ số",
    "metric_id": "Chỉ số DQ",
    "display_value": "Giá trị",
    "source_layer": "Tầng",
    "scope_id": "Phạm vi",
    "stage": "Giai đoạn",
    "run_id": "Run",
    "measured_at": "Thời điểm đo (không phải ngày sinh)",
    "time_basis": "Cơ sở thời gian",
    "unit": "Đơn vị",
    "status": "Trạng thái",
    "is_suppressed": "Bị che (< 10)",
    "missing_pct": "% thiếu outcome",
    "rate_pct": "Tỷ lệ (%)",
    "category_label": "Nhóm",
    "display_deaths": "Số tử vong (ước tính RECWT)",
    "display_ratio": "Gấp so với nhóm tham chiếu",
    "rate_per_1000": "Tỷ suất (‰)",
    "series_label": "Chuỗi số liệu (chỉ số — nguồn)",
    "area_name": "Quốc gia / khu vực",
    "area_type_label": "Loại khu vực",
    "display_rank": "Hạng (cao → thấp)",
    "unit_label": "Đơn vị",
    "highlight": "Nhóm so sánh",
    "source_label": "Nguồn",
}
FOOTNOTE = (
    "*Nguồn: CDC/NCHS Natality qua Gold release `gold_release_030_r2` (chưa publish). "
    "Số liệu mô tả, chưa hiệu chỉnh, không diễn giải nhân quả. PTB theo tuổi thai ước tính sản "
    "khoa (OE); mẫu số = ca biết tuổi thai / cân nặng. **Chỉ dùng nội bộ** "
    '(`is_safe_for_public_serving = FALSE`); ô < 10 ca hiện "< 10", ô 0 ca hiện "0 ca".*'
)
WATERMARK = "**Gold R2 — nội bộ, chưa publish.**"


# ------------------------------------------------------------------------------- HTTP client
class Api:
    def __init__(self) -> None:
        self.s = requests.Session()
        self.s.headers["Referer"] = URL
        for _ in range(60):
            try:
                if self.s.get(f"{URL}/health", timeout=5).ok:
                    break
            except requests.RequestException:
                pass
            time.sleep(5)
        r = self.s.post(
            f"{URL}/api/v1/security/login",
            json={"username": "admin", "password": ADMIN_PASSWORD, "provider": "db"},
            timeout=30,
        )
        r.raise_for_status()
        self.s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        csrf = self.s.get(f"{URL}/api/v1/security/csrf_token/", timeout=30)
        csrf.raise_for_status()
        self.s.headers["X-CSRFToken"] = csrf.json()["result"]

    def call(self, method: str, path: str, **kw: Any) -> dict:
        for attempt in range(8):  # Superset rate-limits the API (429): back off and retry
            r = self.s.request(method, f"{URL}/api/v1/{path}", timeout=120, **kw)
            if r.status_code != 429:
                break
            time.sleep(0.5 * (attempt + 1))
        if not r.ok:
            raise RuntimeError(f"{method} {path}: {r.status_code} {r.text[:800]}")
        return r.json() if r.content else {}

    def list(self, resource: str) -> list[dict]:
        out, page = [], 0
        while True:
            res = self.call("GET", f"{resource}/?q=(page:{page},page_size:100)")["result"]
            out += res
            if len(res) < 100:
                return out
            page += 1


# ------------------------------------------------------------------- database and datasets
def ensure_database(api: Api) -> int:
    body = {
        "database_name": DB_NAME,
        "sqlalchemy_uri": TRINO_URI,
        "expose_in_sqllab": True,
        "allow_run_async": False,
        "allow_dml": False,
    }
    for d in api.list("database"):
        if d["database_name"] == DB_NAME:
            api.call("PUT", f"database/{d['id']}", json=body)
            return d["id"]
    return api.call("POST", "database/", json=body)["id"]


COLUMN_KEYS = {
    "id",
    "column_name",
    "type",
    "verbose_name",
    "description",
    "expression",
    "filterable",
    "groupby",
    "is_active",
    "is_dttm",
    "python_date_format",
    "uuid",
}


def ensure_datasets(api: Api, db_id: int) -> dict[str, int]:
    existing = {
        (d.get("schema"), d["table_name"]): d["id"]
        for d in api.list("dataset")
        if d.get("database", {}).get("id") == db_id
    }
    ids: dict[str, int] = {}
    for t in TABLES:
        ds_id = existing.get((SCHEMA, t))
        if ds_id is None:
            ds_id = api.call(
                "POST", "dataset/", json={"database": db_id, "schema": SCHEMA, "table_name": t}
            )["id"]
        else:  # pick up columns added to the serving table
            api.call("PUT", f"dataset/{ds_id}/refresh")
        ds = api.call("GET", f"dataset/{ds_id}")["result"]
        cols = []
        for c in ds["columns"]:
            c = {k: v for k, v in c.items() if k in COLUMN_KEYS and v is not None}
            if c["column_name"] in VERBOSE:
                c["verbose_name"] = VERBOSE[c["column_name"]]
            cols.append(c)
        api.call(
            "PUT",
            f"dataset/{ds_id}",
            json={
                "description": f"M6 serving table {SCHEMA}.{t} (transform/viz/m6_serving.py)",
                "columns": cols,
            },
        )
        ids[t] = ds_id
    return ids


# ----------------------------------------------------------------------------- chart params
def metric(sql: str, label: str) -> dict:
    return {
        "expressionType": "SQL",
        "sqlExpression": sql,
        "label": label,
        "optionName": f"metric_{uuid.uuid5(uuid.NAMESPACE_URL, sql + label).hex[:12]}",
    }


def where(*sql: str) -> list[dict]:
    return [
        {
            "expressionType": "SQL",
            "clause": "WHERE",
            "sqlExpression": s,
            "filterOptionName": f"filter_{uuid.uuid5(uuid.NAMESPACE_URL, s).hex[:12]}",
        }
        for s in sql
    ]


RATE = metric("MAX(rate_pct)", "Tỷ lệ (%)")


def big_number(m: dict, filters: list[dict], fmt: str, subtitle: str) -> dict:
    return {
        "viz_type": "big_number_total",
        "metric": m,
        "adhoc_filters": filters,
        "y_axis_format": fmt,
        "header_font_size": 0.4,
        "subheader": subtitle,
        "subtitle": subtitle,
        "subheader_font_size": 0.15,
        "subtitle_font_size": 0.15,
    }


def line(
    x: str,
    metrics: list[dict],
    groupby: list[str],
    filters: list[dict],
    x_title: str,
    y_title: str,
    fmt: str = ",.2f",
    show_value: bool = True,
) -> dict:
    return {
        "viz_type": "echarts_timeseries_line",
        "x_axis": x,
        "xAxisForceCategorical": True,
        "metrics": metrics,
        "groupby": groupby,
        "adhoc_filters": filters,
        "row_limit": 10000,
        "x_axis_title": x_title,
        "x_axis_title_margin": 30,
        "xAxisLabelRotation": 0,
        "y_axis_title": y_title,
        "y_axis_title_margin": 40,
        "y_axis_title_position": "Left",
        "y_axis_format": fmt,
        "truncateYAxis": False,
        "y_axis_bounds": [None, None],
        "show_legend": True,
        "legendType": "scroll",
        "legendOrientation": "top",
        "rich_tooltip": True,
        "markerEnabled": True,
        "markerSize": 6,
        "show_value": show_value,
        "zoomable": False,
    }


def bar(
    x: str,
    metrics: list[dict],
    groupby: list[str],
    filters: list[dict],
    x_title: str,
    y_title: str,
    fmt: str = ",.2f",
) -> dict:
    p = line(x, metrics, groupby, filters, x_title, y_title, fmt)
    p.update(
        viz_type="echarts_timeseries_bar",
        orientation="vertical",
        xAxisLabelRotation=30,
        x_axis_sort=x,
        x_axis_sort_asc=True,
        y_axis_bounds=[0, None],
    )
    return p


def dots(
    x: str, metrics: list[dict], groupby: list[str], filters: list[dict], x_title: str
) -> dict:
    """RR as dots on a log axis: a ratio is read against 1, not 0, so no bar lengths
    (lecture 9 p13-14, lecture 8 p9-11); the reference group sits on 1,00."""
    p = line(x, metrics, groupby, filters, x_title, "RR (lần, thang log; 1 = tham chiếu)")
    p.update(
        viz_type="echarts_timeseries_scatter",
        logAxis=True,
        y_axis_bounds=[0.5, 2],
        markerSize=14,
        xAxisLabelRotation=30,
        x_axis_sort=x,
        x_axis_sort_asc=True,
    )
    return p


def table(columns: list[str], filters: list[dict], order: list[tuple[str, bool]]) -> dict:
    return {
        "viz_type": "table",
        "query_mode": "raw",
        "all_columns": columns,
        "order_by_cols": [json.dumps([c, asc]) for c, asc in order],
        "adhoc_filters": filters,
        "row_limit": 2000,
        "server_page_length": 10,
        "include_search": True,
        "show_cell_bars": False,
        "table_timestamp_format": "%Y-%m-%d %H:%M:%S",
    }


def pivot(rows: list[str], cols: list[str], m: dict, filters: list[dict], fmt: str) -> dict:
    return {
        "viz_type": "pivot_table_v2",
        "groupbyRows": rows,
        "groupbyColumns": cols,
        "metrics": [m],
        "metricsLayout": "COLUMNS",
        "aggregateFunction": "Maximum",
        "valueFormat": fmt,
        "rowOrder": "key_a_to_z",
        "colOrder": "key_a_to_z",
        "rowTotals": False,
        "colTotals": False,
        "adhoc_filters": filters,
        "row_limit": 10000,
    }


# ------------------------------------------------------------------------------ story text
def q(cur: Any, sql: str) -> list[tuple]:
    cur.execute(sql)
    return cur.fetchall()


def vn(x: float, d: int = 2) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def story(cur: Any) -> dict[str, str]:
    """Insights read from the serving tables, so the text always matches the charts."""
    t = f"lakehouse.{SCHEMA}"
    last = q(cur, f"SELECT max(data_year) FROM {t}.viz_kpi_annual")[0][0]
    head = {
        (o, c): (rate, disp, num, den)
        for o, c, rate, disp, num, den in q(
            cur,
            f"SELECT outcome, cohort_id, rate_pct, display_rate, numerator, n_births "
            f"FROM {t}.viz_kpi_annual WHERE data_year = {last}",
        )
    }
    chg = dict(
        (o, (txt, d))
        for o, txt, d in q(
            cur,
            f"SELECT outcome, display_change, direction FROM {t}.viz_kpi_trend_change "
            f"WHERE cohort_id = '{MAIN}'",
        )
    )
    bw = {
        (o, y): (disp, rate)
        for o, y, disp, rate in q(
            cur,
            f"SELECT outcome, data_year, display_rate, rate_pct FROM {t}.viz_birth_weight "
            f"WHERE cohort_id = '{MAIN}' AND period_type = 'annual'",
        )
    }
    p_all, p_single = head[("ptb", MAIN)], head[("ptb", COMPARE)]
    multi_births = 100 * (p_all[3] - p_single[3]) / p_all[3]
    multi_ptb = 100 * (p_all[2] - p_single[2]) / p_all[2]
    months = q(
        cur,
        f"SELECT birth_month, 100e0 * sum(numerator) / sum(denominator) FROM {t}.viz_kpi_monthly "
        f"WHERE cohort_id = '{MAIN}' AND outcome = 'ptb' GROUP BY 1 ORDER BY 2",
    )
    lo, hi = months[0], months[-1]
    vl0, vl1 = bw[("vlbw", last - 3)][1], bw[("vlbw", last)][1]

    # ---- UC2: factors (latest year, singleton; PTB)
    top = q(
        cur,
        f"SELECT name, display_rate, display_rr, display_rd FROM {t}.viz_factor_ranking "
        f"WHERE outcome = 'ptb' AND factor NOT IN ('plurality', 'infant_sex') "
        f"AND NOT is_suppressed ORDER BY rr DESC LIMIT 6",
    )
    n_notable = q(
        cur,
        f"SELECT count(*) FROM {t}.viz_factor_ranking WHERE outcome = 'ptb' AND is_notable "
        f"AND factor NOT IN ('plurality', 'infant_sex')",
    )[0][0]
    burden = q(
        cur,
        f"SELECT name, share_of_cases_pct FROM {t}.viz_factor_ranking WHERE outcome = 'ptb' "
        f"AND factor = 'mother_age_years' ORDER BY share_of_cases_pct DESC LIMIT 1",
    )[0]
    multi = q(
        cur,
        f"SELECT name, display_rate, display_rr FROM {t}.viz_factor_ranking "
        f"WHERE outcome = 'ptb' AND factor = 'plurality' ORDER BY rr",
    )
    xt = q(
        cur,
        f"SELECT factor_label, min(rr), max(rr) FROM {t}.viz_crosstab_age "
        f"WHERE outcome = 'ptb' AND NOT is_suppressed GROUP BY 1 ORDER BY 1",
    )
    rows2 = "\n".join(f"| {n} | {r}% | {rr} | {rd} |" for n, r, rr, rd in top)
    xt_txt = "; ".join(f"{f}: RR {vn(a)}–{vn(b)}" for f, a, b in xt)

    # ---- UC3: infant mortality
    im = {
        (rt, cat, y): (disp, ratio, share)
        for rt, cat, y, disp, ratio, share in q(
            cur,
            f"SELECT rate_type, category_code, data_year, display_rate, display_ratio, "
            f"display_share FROM {t}.viz_infant_mortality",
        )
    }
    y3 = max(y for *_, y in im)
    terr = q(
        cur,
        f"SELECT data_year, display_deaths FROM {t}.viz_infant_deaths "
        f"WHERE population_scope = 'LINKED_TERRITORIES_PERIOD' ORDER BY data_year",
    )

    # ---- UC4: country
    vn_pt = q(
        cur,
        f"SELECT series_label, data_year, display_value, display_rank FROM {t}.viz_country_trend "
        f"WHERE is_vietnam AND is_latest_year AND area_type = 'country' ORDER BY 1",
    )
    us_pt = {
        r[0]: r
        for r in q(
            cur,
            f"SELECT series_label, data_year, display_value, display_rank FROM "
            f"{t}.viz_country_trend WHERE is_usa AND is_latest_year AND area_type = 'country'",
        )
    }
    wl_pt = {
        r[0]: r[1]
        for r in q(
            cur,
            f"SELECT series_label, display_value FROM {t}.viz_country_trend "
            f"WHERE area_type = 'world' AND is_latest_year",
        )
    }
    rows4 = "\n".join(
        f"| {s} | {vv} ({y}) · hạng {rk} | {us_pt[s][2]} · hạng {us_pt[s][3]} | {wl_pt.get(s, '–')} |"
        for s, y, vv, rk in vn_pt
        if s in us_pt
    )

    # ---- UC5: quality
    miss = dict(
        (o, (a, b))
        for o, a, b in q(
            cur,
            f"SELECT outcome, max(CASE WHEN data_year = {last} - 3 THEN missing_pct END), "
            f"max(CASE WHEN data_year = {last} THEN missing_pct END) FROM {t}.viz_kpi_annual "
            f"WHERE cohort_id = '{MAIN}' GROUP BY 1",
        )
    )
    n_hidden = q(cur, f"SELECT count(*) FROM {t}.viz_data_quality WHERE is_suppressed")[0][0]
    mnar = q(
        cur,
        f"SELECT factor_label, display_births, display_rate, display_valid_pool "
        f"FROM {t}.viz_factor_comparison WHERE outcome = 'ptb' AND data_year = {last} "
        f"AND group_kind = 'missing' AND \"group\" LIKE '%unknown%' AND NOT is_suppressed "
        f"AND factor IN ('prior_preterm_birth', 'mother_education', 'prenatal_care_start_month', "
        f"'prepregnancy_bmi_recode6') ORDER BY factor_label",
    )
    mnar_rows = "\n".join(f"| {f} | {b} | {r}% | {p}% |" for f, b, r, p in mnar)
    tp = {
        m: (a, b, d)
        for m, a, b, d in q(
            cur, f"SELECT metric, numerator, denominator, display_pct FROM {t}.viz_tpehg_coverage"
        )
    }
    return {
        "uc1": (
            f"### Insight → Khuyến nghị ({last})\n"
            f"1. **PTB {p_all[1]}%, LBW {head[('lbw', MAIN)][1]}%.** 2021→{last}: PTB "
            f"{chg['ptb'][0]}, *{chg['ptb'][1]}*; LBW {chg['lbw'][0]}, *{chg['lbw'][1]}*. "
            f"→ Theo dõi hằng năm; phân bổ nguồn lực theo **nhóm** thay vì theo biến động năm.\n"
            f"2. **VLBW giảm**: {vn(vl0)}% → {vn(vl1)}% ({vn(100 * (vl1 / vl0 - 1), 1)}% tương "
            f"đối); ELBW gần như đi ngang ({bw[('elbw', last - 3)][0]}% → "
            f"{bw[('elbw', last)][0]}%). → Thêm VLBW vào KPI phụ; VLBW/ELBW là **tập con** của LBW, "
            f"không cộng.\n"
            f"3. **Đa thai** chỉ {vn(multi_births, 1)}% số ca sinh nhưng chiếm "
            f"**{vn(multi_ptb, 1)}% số ca sinh non**. → Báo cáo PTB kèm số của sinh đơn "
            f"({p_single[1]}%); so sánh nhóm trên cohort sinh đơn.\n"
            f"4. **Theo mùa** (gộp các năm): PTB cao nhất tháng {hi[0]} ({vn(hi[1])}%), thấp "
            f"nhất tháng {lo[0]} ({vn(lo[1])}%), biên độ {vn(hi[1] - lo[1])} điểm %. → So kỳ "
            f"báo cáo với **cùng tháng năm trước**, không so tháng liền kề.\n\n{FOOTNOTE}"
        ),
        "uc2": (
            f"### Insight → Khuyến nghị (sinh đơn, {last})\n"
            f"**{n_notable} nhóm** vượt tiêu chí *đáng chú ý* (D-09: \\|RD\\| ≥ 1 điểm %, "
            f"RR ≥ 1,25, cùng hướng và CI không chứa 0 cả 4 năm). Sáu nhóm có RR cao nhất "
            f"(PTB):\n\n"
            f"| Nhóm | PTB | RR | RD (điểm %) |\n|---|---:|---:|---:|\n{rows2}\n\n"
            f"- **Tỷ lệ cao ≠ nhiều ca:** nhiều ca sinh non nhất ở nhóm **{burden[0]}** "
            f"({vn(burden[1], 1)}% số ca PTB) vì nhóm này đông nhất. → Kế hoạch xét cả nhóm "
            f"nguy cơ (tỷ lệ) lẫn gánh nặng (số ca vượt).\n"
            f"- **Không chỉ do tuổi:** trong từng nhóm tuổi, nguy cơ vẫn cao hơn ở nhóm có yếu tố "
            f"({xt_txt}).\n"
            f"- **Đa thai trình bày riêng**, trên cohort mọi ca sinh: "
            + "; ".join(f"{n} PTB {r}% (RR {rr})" for n, r, rr in multi)
            + ".\n"
            f"- **Đọc thận trọng:** tăng cân thai kỳ (`WTGAIN_REC`) là mức **tuyệt đối**, không "
            f"phải đạt/không đạt khuyến nghị, và bị nhiễu ngược (thai sinh sớm có ít thời gian "
            f"tăng cân); khám thai quý 3 có PTB thấp hơn quý 1 vì thiên lệch thời điểm. Mọi RR là "
            f"mô tả, chưa hiệu chỉnh, không nhân quả (M5 kiểm định).\n"
            f'- Khối "Thiếu thông tin" không xếp hạng và không tính RR (D-03).\n\n{FOOTNOTE}'
        ),
        "uc3": (
            f"### Insight → Khuyến nghị (Mỹ, {y3})\n"
            f"1. **Tỷ suất tử vong dưới 1 tuổi {im[('infant_total', 'all', y3)][0]}‰** "
            f"(2023: {im[('infant_total', 'all', y3 - 1)][0]}‰).\n"
            f"2. **{im[('death_age_group', 'early_neonatal', y3)][2]}% ca tử vong xảy ra trong "
            f"tuần đầu** (tỷ suất sơ sinh sớm {im[('death_age_group', 'early_neonatal', y3)][0]}‰). "
            f"→ Nguồn lực chăm sóc quanh sinh và sơ sinh sớm.\n"
            f"3. **Trẻ sinh non tử vong {im[('preterm_status', 'preterm', y3)][0]}‰, gấp "
            f"{im[('preterm_status', 'preterm', y3)][1]}** trẻ đủ tháng "
            f"({im[('preterm_status', 'term', y3)][0]}‰); **trẻ nhẹ cân "
            f"{im[('lbw_status', 'lbw', y3)][0]}‰, gấp {im[('lbw_status', 'lbw', y3)][1]}** trẻ "
            f"không nhẹ cân. → Nối KPI sinh non/nhẹ cân với kết cục tử vong trong báo cáo.\n\n"
            f"*Đọc đúng:* đây là tỷ suất **giai đoạn** (period) = tử vong trong năm ước tính có "
            f"trọng số RECWT ÷ ca sinh sống cùng năm × 1.000, **không phải** theo đoàn hệ sinh; mô "
            f"tả, không nhân quả. Chỉ có 2 năm ({y3 - 1}–{y3}), không nói xu hướng. Lãnh thổ chỉ "
            f"báo số ca "
            f"({'; '.join(f'{y}: {d}' for y, d in terr)}), không tính tỷ suất. **Không có phân "
            f"tích nguyên nhân tử vong** (mã `UCODR130` chưa có nhãn).\n\n{WATERMARK}"
        ),
        "uc4": (
            f"### Việt Nam và Mỹ so với thế giới (năm mới nhất của từng chuỗi)\n\n"
            f"| Chuỗi số liệu (chỉ số — nguồn) | Việt Nam | Mỹ | Toàn cầu |\n"
            f"|---|---|---|---:|\n{rows4}\n\n"
            f"- Đây là **ước tính mô hình của tổ chức quốc tế**, khác nguồn, năm và phương pháp "
            f"với số NCHS: **không so trực tiếp** với PTB/LBW của dashboard 1.\n"
            f"- Hạng = vị trí trong các quốc gia có số liệu của **cùng chuỗi, cùng năm** (1 = giá "
            f"trị cao nhất); không phải xếp loại tốt/xấu, vì chỉ số khác nhau về chiều.\n"
            f"- WHO và UNICEF cùng công bố LBW nhưng là **hai chuỗi riêng**; trùng khớp gần như "
            f"hoàn toàn (bảng độ phủ), nên dùng một chuỗi là đủ. World Bank WDI **không có trường "
            f"đơn vị**: đơn vị lấy theo tên chỉ số.\n"
            f"- Không tính trung bình giữa các nước; số **Toàn cầu** là số do nguồn công bố.\n\n"
            f"*Nguồn: WHO GHO, UNICEF SDMX, World Bank WDI. {WATERMARK}*"
        ),
        "uc5": (
            f"### Insight → Khuyến nghị\n"
            f"- Thiếu tuổi thai: {vn(miss['ptb'][0], 3)}% ({last - 3}) → "
            f"**{vn(miss['ptb'][1], 3)}%** ({last}); thiếu cân nặng: {vn(miss['lbw'][0], 3)}% → "
            f"{vn(miss['lbw'][1], 3)}%. → Hỏi M2 nguyên nhân; tỷ lệ tuyệt đối nhỏ, KPI vẫn dùng "
            f"mẫu số = ca biết outcome.\n"
            f"- **Thiếu không ngẫu nhiên:** ca *không rõ* có PTB khác ca có dữ liệu "
            f"(sinh đơn, {last}):\n\n"
            f"| Yếu tố | Số ca không rõ | PTB nhóm không rõ | PTB chung nhóm có dữ liệu |\n"
            f"|---|---:|---:|---:|\n{mnar_rows}\n\n"
            f"  → Không bỏ ca thiếu khi so sánh; hiển thị khối riêng và báo M5.\n"
            f"- **TPEHG:** chỉ {tp['recordings'][0]}/{tp['recordings'][1]} bản ghi có tín hiệu "
            f"đầy đủ ({tp['sample_points'][2]} điểm mẫu): độ phủ **exploratory**, không dùng cho "
            f"KPI, không phải kết quả mô hình.\n"
            f"- {n_hidden} quan sát DQ có số đếm < 10 được che.\n\n"
            f"*Đây là **lịch sử batch**, không phải monitor realtime. `measured_at` là thời điểm "
            f"đo, không phải ngày sinh. Không cộng giữa run, flag hay biến; status `pass` đơn lẻ "
            f"không chứng nhận cả pipeline.*"
        ),
    }


HUB = """# Bắt đầu: chọn câu hỏi của bạn
**Gold R2 · nội bộ, chưa publish.** Số liệu mô tả sinh non (PTB) và nhẹ cân (LBW) của Mỹ
2021–2024 (CDC/NCHS, ~14,7 triệu ca sinh), tử vong sơ sinh, chỉ số quốc gia WHO/UNICEF/World Bank
và độ phủ tín hiệu PhysioNet TPEHG.

| Bạn là… | Câu hỏi | Mở dashboard |
|---|---|---|
| Quản lý chương trình | PTB, LBW, VLBW, ELBW đang ở mức nào, có đổi theo năm/tháng? | [1 · Tổng quan](/superset/dashboard/m6-1-overview/) |
| Chuyên viên y tế công cộng | Nhóm mẹ/trẻ nào có nguy cơ cao hơn, cao hơn bao nhiêu, gánh nặng ở đâu? | [2 · Yếu tố mẹ và trẻ](/superset/dashboard/m6-2-factors/) |
| Quản lý chương trình | Tử vong sơ sinh ở mức nào, tập trung ở tuổi nào, ở trẻ sinh non/nhẹ cân? | [3 · Tử vong sơ sinh](/superset/dashboard/m6-3-infant/) |
| Chuyên viên y tế công cộng | Việt Nam và Mỹ ở đâu so với thế giới? | [4 · Bối cảnh quốc tế](/superset/dashboard/m6-4-country/) |
| Chuyên viên chất lượng dữ liệu | Thiếu/imputed ở đâu, có làm lệch so sánh? TPEHG phủ đến đâu? | [5 · Chất lượng dữ liệu](/superset/dashboard/m6-5-quality/) |

**Cách đọc mỗi dashboard:** tiêu đề biểu đồ nêu **kết luận**; cuối trang có khối
*Insight → Khuyến nghị* (tính từ chính các bảng này). Muốn xem số chính xác: bảng chi tiết cuối trang.

## Quy tắc hiển thị (đã chốt với M4, kiểm bằng test)
- **Tỷ lệ = Σ tử số ÷ Σ mẫu số**, không lấy trung bình các tỷ lệ. Mẫu số PTB = ca biết tuổi
  thai; LBW/VLBW/ELBW = ca biết cân nặng. CI Wilson 95%; RR và RD so với **nhóm tham chiếu
  chọn trước** (tuổi 25–29, học vấn cử nhân trở lên, "Không", bảo hiểm tư…).
- **Cohort chồng lấn, không cộng:** `us_all` (KPI chính, khớp số CDC), `us_singleton` (so sánh
  nhóm), `us_resident` (độ nhạy). VLBW ⊂ LBW, ELBW ⊂ VLBW: không cộng.
- **Ba trạng thái khác nhau:** `< 10` = ô bị che (1–9 ca, che cả phần bù và che bổ sung);
  `0 ca` = structural zero; ô trống = không có mẫu số. Khối **"Thiếu thông tin"** để riêng,
  không xếp hạng, không RR.
- **Mô tả, chưa hiệu chỉnh, không nhân quả.** Chênh lệch đáng chú ý (D-09): \\|RD\\| ≥ 1 điểm %,
  RR ≥ 1,25 (hoặc ≤ 0,80), cùng hướng, CI không chứa 0 cả 4 năm.
- **Số quốc tế** là ước tính mô hình, khác nguồn: không cộng, không trung bình, không so
  trực tiếp với NCHS. **TPEHG** chỉ 3/300 bản ghi: không phải kết quả mô hình.

**Giới hạn:** chỉ 4 năm 2021–2024 (2025 dành cho M5); chỉ dùng nội bộ
(`is_safe_for_public_serving = FALSE`). **Nguồn:** CDC/NCHS · WHO · UNICEF · World Bank ·
PhysioNet (ODC-By). **Tài liệu:** `docs/analytics/m4-decisions.md`, `docs/viz/m6-report.md`.
"""


# ---------------------------------------------------------------------------- dashboards
def hbar(
    x: str,
    m: dict,
    filters: list[dict],
    x_title: str,
    y_title: str,
    limit: int,
    fmt: str = ",.0f",
    groupby: list[str] | None = None,
) -> dict:
    """Horizontal bars sorted by value (top ``limit``): bars from 0, so length = quantity."""
    p = bar(x, [m], groupby or [], filters, x_title, y_title, fmt)
    p.update(
        orientation="horizontal",
        xAxisLabelRotation=0,
        x_axis_sort=m["label"],
        x_axis_sort_asc=False,
        row_limit=limit,
        show_value=True,
        show_legend=bool(groupby),
    )
    return p


def charts_spec(ds: dict[str, int]) -> list[dict]:
    """Every dashboard as rows of (chart or markdown, width)."""
    main, comp = f"cohort_id = '{MAIN}'", f"cohort_id = '{COMPARE}'"
    a, tc, mo, bw = (
        ds["viz_kpi_annual"],
        ds["viz_kpi_trend_change"],
        ds["viz_kpi_monthly"],
        ds["viz_birth_weight"],
    )
    fc, rk, xt = ds["viz_factor_comparison"], ds["viz_factor_ranking"], ds["viz_crosstab_age"]
    im, idt = ds["viz_infant_mortality"], ds["viz_infant_deaths"]
    ct, cc = ds["viz_country_trend"], ds["viz_country_coverage"]
    dq, tp = ds["viz_data_quality"], ds["viz_tpehg_coverage"]
    rr = metric("MAX(rr)", "RR so với tham chiếu (lần)")
    above = metric("MAX(100 * (rr - 1))", "Cao hơn nhóm tham chiếu (%)")
    excess = metric("MAX(excess_cases)", "Số ca sinh non vượt so với nhóm tham chiếu")
    rate1000 = metric("MAX(rate_per_1000)", "Tỷ suất (‰)")
    share = metric("MAX(share_of_deaths_pct)", "% số ca tử vong")
    valid = "group_kind = 'valid'"
    detail = [
        "axis_label",
        "outcome_label",
        "display_births",
        "display_numerator",
        "display_denominator",
        "display_rate",
        "display_ci",
        "display_rr",
        "display_rd",
        "display_excess",
        "display_share",
        "display_notable",
        "n_years_consistent",
    ]

    def c(name: str, ds_id: int, params: dict, w: int, h: int = 50, f: tuple = ()) -> dict:
        return {"name": name, "ds": ds_id, "params": params, "w": w, "h": h, "f": f}

    def head(md: str, h: int = 14) -> list[dict]:
        return [{"md": md, "w": 12, "h": h}]

    def tiles(items: list[tuple[str, int, dict, int]]) -> list[dict]:
        return [c(n, d, p, w, 30) for n, d, p, w in items]

    y24 = "data_year = 2024"
    return [
        {
            "slug": "m6-0-start",
            "title": "M6 · 0. Bắt đầu: chọn câu hỏi, phương pháp & quy tắc hiển thị",
            "rows": [[{"md": HUB, "w": 12, "h": 150}]],
        },
        {
            "slug": "m6-1-overview",
            "title": "M6 · 1. Tổng quan sinh non / nhẹ cân (UC1)",
            "rows": [
                head(
                    "## PTB/LBW/VLBW/ELBW đang ở mức nào, có thay đổi theo năm, theo tháng?\n"
                    "*Persona: quản lý chương trình. Cohort: mọi ca sinh tại Mỹ (khớp số CDC). "
                    "Gold R2, chỉ dùng nội bộ.*"
                ),
                tiles(
                    [
                        (
                            "PTB 2024 (%)",
                            a,
                            big_number(
                                RATE,
                                where(main, "outcome = 'ptb'", y24),
                                ",.2f",
                                "Sinh non < 37 tuần, Mỹ 2024",
                            ),
                            3,
                        ),
                        (
                            "LBW 2024 (%)",
                            a,
                            big_number(
                                RATE,
                                where(main, "outcome = 'lbw'", y24),
                                ",.2f",
                                "Nhẹ cân < 2.500 g, Mỹ 2024",
                            ),
                            3,
                        ),
                        (
                            "VLBW 2024 (%)",
                            bw,
                            big_number(
                                RATE,
                                where(main, "outcome = 'vlbw'", "period_type = 'annual'", y24),
                                ",.2f",
                                "Rất nhẹ cân < 1.500 g (⊂ LBW)",
                            ),
                            2,
                        ),
                        (
                            "ELBW 2024 (%)",
                            bw,
                            big_number(
                                RATE,
                                where(main, "outcome = 'elbw'", "period_type = 'annual'", y24),
                                ",.2f",
                                "Cực nhẹ cân < 1.000 g (⊂ VLBW)",
                            ),
                            2,
                        ),
                        (
                            "Số ca sinh 2024",
                            a,
                            big_number(
                                metric("MAX(n_births)", "Số ca sinh"),
                                where(main, "outcome = 'ptb'", y24),
                                ",d",
                                "Ca sinh sống, Mỹ 2024",
                            ),
                            2,
                        ),
                    ]
                ),
                [
                    c(
                        "PTB và LBW đi ngang 2021–2024: thay đổi < 0,1 điểm %",
                        a,
                        line("data_year", [RATE], ["outcome_label"], where(main), "Năm", "%"),
                        6,
                    ),
                    c(
                        "VLBW giảm khoảng 4% tương đối, ELBW gần như đi ngang",
                        bw,
                        line(
                            "data_year",
                            [RATE],
                            ["outcome_label"],
                            where(main, "period_type = 'annual'", "outcome IN ('vlbw', 'elbw')"),
                            "Năm",
                            "%",
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "Đa thai chiếm 18,5% ca sinh non: bỏ đa thai, PTB còn 8,75%",
                        a,
                        line(
                            "data_year",
                            [RATE],
                            ["cohort_label"],
                            where("outcome = 'ptb'"),
                            "Năm",
                            "PTB, %",
                        ),
                        6,
                    ),
                    c(
                        "Bảng KPI theo năm: tử số, mẫu số, thiếu",
                        a,
                        table(
                            [
                                "data_year",
                                "outcome_label",
                                "display_rate",
                                "display_ci",
                                "display_numerator",
                                "display_denominator",
                                "display_missing",
                            ],
                            where(main),
                            [("outcome_label", False), ("data_year", True)],
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "PTB theo mùa: cao tháng 12–1, thấp tháng 8–9 (biên độ < 1 điểm %)",
                        mo,
                        line(
                            "birth_month",
                            [RATE],
                            ["data_year"],
                            where(main, "outcome = 'ptb'"),
                            "Tháng sinh",
                            "PTB, %",
                            show_value=False,
                        ),
                        6,
                    ),
                    c(
                        "LBW theo tháng sinh, mỗi đường một năm",
                        mo,
                        line(
                            "birth_month",
                            [RATE],
                            ["data_year"],
                            where(main, "outcome = 'lbw'"),
                            "Tháng sinh",
                            "LBW, %",
                            show_value=False,
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "Thay đổi 2021→2024 theo cohort (D-09)",
                        tc,
                        table(
                            ["outcome_label", "cohort_label", "display_change", "direction"],
                            [],
                            [("outcome_label", False), ("cohort_label", True)],
                        ),
                        12,
                        40,
                    )
                ],
                [{"md": "STORY:uc1", "w": 12, "h": 52}],
            ],
        },
        {
            "slug": "m6-2-factors",
            "title": "M6 · 2. Yếu tố mẹ và trẻ: nhóm nào nguy cơ cao hơn (UC2)",
            "filters": [
                {"id": "year", "name": "Năm", "ds": fc, "column": "data_year", "default": 2024},
                {
                    "id": "factor",
                    "name": "Yếu tố",
                    "ds": fc,
                    "column": "factor_label",
                    "default": "Hút thuốc khi mang thai",
                },
            ],
            "rows": [
                head(
                    "## Nhóm mẹ/trẻ nào có PTB/LBW cao hơn, cao hơn bao nhiêu, gánh nặng ở đâu?\n"
                    "*Persona: chuyên viên y tế công cộng. Cohort: **sinh đơn** (đa thai trình "
                    "bày riêng). Hai biểu đồ đầu: mọi yếu tố, năm mới nhất. Các biểu đồ sau: "
                    "chọn **năm** và **yếu tố** ở bộ lọc bên trái. Mô tả, không nhân quả.*",
                    16,
                ),
                [
                    c(
                        "Sản giật, tiền sử sinh non, tiểu đường trước thai kỳ: PTB gấp 3–4 lần "
                        "nhóm tham chiếu (top 15, năm 2024)",
                        rk,
                        hbar(
                            "name",
                            above,
                            where(comp, "outcome = 'ptb'", "rank_rr <= 15"),
                            "Nhóm",
                            "Cao hơn nhóm tham chiếu (%)",
                            15,
                        ),
                        6,
                        70,
                    ),
                    c(
                        "Tỷ lệ cao ≠ nhiều ca: nhóm nào đóng góp nhiều ca sinh non vượt nhất "
                        "(top 12, năm 2024)",
                        rk,
                        hbar(
                            "name",
                            excess,
                            where(comp, "outcome = 'ptb'", "rank_excess <= 12"),
                            "Nhóm",
                            "Số ca vượt",
                            12,
                        ),
                        6,
                        70,
                    ),
                ],
                [
                    c(
                        "PTB và LBW theo nhóm của yếu tố đã chọn (cột bắt đầu từ 0)",
                        fc,
                        bar(
                            "axis_label",
                            [RATE],
                            ["outcome_label"],
                            where(valid),
                            "Nhóm",
                            "%",
                        ),
                        6,
                        f=("year", "factor"),
                    ),
                    c(
                        "So với nhóm tham chiếu: RR của từng nhóm (chấm, thang log; 1 = bằng "
                        "tham chiếu)",
                        fc,
                        dots("axis_label", [rr], ["outcome_label"], where(valid), "Nhóm")
                        | {"y_axis_bounds": [0.2, 12]},
                        6,
                        f=("year", "factor"),
                    ),
                ],
                [
                    c(
                        "Chênh lệch ổn định cả 4 năm (RR PTB, yếu tố đã chọn)",
                        fc,
                        line(
                            "data_year",
                            [rr],
                            ["group_label"],
                            where(valid, "outcome = 'ptb'"),
                            "Năm",
                            "RR (lần, thang log)",
                            show_value=False,
                        )
                        | {"logAxis": True, "y_axis_bounds": [0.2, 12]},
                        6,
                        f=("factor",),
                    ),
                    c(
                        "Không chỉ do tuổi: RR PTB của yếu tố trong từng nhóm tuổi mẹ "
                        "(gộp 2021–2024)",
                        xt,
                        line(
                            "axis_label",
                            [rr],
                            ["factor_label"],
                            where("outcome = 'ptb'"),
                            "Nhóm tuổi mẹ",
                            "RR (lần, thang log)",
                        )
                        | {"logAxis": True, "y_axis_bounds": [1, 5], "xAxisLabelRotation": 0},
                        6,
                    ),
                ],
                [
                    c(
                        "Chi tiết yếu tố đã chọn: tử số, mẫu số, RR, RD, số ca vượt "
                        "(gồm khối Thiếu thông tin)",
                        fc,
                        table(
                            [*detail, "cohort_label"],
                            [],
                            [("outcome_label", False), ("axis_label", True)],
                        ),
                        12,
                        60,
                        f=("year", "factor"),
                    ),
                ],
                [{"md": "STORY:uc2", "w": 12, "h": 74}],
            ],
        },
        {
            "slug": "m6-3-infant",
            "title": "M6 · 3. Tử vong sơ sinh (UC3)",
            "rows": [
                head(
                    "## Tử vong sơ sinh ở mức nào, tập trung ở tuổi nào, ở trẻ sinh non/nhẹ cân?"
                    "\n*Persona: quản lý chương trình. NCHS Linked Birth/Infant Death, Mỹ 2023–2024. "
                    "Tỷ suất **giai đoạn** (period), mô tả, không nhân quả.*"
                ),
                tiles(
                    [
                        (
                            "Tử vong < 1 tuổi 2024 (‰)",
                            im,
                            big_number(
                                rate1000,
                                where("rate_type = 'infant_total'", y24),
                                ",.2f",
                                "Trên 1.000 ca sinh sống, Mỹ 2024",
                            ),
                            4,
                        ),
                        (
                            "Tử vong trong tuần đầu 2024 (%)",
                            im,
                            big_number(
                                share,
                                where("category_code = 'early_neonatal'", y24),
                                ",.1f",
                                "% số ca tử vong sơ sinh xảy ra < 7 ngày",
                            ),
                            4,
                        ),
                        (
                            "Sinh non: gấp bao nhiêu lần đủ tháng (2024)",
                            im,
                            big_number(
                                metric("MAX(rate_ratio)", "Gấp (lần)"),
                                where("category_code = 'preterm'", y24),
                                ",.1f",
                                "Tỷ suất tử vong trẻ sinh non ÷ trẻ đủ tháng",
                            ),
                            4,
                        ),
                    ]
                ),
                [
                    c(
                        "Trẻ sinh non và nhẹ cân tử vong cao hơn hàng chục lần (‰, cột từ 0)",
                        im,
                        bar(
                            "axis_label",
                            [rate1000],
                            ["data_year"],
                            where(
                                "rate_type IN ('preterm_status', 'lbw_status')",
                                valid,
                            ),
                            "Nhóm",
                            "Tử vong trên 1.000 ca sinh sống",
                        ),
                        6,
                    ),
                    c(
                        "Hơn một nửa ca tử vong sơ sinh xảy ra trong tuần đầu (% số ca tử vong)",
                        im,
                        bar(
                            "axis_label",
                            [share],
                            ["data_year"],
                            where("rate_type = 'death_age_group'"),
                            "Tuổi tử vong",
                            "% số ca tử vong",
                            ",.1f",
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "Tỷ suất theo tuổi tử vong (‰): sơ sinh sớm 2,87; muộn 0,79; sau sơ sinh 1,86",
                        im,
                        bar(
                            "axis_label",
                            [rate1000],
                            ["data_year"],
                            where("rate_type = 'death_age_group'"),
                            "Tuổi tử vong",
                            "‰",
                        ),
                        6,
                    ),
                    c(
                        "Số ca tử vong theo phạm vi (lãnh thổ chỉ báo số ca, không tính tỷ suất)",
                        idt,
                        table(
                            ["data_year", "scope_label", "display_deaths"],
                            [],
                            [("scope_label", True), ("data_year", True)],
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "Chi tiết: tử số (RECWT), mẫu số, tỷ suất, gấp bao nhiêu lần, % số ca "
                        "(gồm khối Thiếu thông tin)",
                        im,
                        table(
                            [
                                "data_year",
                                "rate_type_label",
                                "category_label",
                                "display_deaths",
                                "display_births",
                                "display_rate",
                                "display_ratio",
                                "display_share",
                            ],
                            [],
                            [("data_year", True), ("rate_type_label", True)],
                        ),
                        12,
                        60,
                    ),
                ],
                [{"md": "STORY:uc3", "w": 12, "h": 46}],
            ],
        },
        {
            "slug": "m6-4-country",
            "title": "M6 · 4. Bối cảnh quốc tế: Việt Nam, Mỹ và thế giới (UC4)",
            "filters": [
                {
                    "id": "series",
                    "name": "Chuỗi số liệu",
                    "ds": ct,
                    "column": "series_label",
                    "default": "Tỷ lệ sinh non (%) — WHO",
                }
            ],
            "rows": [
                head(
                    "## Việt Nam và Mỹ ở đâu so với thế giới?\n"
                    "*Persona: chuyên viên y tế công cộng. Chọn **chuỗi số liệu** (chỉ số — nguồn) "
                    "ở bộ lọc bên trái. Ước tính mô hình của WHO / UNICEF / World Bank; mỗi chuỗi "
                    "đọc riêng, không so trực tiếp với số NCHS.*"
                ),
                [
                    c(
                        "Diễn biến theo năm: Việt Nam, Mỹ và toàn cầu (chuỗi đã chọn)",
                        ct,
                        line(
                            "data_year",
                            [metric("MAX(value)", "Giá trị")],
                            ["area_display"],
                            where(
                                "highlight IN ('Việt Nam', 'Mỹ', 'Toàn cầu')",
                                "area_type <> 'income_group'",
                            ),
                            "Năm",
                            "Giá trị theo định nghĩa chuỗi",
                            ",.2f",
                            show_value=False,
                        ),
                        7,
                        f=("series",),
                    ),
                    c(
                        "Năm mới nhất của chuỗi: giá trị và hạng trong các quốc gia",
                        ct,
                        table(
                            [
                                "area_display",
                                "data_year",
                                "display_value",
                                "display_rank",
                                "unit_label",
                            ],
                            where(
                                "highlight IN ('Việt Nam', 'Mỹ', 'Toàn cầu')",
                                "is_latest_year",
                                "area_type <> 'income_group'",
                            ),
                            [("area_display", True)],
                        ),
                        5,
                        f=("series",),
                    ),
                ],
                [
                    c(
                        "20 quốc gia có giá trị cao nhất, năm mới nhất của chuỗi",
                        ct,
                        hbar(
                            "area_display",
                            metric("MAX(value)", "Giá trị"),
                            where("area_type = 'country'", "is_latest_year", "rank_desc <= 20"),
                            "Quốc gia",
                            "Giá trị theo định nghĩa chuỗi",
                            20,
                            ",.2f",
                        ),
                        6,
                        70,
                        f=("series",),
                    ),
                    c(
                        "Độ phủ dữ liệu của từng chuỗi (số quốc gia, năm đầu–cuối, "
                        "so sánh WHO–UNICEF)",
                        cc,
                        table(
                            [
                                "series_label",
                                "area_type_label",
                                "n_country_iso3",
                                "first_year",
                                "last_year",
                                "n_comparable_country_years",
                                "mean_absolute_difference",
                            ],
                            where("in_trend"),
                            [("series_label", True), ("area_type_label", True)],
                        ),
                        6,
                        70,
                    ),
                ],
                [{"md": "STORY:uc4", "w": 12, "h": 56}],
            ],
        },
        {
            "slug": "m6-5-quality",
            "title": "M6 · 5. Chất lượng dữ liệu, dữ liệu thiếu và TPEHG (UC5)",
            "rows": [
                head(
                    "## Dữ liệu thiếu và imputed ở đâu, có làm lệch so sánh không? TPEHG phủ "
                    "đến đâu?\n*Persona: chuyên viên chất lượng dữ liệu. Lịch sử batch, không "
                    "phải realtime.*"
                ),
                tiles(
                    [
                        (
                            "TPEHG: bản ghi có tín hiệu đầy đủ",
                            tp,
                            big_number(
                                metric("MAX(numerator)", "Bản ghi"),
                                where("metric = 'recordings'"),
                                ",d",
                                "trên 300 bản ghi PhysioNet TPEHG (38 sinh non / 262 đủ tháng)",
                            ),
                            4,
                        ),
                        (
                            "TPEHG: điểm mẫu quan sát (%)",
                            tp,
                            big_number(
                                metric("MAX(pct)", "% điểm mẫu"),
                                where("metric = 'sample_points'"),
                                ",.2f",
                                "1.268.880 / 127.870.812 điểm mẫu kỳ vọng",
                            ),
                            4,
                        ),
                        (
                            "Thiếu tuổi thai 2024 (%)",
                            a,
                            big_number(
                                metric("MAX(missing_pct)", "% thiếu"),
                                where(main, "outcome = 'ptb'", y24),
                                ",.3f",
                                "Ca không biết tuổi thai, Mỹ 2024",
                            ),
                            4,
                        ),
                    ]
                ),
                [
                    c(
                        "Thiếu tuổi thai tăng vọt năm 2024; thiếu cân nặng ổn định",
                        a,
                        line(
                            "data_year",
                            [metric("MAX(missing_pct)", "% thiếu outcome")],
                            ["outcome_label"],
                            where(main),
                            "Năm",
                            "% thiếu",
                            ",.3f",
                        ),
                        6,
                    ),
                    c(
                        "Ca 'không rõ' có PTB khác ca có dữ liệu: thiếu thông tin không ngẫu nhiên "
                        "(PTB, sinh đơn, chọn năm ở bảng)",
                        fc,
                        table(
                            [
                                "data_year",
                                "factor_label",
                                "group",
                                "display_births",
                                "display_rate",
                                "display_valid_pool",
                            ],
                            where("group_kind = 'missing'", "outcome = 'ptb'", y24),
                            [("factor_label", True), ("group", True)],
                        ),
                        6,
                    ),
                ],
                [
                    c(
                        "Độ đầy đủ trên Gold (cohort us_all, %)",
                        dq,
                        pivot(
                            ["metric_id"],
                            ["data_year"],
                            metric("MAX(metric_value)", "Giá trị"),
                            where("metric_family = 'analytical_completeness'", main),
                            ",.3f",
                        ),
                        12,
                        70,
                    ),
                ],
                [
                    c(
                        "Lịch sử chất lượng Silver theo run (mỗi dòng một quan sát)",
                        dq,
                        table(
                            [
                                "data_year",
                                "metric_id",
                                "scope_id",
                                "stage",
                                "run_id",
                                "measured_at",
                                "display_numerator",
                                "display_denominator",
                                "display_value",
                                "status",
                                "is_suppressed",
                            ],
                            where("metric_family = 'upstream_pipeline'"),
                            [("data_year", True), ("metric_id", True)],
                        ),
                        12,
                        70,
                    ),
                ],
                [{"md": "STORY:uc5", "w": 12, "h": 52}],
            ],
        },
    ]


def layout(rows: list[list[dict]], ids: dict[str, int], title: str, texts: dict[str, str]) -> dict:
    pos: dict[str, Any] = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": title}},
    }
    for i, row in enumerate(rows):
        rid = f"ROW-{i}"
        pos["GRID_ID"]["children"].append(rid)
        pos[rid] = {
            "type": "ROW",
            "id": rid,
            "children": [],
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for j, item in enumerate(row):
            parents = ["ROOT_ID", "GRID_ID", rid]
            if "md" in item:
                cid = f"MARKDOWN-{i}-{j}"
                code = item["md"]
                if code.startswith("STORY:"):
                    code = texts[code.split(":", 1)[1]]
                pos[cid] = {
                    "type": "MARKDOWN",
                    "id": cid,
                    "children": [],
                    "parents": parents,
                    "meta": {"width": item["w"], "height": item["h"], "code": code},
                }
            else:
                cid = f"CHART-{i}-{j}"
                pos[cid] = {
                    "type": "CHART",
                    "id": cid,
                    "children": [],
                    "parents": parents,
                    "meta": {
                        "width": item["w"],
                        "height": item["h"],
                        "chartId": ids[item["name"]],
                        "sliceName": item["name"],
                    },
                }
            pos[rid]["children"].append(cid)
    return pos


def select_filter(spec: dict, excluded: list[int]) -> dict:
    """Single-select native filter on one column of one dataset, with a default value."""
    col, default = spec["column"], [spec["default"]]
    return {
        "id": f"NATIVE_FILTER-m6-{spec['id']}",
        "name": spec["name"],
        "filterType": "filter_select",
        "type": "NATIVE_FILTER",
        "targets": [{"datasetId": spec["ds"], "column": {"name": col}}],
        "controlValues": {
            "multiSelect": False,
            "enableEmptyFilter": True,
            "defaultToFirstItem": False,
            "searchAllOptions": False,
            "inverseSelection": False,
        },
        "defaultDataMask": {
            "filterState": {"value": default},
            "extraFormData": {"filters": [{"col": col, "op": "IN", "val": default}]},
        },
        "cascadeParentIds": [],
        "scope": {"rootPath": ["ROOT_ID"], "excluded": excluded},
        "description": f"{spec['name']} (chọn một giá trị; không cộng các giá trị)",
    }


def main() -> int:
    api = Api()
    db_id = ensure_database(api)
    ds = ensure_datasets(api, db_id)
    print(f"database {db_id}; datasets {ds}")
    with trino.dbapi.connect(host="trino", port=8080, user="superset", catalog="lakehouse") as c:
        texts = story(c.cursor())

    existing = {d["slug"]: d["id"] for d in api.list("dashboard") if d.get("slug")}
    for spec in charts_spec(ds):
        if spec["slug"] in existing:  # replace: charts first, then the dashboard
            old = existing[spec["slug"]]
            for ch in api.call("GET", f"dashboard/{old}/charts")["result"]:
                api.call("DELETE", f"chart/{ch['id']}")
            api.call("DELETE", f"dashboard/{old}")
        dash = api.call(
            "POST",
            "dashboard/",
            json={"dashboard_title": spec["title"], "slug": spec["slug"], "published": True},
        )["id"]
        ids: dict[str, int] = {}
        charts = [i for r in spec["rows"] for i in r if "md" not in i]
        for item in charts:
            params = dict(item["params"], datasource=f"{item['ds']}__table")
            ids[item["name"]] = api.call(
                "POST",
                "chart/",
                json={
                    "slice_name": item["name"],
                    "viz_type": params["viz_type"],
                    "datasource_id": item["ds"],
                    "datasource_type": "table",
                    "params": json.dumps(params, ensure_ascii=False),
                    "dashboards": [dash],
                },
            )["id"]
        meta: dict[str, Any] = {
            "color_scheme": "supersetColors",
            "label_colors": LABEL_COLORS,
            "refresh_frequency": 0,
            "cross_filters_enabled": False,
            "expanded_slices": {},
            "timed_refresh_immune_slices": [],
            "native_filter_configuration": [
                select_filter(f, [ids[i["name"]] for i in charts if f["id"] not in i["f"]])
                for f in spec.get("filters", [])
            ],
        }
        api.call(
            "PUT",
            f"dashboard/{dash}",
            json={
                "position_json": json.dumps(
                    layout(spec["rows"], ids, spec["title"], texts), ensure_ascii=False
                ),
                "json_metadata": json.dumps(meta, ensure_ascii=False),
            },
        )
        print(f"dashboard {spec['slug']} (id {dash}): {len(ids)} charts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
