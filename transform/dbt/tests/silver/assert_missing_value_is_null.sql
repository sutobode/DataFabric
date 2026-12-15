{#- Contract 3.2: a value column is NULL whenever its *_status says it is missing
    (not_in_layout, not_reported, not_applicable, unknown, invalid). Checked for every
    <col> / <col>_status pair of maternal_factor and birth_event, for the years built.
    Regression test for the not_reported leak found by Member 3 (contract 0.3.0).
    One scan per table (a UNION of one query per column exhausted the 1 GB Trino heap,
    2026-12-15): a failing row names the table and year; find the column with
    count_if(<col>_status = 'not_reported' AND <col> IS NOT NULL). -#}
-- Column list is read from the warehouse at run time; at lint time it is empty, so the
-- rendered SQL cannot be indented or cased like the real one.
-- noqa: disable=LT02,CP02
{%- set missing = "('not_in_layout', 'not_reported', 'not_applicable', 'unknown', 'invalid')" -%}
{%- for model_name in ['maternal_factor', 'birth_event'] %}
    {%- set pairs = status_column_pairs(ref(model_name)) %}
    SELECT
        '{{ model_name }}' AS model_name,
        data_year,
        count_if(
            {%- for value_col, status_col in pairs %}
                ({{ status_col }} IN {{ missing }} AND {{ value_col }} IS NOT NULL)
                {%- if not loop.last %} OR{% endif %}
            {%- else %}
                FALSE
            {%- endfor %}
        ) AS n_rows
    FROM {{ ref(model_name) }}
    WHERE data_year IN ({{ var('data_years') | join(', ') }})
    GROUP BY data_year
    HAVING
        count_if(
            {%- for value_col, status_col in pairs %}
                ({{ status_col }} IN {{ missing }} AND {{ value_col }} IS NOT NULL)
                {%- if not loop.last %} OR{% endif %}
            {%- else %}
                FALSE
            {%- endfor %}
        ) > 0
    {%- if not loop.last %}
    UNION ALL
    {%- endif %}
{%- endfor %}
