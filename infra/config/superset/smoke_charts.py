"""Smoke test for the provisioned M6 dashboards: every chart must return data.

Charts created through the API have no saved ``query_context`` (the browser builds it when the
dashboard opens), so this script rebuilds the query of each chart from its ``params`` the same
way the front end does (metrics, grouping, adhoc SQL filters, native-filter defaults of the
dashboard) and posts it to ``/api/v1/chart/data``. It proves that the SQL runs on Trino and
returns rows; it does not judge how the chart looks.

Usage (stack running, ``docker compose --profile bi up -d superset``)::

    SUPERSET_ADMIN_PASSWORD=... python infra/config/superset/smoke_charts.py [--url http://127.0.0.1:8090]

Prints one line per chart and exits 1 when a chart fails or is empty.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import requests


def login(url: str, password: str) -> requests.Session:
    s = requests.Session()
    s.headers["Referer"] = url
    r = s.post(
        f"{url}/api/v1/security/login",
        json={"username": "admin", "password": password, "provider": "db"},
        timeout=30,
    )
    r.raise_for_status()
    s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    s.headers["X-CSRFToken"] = s.get(f"{url}/api/v1/security/csrf_token/", timeout=30).json()[
        "result"
    ]
    return s


def adhoc_where(filters: list[dict]) -> str:
    return " AND ".join(f"({f['sqlExpression']})" for f in filters if f.get("sqlExpression"))


def native_where(defaults: list[dict]) -> list[dict]:
    """Native-filter defaults as plain column filters."""
    return [{"col": d["col"], "op": "IN", "val": d["val"]} for d in defaults]


def query_for(params: dict) -> dict[str, Any]:
    """The ``queries[0]`` object the front end would send for these chart params."""
    viz = params["viz_type"]
    q: dict[str, Any] = {
        "filters": [],
        "extras": {"where": adhoc_where(params.get("adhoc_filters", [])), "having": ""},
        "row_limit": int(params.get("row_limit") or 1000),
        "orderby": [],
    }
    if viz == "table":
        q["columns"] = params["all_columns"]
        q["metrics"] = []
        q["orderby"] = [json.loads(o) for o in params.get("order_by_cols", [])]
    elif viz == "big_number_total":
        q["columns"], q["metrics"] = [], [params["metric"]]
    elif viz == "pivot_table_v2":
        q["columns"] = params["groupbyRows"] + params["groupbyColumns"]
        q["metrics"] = params["metrics"]
    else:  # echarts timeseries line / bar / scatter
        q["columns"] = [params["x_axis"], *params.get("groupby", [])]
        q["metrics"] = params["metrics"]
        sort = params.get("x_axis_sort")
        if sort and sort == q["metrics"][0].get("label"):
            q["orderby"] = [[q["metrics"][0], not params.get("x_axis_sort_asc", True)]]
    return q


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://127.0.0.1:8090")
    args = ap.parse_args()
    url = args.url.rstrip("/")
    s = login(url, os.environ["SUPERSET_ADMIN_PASSWORD"])
    bad = total = 0
    dashboards = s.get(f"{url}/api/v1/dashboard/?q=(page_size:100)", timeout=60).json()["result"]
    for d in sorted(dashboards, key=lambda x: x.get("slug") or ""):
        if not (d.get("slug") or "").startswith("m6-"):
            continue
        meta = json.loads(
            s.get(f"{url}/api/v1/dashboard/{d['id']}", timeout=60).json()["result"]["json_metadata"]
        )
        natives = meta.get("native_filter_configuration", [])
        print(f"== {d['slug']} ({len(natives)} native filter(s))")
        for ch in s.get(f"{url}/api/v1/dashboard/{d['id']}/charts", timeout=60).json()["result"]:
            full = s.get(f"{url}/api/v1/chart/{ch['id']}", timeout=60).json()["result"]
            params = json.loads(full["params"])
            q = query_for(params)
            for nf in natives:  # a default applies unless the chart is excluded from its scope
                if ch["id"] in nf["scope"]["excluded"]:
                    continue
                q["filters"] += native_where(nf["defaultDataMask"]["extraFormData"]["filters"])
            body = {
                "datasource": {"id": full["datasource_id"], "type": "table"},
                "queries": [q],
                "result_format": "json",
                "result_type": "full",
            }
            r = s.post(f"{url}/api/v1/chart/data", json=body, timeout=180)
            total += 1
            if not r.ok:
                bad += 1
                print(f" FAIL {ch['id']:3d} {full['slice_name'][:60]} :: {r.text[:300]}")
                continue
            res = r.json()["result"][0]
            n = len(res.get("data", []))
            ok = n > 0 and not res.get("error")
            bad += not ok
            first = json.dumps(res["data"][0], ensure_ascii=False)[:150] if n else ""
            print(
                f" {'OK  ' if ok else 'FAIL'} {ch['id']:3d} rows={n:<4d} {full['slice_name'][:55]}"
            )
            if os.environ.get("SMOKE_VERBOSE"):
                print(f"        {first}")
    print(f"charts checked: {total}; failed or empty: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
