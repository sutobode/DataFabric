{#- Hide small counts in published outputs (CLAUDE.md section 6).
    Returns NULL when the count is below var('small_cell_threshold') (default 10).
    Pair it with a flag column, e.g.
      {{ suppress_small_cell('n_preterm') }} AS n_preterm,
      n_preterm < {{ var('small_cell_threshold') }} AS n_preterm_suppressed -#}
{% macro suppress_small_cell(column) -%}
    CASE WHEN {{ column }} < {{ var('small_cell_threshold', 10) }} THEN NULL ELSE {{ column }} END
{%- endmacro %}
