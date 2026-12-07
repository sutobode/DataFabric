{#- Uniqueness check for millions of VARCHAR keys within Trino's 512 MB query memory:
    groups on a 64-bit xxhash of the key instead of the key itself. A hash collision can
    only produce a false failure (then inspect with the built-in unique test on one year),
    never hide a real duplicate. -#}
{% test unique_by_hash(model, column_name) %}
SELECT
    from_big_endian_64(xxhash64(to_utf8({{ column_name }}))) AS key_hash,
    count(*) AS n_rows
FROM {{ model }}
WHERE {{ column_name }} IS NOT NULL
GROUP BY 1
HAVING count(*) > 1
{% endtest %}
