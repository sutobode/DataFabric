"""Provision the M6 dashboards in Superset from code (run by the one-shot `superset-init`).

Creates (or replaces) the Trino connection, one dataset per serving table of
``gold_viz_2021_2024_r1``, the charts and 4 dashboards:

    0. Phương pháp & quy tắc hiển thị      (UC4, everyone)
    1. Tổng quan PTB/LBW                    (UC1, Program Manager)
    2. Yếu tố mẹ: tuổi và học vấn           (UC2, Public Health Analyst)
    3. Chất lượng dữ liệu                   (UC3, Data Quality Analyst)

Charts only filter and draw: every number comes pre-computed (and small cells pre-suppressed)
from transform/viz/m6_serving.py; a metric is MAX(x) over exactly one row per cell. The story
text (question -> insight -> recommendation) is read from the same tables through Trino.

Idempotent: dashboards with our slugs and their charts are deleted and recreated, so manual
edits in the UI are overwritten on the next run (change this file instead).
"""

# SQL below is built only from constants and VIZ_SCHEMA (validated as snake_case at start);
# the Trino cursor and requests kwargs are untyped third-party objects.
# ruff: noqa: S608, ANN401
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
SCHEMA = os.environ.get("VIZ_SCHEMA", "gold_viz_2021_2024_r1")
if not re.fullmatch(r"[a-z_][a-z0-9_]*", SCHEMA):
    sys.exit(f"VIZ_SCHEMA must be snake_case, got {SCHEMA!r}")
DB_NAME = "Lakehouse (Trino)"
MAIN = "us_all_exploratory_v1"
COMPARE = "us_singleton_exploratory_v1"
PTB, LBW = "Sinh non (<37 tuần, OE)", "Nhẹ cân (<2500 g)"
LABEL_COLORS = {PTB: "#2a78d1", LBW: "#e8772e"}
TABLES = [
    "viz_kpi_annual",
    "viz_kpi_trend_change",
    "viz_kpi_monthly",
    "viz_maternal_age",
    "viz_maternal_education",
    "viz_maternal_education_code",
    "viz_data_quality",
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
    "display_rate": "Tỷ lệ (%)",
    "display_ci": "CI 95% (%)",
    "display_rr": "RR (lần)",
    "display_rd": "RD (điểm %)",
    "axis_label": "Nhóm",
    "group_label": "Nhóm",
    "is_notable": "Đáng chú ý (D-09)",
    "n_years_consistent": "Số năm cùng hướng",
    "excess_cases": "Số ca vượt",
    "share_of_cases_pct": "% tổng số ca của nhóm",
    "display_excess": "Số ca vượt",
    "display_share": "% tổng số ca",
    "display_notable": "Đáng chú ý (D-09)",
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
}
FOOTNOTE = (
    "*Nguồn: CDC/NCHS Natality qua Gold release `gold_release_2021_2024_r1` (chưa publish). "
    "Số liệu mô tả, chưa hiệu chỉnh, không diễn giải nhân quả. PTB theo tuổi thai ước tính sản "
    "khoa (OE); mẫu số = ca biết tuổi thai / cân nặng. **Chỉ dùng nội bộ** "
    '(`is_safe_for_public_serving = FALSE`); ô < 10 ca hiện "< 10", ô 0 ca hiện "0 ca".*'
)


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
    p_all, p_single = head[("ptb", MAIN)], head[("ptb", COMPARE)]
    multi_births = 100 * (p_all[3] - p_single[3]) / p_all[3]
    multi_ptb = 100 * (p_all[2] - p_single[2]) / p_all[2]
    months = q(
        cur,
        f"SELECT birth_month, 100e0 * sum(numerator) / sum(denominator) FROM {t}.viz_kpi_monthly "
        f"WHERE cohort_id = '{MAIN}' AND outcome = 'ptb' GROUP BY 1 ORDER BY 2",
    )
    lo, hi = months[0], months[-1]
    notable = q(
        cur,
        f"SELECT 'Tuổi ' || group_label, outcome_label, display_rate, display_rr, display_rd "
        f"FROM {t}.viz_maternal_age WHERE cohort_id = '{COMPARE}' AND data_year = {last} "
        f"AND is_notable UNION ALL "
        f"SELECT 'Học vấn ' || group_label, outcome_label, display_rate, display_rr, display_rd "
        f"FROM {t}.viz_maternal_education WHERE cohort_id = '{COMPARE}' "
        f"AND data_year = {last} AND is_notable ORDER BY 1, 2",
    )
    burden = q(
        cur,
        f"SELECT group_label, share_of_cases_pct FROM {t}.viz_maternal_age "
        f"WHERE cohort_id = '{COMPARE}' AND data_year = {last} AND outcome = 'ptb' "
        f"AND group_kind = 'valid' ORDER BY share_of_cases_pct DESC LIMIT 1",
    )[0]
    top_excess = q(
        cur,
        f"SELECT group_label, excess_cases FROM {t}.viz_maternal_education "
        f"WHERE cohort_id = '{COMPARE}' AND data_year = {last} AND outcome = 'ptb' "
        f"AND group_kind = 'valid' ORDER BY excess_cases DESC LIMIT 1",
    )[0]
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
    rows = "\n".join(f"| {g} | {o} | {r}% | {rr} | {rd} |" for g, o, r, rr, rd in notable)
    return {
        "uc1": (
            f"### Insight → Khuyến nghị ({last})\n"
            f"1. **PTB {p_all[1]}%, LBW {head[('lbw', MAIN)][1]}%.** 2021→{last}: PTB "
            f"{chg['ptb'][0]}, *{chg['ptb'][1]}*; LBW {chg['lbw'][0]}, *{chg['lbw'][1]}*. "
            f"→ Theo dõi hằng năm; phân bổ nguồn lực theo **nhóm** thay vì theo biến động năm.\n"
            f"2. **Đa thai** chỉ {vn(multi_births, 1)}% số ca sinh nhưng chiếm "
            f"**{vn(multi_ptb, 1)}% số ca sinh non**. → Báo cáo PTB kèm số của sinh đơn "
            f"({p_single[1]}%); so sánh nhóm trên cohort sinh đơn.\n"
            f"3. **Theo mùa** (gộp các năm): PTB cao nhất tháng {hi[0]} ({vn(hi[1])}%), thấp "
            f"nhất tháng {lo[0]} ({vn(lo[1])}%), biên độ {vn(hi[1] - lo[1])} điểm %. → So kỳ "
            f"báo cáo với **cùng tháng năm trước**, không so tháng liền kề.\n\n{FOOTNOTE}"
        ),
        "uc2": (
            f"### Insight → Khuyến nghị (sinh đơn, {last})\n"
            f"Nhóm **chênh lệch đáng chú ý** (D-09: \\|RD\\| ≥ 1 điểm %, RR ≥ 1,25, cùng hướng "
            f"và CI không chứa 0 cả 4 năm):\n\n"
            f"| Nhóm | Chỉ số | Tỷ lệ | RR | RD (điểm %) |\n|---|---|---:|---:|---:|\n{rows}\n\n"
            f"- **Tỷ lệ cao ≠ nhiều ca:** nhiều ca sinh non nhất ở mẹ **{burden[0]}** tuổi "
            f"({vn(burden[1], 1)}% số ca PTB) vì nhóm này đông nhất. → Kế hoạch xét cả nhóm "
            f"nguy cơ (tỷ lệ) lẫn gánh nặng (số ca).\n"
            f"- Nhóm **{top_excess[0]}** có khoảng **{vn(top_excess[1], 0)} ca sinh non vượt** "
            f"so với khi có tỷ lệ bằng nhóm cử nhân. → Dùng học vấn làm chỉ báo kinh tế–xã hội "
            f"trong giám sát; kiểm định sau hiệu chỉnh do M5 thực hiện.\n"
            f'- Gold chỉ có **tuổi và học vấn** (D-11); khối "Thiếu thông tin" không xếp hạng '
            f"và không tính RR (D-03).\n\n{FOOTNOTE}"
        ),
        "uc3": (
            f"### Insight → Khuyến nghị\n"
            f"- Thiếu tuổi thai: {vn(miss['ptb'][0], 3)}% ({last - 3}) → "
            f"**{vn(miss['ptb'][1], 3)}%** ({last}); thiếu cân nặng: {vn(miss['lbw'][0], 3)}% → "
            f"{vn(miss['lbw'][1], 3)}%. → Hỏi M2 nguyên nhân; tỷ lệ tuyệt đối nhỏ, KPI vẫn dùng "
            f"mẫu số = ca biết outcome.\n"
            f"- Ca **không rõ học vấn** có PTB cao hơn ca có dữ liệu (thiếu không ngẫu nhiên). → "
            f"Không bỏ ca thiếu khi so sánh; hiển thị khối riêng.\n"
            f"- {n_hidden} quan sát DQ có số đếm < 10 được che.\n\n"
            f"*Đây là **lịch sử batch**, không phải monitor realtime. `measured_at` là thời điểm "
            f"đo, không phải ngày sinh. Không cộng giữa run, flag hay biến; số bản ghi có flag "
            f"không phải số bản ghi cần xoá; status `pass` đơn lẻ không chứng nhận cả pipeline.*"
        ),
    }


METHOD = """# Phương pháp & quy tắc hiển thị
**Dữ liệu:** CDC/NCHS Natality 2021–2024 (~14,7 triệu ca sinh) → Gold release
`gold_release_2021_2024_r1` (4 aggregate marts, chưa publish) → tầng serving M6
`gold_viz_2021_2024_r1` (`transform/viz/m6_serving.py`) → Superset. Dashboard **không tự tính**:
tỷ lệ, CI, RR/RD và che ô nhỏ đều tính sẵn, có test.

| KPI | Tử số | Mẫu số | Hiển thị |
|---|---|---|---|
| Sinh non (PTB) | ca < 37 tuần (OE) | ca biết tuổi thai | %, 2 chữ số; CI Wilson 95% |
| Nhẹ cân (LBW) | ca < 2.500 g | ca biết cân nặng | %, 2 chữ số; CI Wilson 95% |
| RR / RD | so với nhóm tham chiếu chọn trước | | RR 2 chữ số, RD 1 chữ số (điểm %) |

**Cohort** (chồng lấn, **không cộng**): `us_all` = mọi ca sinh tại Mỹ (KPI chính, khớp số CDC);
`us_singleton` = chỉ sinh đơn (so sánh nhóm); `us_resident` = chỉ cư dân (kiểm tra độ nhạy).

**Nhóm:** tuổi mẹ 6 nhóm (<20 gồm ≤12; 40+ gồm ≥50; tham chiếu 25–29); học vấn 4 nhóm
(tham chiếu "Cử nhân trở lên") và 8 mã nguồn. Khối **"Thiếu thông tin"** để riêng: không xếp
hạng, không RR.

**Che ô nhỏ (D-08):** ô có số ca sinh, PTB, không-PTB, LBW hoặc không-LBW từ 1–9 bị che toàn bộ
và hiện **"< 10"**; trong mỗi tập ô cộng ra tổng, nếu chỉ 1 ô bị che thì che thêm ô nhỏ nhất.
Ô **0 ca** (structural zero) hiện "0 ca", không phải ô bị che.

**Chênh lệch đáng chú ý (D-09):** \\|RD\\| ≥ 1 điểm % và RR ≥ 1,25 (hoặc ≤ 0,80), cùng hướng, CI
không chứa 0 cả 4 năm. Xu hướng: CI không chứa 0 và (\\|Δ\\| ≥ 0,1 điểm % hoặc ≥ 2% tương đối).

**Giới hạn:** số liệu mô tả, chưa hiệu chỉnh, **không nhân quả**; chỉ có tuổi và học vấn (D-11);
2025 giữ riêng cho M5. **Trạng thái:** chỉ dùng nội bộ (`is_safe_for_public_serving = FALSE`)
tới khi M3 publish release.

**Tài liệu:** `docs/analytics/m4-decisions.md`, `docs/viz/m6-report.md`. Nguồn: CDC/NCHS.
"""


# ---------------------------------------------------------------------------- dashboards
def charts_spec(ds: dict[str, int]) -> list[dict]:
    """Every dashboard as rows of (chart or markdown, width)."""
    ptb = where("outcome = 'ptb'")
    main, comp = f"cohort_id = '{MAIN}'", f"cohort_id = '{COMPARE}'"
    a, tc, mo = ds["viz_kpi_annual"], ds["viz_kpi_trend_change"], ds["viz_kpi_monthly"]
    ag, ed = ds["viz_maternal_age"], ds["viz_maternal_education"]
    ec, dq = ds["viz_maternal_education_code"], ds["viz_data_quality"]
    rr = metric("MAX(rr)", "RR so với tham chiếu (lần)")
    excess = metric("MAX(excess_cases)", "Số ca vượt")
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

    def c(name: str, ds_id: int, params: dict, w: int, h: int = 50, year: bool = False) -> dict:
        return {"name": name, "ds": ds_id, "params": params, "w": w, "h": h, "year": year}

    return [
        {
            "slug": "m6-0-method",
            "title": "M6 · 0. Phương pháp & quy tắc hiển thị",
            "rows": [[{"md": METHOD, "w": 12, "h": 110}]],
        },
        {
            "slug": "m6-1-overview",
            "title": "M6 · 1. Tổng quan sinh non / nhẹ cân (UC1)",
            "rows": [
                [
                    {
                        "md": "## PTB/LBW đang ở mức nào, có thay đổi theo năm, theo tháng?\n"
                        "*Persona: quản lý chương trình. Cohort: mọi ca sinh tại Mỹ (khớp số "
                        "CDC). Chỉ dùng nội bộ.*",
                        "w": 12,
                        "h": 14,
                    }
                ],
                [
                    c(
                        "PTB 2024 (%)",
                        a,
                        big_number(
                            RATE,
                            where(main, "outcome = 'ptb'", "data_year = 2024"),
                            ",.2f",
                            "Sinh non < 37 tuần, US 2024",
                        ),
                        4,
                        30,
                    ),
                    c(
                        "LBW 2024 (%)",
                        a,
                        big_number(
                            RATE,
                            where(main, "outcome = 'lbw'", "data_year = 2024"),
                            ",.2f",
                            "Nhẹ cân < 2500 g, US 2024",
                        ),
                        4,
                        30,
                    ),
                    c(
                        "Số ca sinh 2024",
                        a,
                        big_number(
                            metric("MAX(n_births)", "Số ca sinh"),
                            where(main, "outcome = 'ptb'", "data_year = 2024"),
                            ",d",
                            "Ca sinh sống, US 2024",
                        ),
                        4,
                        30,
                    ),
                ],
                [
                    c(
                        "PTB và LBW đi ngang 2021–2024: thay đổi < 0,1 điểm % (CI 95% ở bảng bên)",
                        a,
                        line("data_year", [RATE], ["outcome_label"], where(main), "Năm", "%"),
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
                        "Đa thai chiếm 18,5% ca sinh non: bỏ đa thai, PTB còn 8,75%",
                        a,
                        line("data_year", [RATE], ["cohort_label"], ptb, "Năm", "PTB, %"),
                        6,
                    ),
                    c(
                        "Thay đổi 2021→2024 theo cohort (D-09)",
                        tc,
                        table(
                            ["outcome_label", "cohort_label", "display_change", "direction"],
                            [],
                            [("outcome_label", False), ("cohort_label", True)],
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
                [{"md": "STORY:uc1", "w": 12, "h": 40}],
            ],
        },
        {
            "slug": "m6-2-maternal",
            "title": "M6 · 2. Yếu tố mẹ: tuổi và học vấn (UC2)",
            "year_filter_ds": ag,
            "rows": [
                [
                    {
                        "md": "## Nhóm mẹ nào có PTB/LBW cao hơn, cao hơn bao nhiêu, gánh nặng ở "
                        "đâu?\n*Persona: chuyên viên y tế công cộng. Cohort: **sinh đơn** (D-01). "
                        "Chọn năm ở bộ lọc bên trái. Tham chiếu: 25–29 tuổi; Cử nhân trở lên.*",
                        "w": 12,
                        "h": 16,
                    }
                ],
                [
                    c(
                        "PTB/LBW theo tuổi mẹ: thấp nhất ở 25–34 tuổi, cao ở hai đầu",
                        ag,
                        bar(
                            "axis_label",
                            [RATE],
                            ["outcome_label"],
                            where(comp, valid),
                            "Nhóm tuổi",
                            "%",
                        ),
                        6,
                        year=True,
                    ),
                    c(
                        "Hình chữ J: mẹ ≥ 40 tuổi sinh non gấp 1,57 lần, mẹ < 20 tuổi nhẹ cân gấp "
                        "1,56 lần nhóm 25–29 (RR, thang log)",
                        ag,
                        dots(
                            "axis_label", [rr], ["outcome_label"], where(comp, valid), "Nhóm tuổi"
                        ),
                        6,
                        year=True,
                    ),
                ],
                [
                    c(
                        "Học vấn càng thấp, PTB/LBW càng cao (dưới THPT 10,20% vs 6,98%)",
                        ed,
                        bar(
                            "axis_label",
                            [RATE],
                            ["outcome_label"],
                            where(comp, valid),
                            "Học vấn",
                            "%",
                        ),
                        6,
                        year=True,
                    ),
                    c(
                        "Gánh nặng: ~60.000 ca sinh non vượt so với mức nhóm cử nhân",
                        ed,
                        bar(
                            "axis_label",
                            [excess],
                            ["outcome_label"],
                            where(comp, valid),
                            "Học vấn",
                            "Số ca",
                            ",.0f",
                        ),
                        6,
                        year=True,
                    ),
                ],
                [
                    c(
                        "Chênh lệch theo tuổi ổn định cả 4 năm (RR PTB)",
                        ag,
                        line(
                            "data_year",
                            [rr],
                            ["group_label"],
                            where(comp, valid, "outcome = 'ptb'"),
                            "Năm",
                            "RR (lần, thang log)",
                            show_value=False,
                        )
                        | {"logAxis": True, "y_axis_bounds": [0.5, 2]},
                        6,
                    ),
                    c(
                        "Chênh lệch theo học vấn ổn định cả 4 năm (RR PTB)",
                        ed,
                        line(
                            "data_year",
                            [rr],
                            ["group_label"],
                            where(comp, valid, "outcome = 'ptb'"),
                            "Năm",
                            "RR (lần, thang log)",
                            show_value=False,
                        )
                        | {"logAxis": True, "y_axis_bounds": [0.5, 2]},
                        6,
                    ),
                ],
                [
                    c(
                        "Chi tiết nhóm tuổi (gồm khối Thiếu thông tin)",
                        ag,
                        table(
                            detail, where(comp), [("outcome_label", False), ("axis_label", True)]
                        ),
                        12,
                        60,
                        year=True,
                    ),
                ],
                [
                    c(
                        "Chi tiết học vấn 4 nhóm (gồm khối Thiếu thông tin)",
                        ed,
                        table(
                            detail, where(comp), [("outcome_label", False), ("axis_label", True)]
                        ),
                        12,
                        60,
                        year=True,
                    ),
                ],
                [
                    c(
                        "Học vấn theo 8 mã nguồn (không đơn điệu ở mã 1–2)",
                        ec,
                        table(
                            detail, where(comp), [("outcome_label", False), ("axis_label", True)]
                        ),
                        12,
                        60,
                        year=True,
                    ),
                ],
                [{"md": "STORY:uc2", "w": 12, "h": 56}],
            ],
        },
        {
            "slug": "m6-3-quality",
            "title": "M6 · 3. Chất lượng dữ liệu (UC3)",
            "rows": [
                [
                    {
                        "md": "## Dữ liệu thiếu và imputed ở đâu, có làm lệch so sánh không?\n"
                        "*Persona: chuyên viên chất lượng dữ liệu. Lịch sử batch, không phải "
                        "realtime.*",
                        "w": 12,
                        "h": 14,
                    }
                ],
                [
                    c(
                        "Thiếu tuổi thai tăng vọt năm 2024 (0,077% → 0,127%)",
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
                        "Khối Thiếu thông tin học vấn: tỷ lệ so với nhóm có dữ liệu",
                        ed,
                        table(
                            [
                                "data_year",
                                "axis_label",
                                "outcome_label",
                                "display_births",
                                "display_rate",
                                "display_ci",
                            ],
                            where(main, "group_kind = 'missing'"),
                            [("outcome_label", False), ("data_year", True)],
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
                [{"md": "STORY:uc3", "w": 12, "h": 34}],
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


def year_filter(ds_id: int, excluded: list[int]) -> dict:
    return {
        "id": "NATIVE_FILTER-m6-year",
        "name": "Năm",
        "filterType": "filter_select",
        "type": "NATIVE_FILTER",
        "targets": [{"datasetId": ds_id, "column": {"name": "data_year"}}],
        "controlValues": {
            "multiSelect": False,
            "enableEmptyFilter": True,
            "defaultToFirstItem": False,
            "searchAllOptions": False,
            "inverseSelection": False,
        },
        "defaultDataMask": {
            "filterState": {"value": [2024]},
            "extraFormData": {"filters": [{"col": "data_year", "op": "IN", "val": [2024]}]},
        },
        "cascadeParentIds": [],
        "scope": {"rootPath": ["ROOT_ID"], "excluded": excluded},
        "description": "Năm dữ liệu (một năm; không cộng các năm)",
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
        for row in spec["rows"]:
            for item in row:
                if "md" in item:
                    continue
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
            "native_filter_configuration": [],
        }
        if "year_filter_ds" in spec:
            not_yearly = [
                ids[i["name"]] for r in spec["rows"] for i in r if "md" not in i and not i["year"]
            ]
            meta["native_filter_configuration"] = [year_filter(spec["year_filter_ds"], not_yearly)]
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
