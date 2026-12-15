{#- Decoding helpers for NCHS Natality Bronze columns (docs/silver/contract.md sections 3.2, 7).

    Bronze values are untrimmed strings with the original codes; NULL means the column is not
    in that year's layout. Every value macro has a matching *_status macro that returns one of
    not_in_layout / not_reported / not_applicable / unknown / invalid / imputed / valid
    (in that order of precedence). -#}
-- Macro-only file: there is no enclosing statement, so sqlfluff's indentation rule cannot
-- see the CASE context; the rendered SQL is linted in the models.
-- noqa: disable=LT02

{% macro sql_list(values) -%}
    {%- for v in values -%}'{{ v }}'{%- if not loop.last %}, {% endif -%}{%- endfor -%}
{%- endmacro %}

{#- Integer in [lo, hi]; special codes in `unknown` and anything else -> NULL.
    With a reporting `flag`, F_* = '0' (not_reported) also gives NULL (contract 3.2, 7.3). -#}
{% macro nchs_int(col, lo, hi, unknown=[], flag=none) -%}
    CASE
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN NULL
        {%- endif %}
        {%- if unknown %}
        WHEN trim({{ col }}) IN ({{ sql_list(unknown) }}) THEN NULL
        {%- endif %}
        WHEN try_cast(trim({{ col }}) AS INTEGER) BETWEEN {{ lo }} AND {{ hi }}
            THEN try_cast(trim({{ col }}) AS INTEGER)
    END
{%- endmacro %}

{% macro nchs_int_status(col, lo, hi, unknown=[], flag=none, imputed=none) -%}
    CASE
        WHEN {{ col }} IS NULL THEN 'not_in_layout'
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN 'not_reported'
        {%- endif %}
        WHEN trim({{ col }}) = ''{% if unknown %} OR trim({{ col }}) IN ({{ sql_list(unknown) }}){% endif %}
            THEN 'unknown'
        WHEN NOT coalesce(try_cast(trim({{ col }}) AS INTEGER) BETWEEN {{ lo }} AND {{ hi }}, FALSE)
            THEN 'invalid'
        {%- if imputed %}
        WHEN {{ imputed }} THEN 'imputed'
        {%- endif %}
        ELSE 'valid'
    END
{%- endmacro %}

{#- Categorical code kept as the trimmed original code when it is in `valid`. -#}
{% macro nchs_code(col, valid, flag=none) -%}
    CASE
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN NULL
        {%- endif %}
        WHEN trim({{ col }}) IN ({{ sql_list(valid) }}) THEN trim({{ col }})
    END
{%- endmacro %}

{% macro nchs_code_status(col, valid, unknown=[], not_applicable=[], flag=none, imputed=none) -%}
    CASE
        WHEN {{ col }} IS NULL THEN 'not_in_layout'
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN 'not_reported'
        {%- endif %}
        {%- if not_applicable %}
        WHEN trim({{ col }}) IN ({{ sql_list(not_applicable) }}) THEN 'not_applicable'
        {%- endif %}
        WHEN trim({{ col }}) = ''{% if unknown %} OR trim({{ col }}) IN ({{ sql_list(unknown) }}){% endif %}
            THEN 'unknown'
        WHEN trim({{ col }}) NOT IN ({{ sql_list(valid) }}) THEN 'invalid'
        {%- if imputed %}
        WHEN {{ imputed }} THEN 'imputed'
        {%- endif %}
        ELSE 'valid'
    END
{%- endmacro %}

{#- Y/N/U/X item -> BOOLEAN. U = unknown, X = not applicable; blank with the reporting flag
    on is invalid (contract 7.1). -#}
{% macro nchs_yn(col, flag=none) -%}
    CASE
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN NULL
        {%- endif %}
        WHEN trim({{ col }}) = 'Y' THEN TRUE
        WHEN trim({{ col }}) = 'N' THEN FALSE
    END
{%- endmacro %}

{% macro nchs_yn_status(col, flag=none) -%}
    CASE
        WHEN {{ col }} IS NULL THEN 'not_in_layout'
        {%- if flag %}
        WHEN trim({{ flag }}) = '0' THEN 'not_reported'
        {%- endif %}
        WHEN trim({{ col }}) = 'X' THEN 'not_applicable'
        WHEN trim({{ col }}) = 'U' THEN 'unknown'
        WHEN trim({{ col }}) IN ('Y', 'N') THEN 'valid'
        ELSE 'invalid'
    END
{%- endmacro %}

{#- NCHS imputation flags: any non-blank value means imputed. -#}
{% macro nchs_is_imputed(col) -%}
    coalesce(trim({{ col }}), '') <> ''
{%- endmacro %}

{#- SHA-256 (varbinary) of every source column of a Bronze row, in table (layout) order.
    Technical columns (_*) and data_year are excluded. NULL (column not in layout) -> ''.
    concat_ws is applied per chunk of 50 columns to stay below Trino's argument limit. -#}
{% macro nchs_row_sha256(relation, alias) -%}
    {%- set cols = [] -%}
    {%- if execute -%}
        {%- for c in adapter.get_columns_in_relation(relation) -%}
            {%- if not c.name.startswith('_') and c.name != 'data_year' -%}
                {%- do cols.append(c.name) -%}
            {%- endif -%}
        {%- endfor -%}
    {%- else -%}
        {%- do cols.append('dob_yy') -%}
    {%- endif -%}
    sha256(to_utf8(concat_ws('|',
        {%- for chunk in cols | batch(50) %}
        concat_ws('|', {% for c in chunk %}coalesce({{ alias }}.{{ c }}, ''){% if not loop.last %}, {% endif %}{% endfor %})
        {%- if not loop.last %},{% endif %}
        {%- endfor %}
    )))
{%- endmacro %}

{#- Incremental by NCHS year: drop the partitions of var('data_years') before appending them
    again (metadata-only delete on the identity partition, idempotent re-runs). -#}
{% macro delete_data_years() -%}
    {%- if is_incremental() -%}
        DELETE FROM {{ this }} WHERE data_year IN ({{ var('data_years') | join(', ') }})
    {%- endif -%}
{%- endmacro %}

{#- Raw Bronze columns carried into Silver staging (contract 2.3). -#}
{% macro nchs_raw_columns() -%}
    {{ return([
    'dob_yy', 'dob_mm', 'dob_wk', 'octerr', 'bfacil3', 'restatus', 'f_facility', 'f_bfacil',
    'oegest_comb', 'oegest_r10', 'oegest_r3', 'combgest', 'lmpused', 'obgest_flg', 'compgst_imp',
    'dbwt', 'bwtr12', 'bwtr4', 'sex', 'imp_sex', 'dplural', 'imp_plur', 'setorder_r',
    'dmeth_rec', 'f_dmeth_rec', 'ilive',
    'mager', 'mager9', 'mage_impflg', 'mrace6', 'mhisp_r', 'f_mhisp', 'mracehisp', 'mraceimp',
    'dmar', 'mar_imp', 'f_mar_p', 'meduc', 'f_meduc', 'pay_rec', 'f_pay_rec', 'wic', 'f_wic',
    'priorlive', 'lbo_rec', 'tbo_rec', 'precare', 'f_mpcb', 'previs', 'f_tpcv',
    'm_ht_in', 'f_m_ht', 'bmi', 'bmi_r', 'pwgt_r', 'f_pwgt', 'wtgain', 'wtgain_rec', 'f_wtgain',
    'cig_0', 'cig_1', 'cig_2', 'cig_3', 'f_cigs_0', 'f_cigs_1', 'f_cigs_2', 'f_cigs_3',
    'cig_rec', 'f_tobaco',
    'rf_pdiab', 'rf_gdiab', 'rf_phype', 'rf_ghype', 'rf_ehype', 'rf_ppterm',
    'rf_inftr', 'rf_fedrg', 'rf_artec', 'rf_cesar',
    'f_rf_pdiab', 'f_rf_gdiab', 'f_rf_phyper', 'f_rf_ghyper', 'f_rf_eclamp', 'f_rf_ppb',
    'f_rf_inft', 'f_rf_inf_drg', 'f_rf_inf_art', 'f_rf_cesar',
    ]) }}
{%- endmacro %}

{#- Bronze NCHS relation, overridable with var('nchs_source_prefix') for isolated fixture tests. -#}
{% macro nchs_source_relation(kind) -%}
    {%- set prefix = var('nchs_source_prefix', '') -%}
    {%- if execute and prefix -%}
        {{ return(api.Relation.create(database=target.database, schema='silver', identifier=prefix ~ kind)) }}
    {%- else -%}
        {{ return(source('bronze', 'nchs__natality_' ~ kind)) }}
    {%- endif -%}
{%- endmacro %}

{#- Session settings for wide NCHS writes on the 1 GB Trino of the MVP (512 MB per query).
    With the defaults, the Parquet writers and the local exchange feeding them used ~270 MB on
    top of the scan and the query failed (EXCEEDED_LOCAL_MEMORY_LIMIT, 2026-12-07). One writer
    and two drivers keep stg_nchs_natality 2021 (3.69 M rows) within the limit in ~2 minutes.
    Trino's client keeps SET SESSION for the connection, so later models of the same dbt
    thread inherit them (harmless: they are only slower). -#}
{% macro trino_low_memory_session() -%}
    {{ return([
        "SET SESSION scale_writers = false",
        "SET SESSION task_scale_writers_enabled = false",
        "SET SESSION task_max_writer_count = 1",
        "SET SESSION task_concurrency = 2",
        "SET SESSION use_preferred_write_partitioning = false",
    ]) }}
{%- endmacro %}
