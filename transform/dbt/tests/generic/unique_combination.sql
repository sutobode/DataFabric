{#- Fails when a combination of `columns` appears more than once (small tables). -#}
{% test unique_combination(model, columns) %}
SELECT
    {{ columns | join(', ') }},
    count(*) AS n_rows
FROM {{ model }}
GROUP BY {{ columns | join(', ') }}
HAVING count(*) > 1
{% endtest %}
