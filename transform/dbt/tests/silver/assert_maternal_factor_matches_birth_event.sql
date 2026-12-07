{#- maternal_factor is 1-1 with birth_event (contract 4.2): per year, same row count and same
    order-independent XOR checksum of the 64-bit key hashes (no 3.7 M-key join in 512 MB). -#}
{%- set years = var('data_years') | join(', ') -%}

WITH b AS (
    SELECT
        data_year,
        count(*) AS n_rows,
        bitwise_xor_agg(from_big_endian_64(xxhash64(to_utf8(record_key)))) AS key_checksum
    FROM {{ ref('birth_event') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
),

m AS (
    SELECT
        data_year,
        count(*) AS n_rows,
        bitwise_xor_agg(from_big_endian_64(xxhash64(to_utf8(record_key)))) AS key_checksum
    FROM {{ ref('maternal_factor') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
)

SELECT
    coalesce(b.data_year, m.data_year) AS data_year,
    b.n_rows AS n_birth_event,
    m.n_rows AS n_maternal_factor
FROM b
FULL OUTER JOIN m ON b.data_year = m.data_year
WHERE
    b.n_rows IS DISTINCT FROM m.n_rows
    OR b.key_checksum IS DISTINCT FROM m.key_checksum
