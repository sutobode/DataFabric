SELECT record_key
FROM {{ ref('fact_infant_death') }}
WHERE age_at_death_status = 'valid'
  AND CASE
      WHEN age_at_death_days BETWEEN 0 AND 6 THEN age_at_death_group <> 'early_neonatal'
      WHEN age_at_death_days BETWEEN 7 AND 27 THEN age_at_death_group <> 'late_neonatal'
      WHEN age_at_death_days BETWEEN 28 AND 364 THEN age_at_death_group <> 'postneonatal'
      ELSE TRUE
  END
