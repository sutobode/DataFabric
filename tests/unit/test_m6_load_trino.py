import pandas as pd

from transform.viz import load_trino as lt


def test_display_columns_stay_text(tmp_path):
    p = tmp_path / "t.csv"
    pd.DataFrame(
        {
            "display_numerator": ["54.570", "3.638.436"],
            "display_excess": ["+3.200", ""],
            "rate_pct": [10.4, 9.0],
            "n_births": [5, 7],
            "data_year": [2024, 2024],
            "is_suppressed": [False, True],
        }
    ).to_csv(p, index=False)
    df = lt.read_serving_csv(p)
    assert list(df.display_numerator) == ["54.570", "3.638.436"]
    assert list(df.display_excess) == ["+3.200", ""]
    types = {c: lt.trino_type(c, df[c]) for c in df.columns}
    assert types == {
        "display_numerator": "varchar",
        "display_excess": "varchar",
        "rate_pct": "double",
        "n_births": "bigint",
        "data_year": "integer",
        "is_suppressed": "boolean",
    }


def test_literals_escape_and_nulls():
    assert lt.literal("Lớp 8 'x'", "varchar") == "'Lớp 8 ''x'''"
    assert lt.literal(float("nan"), "double") == "NULL"
    assert lt.literal(None, "varchar") == "NULL"
    assert lt.literal("True", "boolean") == "TRUE"
    assert lt.literal(2024.0, "integer") == "2024"
