WITH expected AS (
    SELECT * FROM (VALUES
        (2023, BIGINT '19947', DOUBLE '20189.999338000598', BIGINT '3605081'),
        (2024, BIGINT '19836', DOUBLE '20081.001396999796', BIGINT '3638436')
    ) AS v(data_year, observed_linked_deaths, weighted_period_death_estimate, live_birth_denominator)
), actual AS (
    SELECT data_year, observed_linked_deaths, weighted_period_death_estimate,
        live_birth_denominator, mortality_rate_per_1000
    FROM {{ ref('mart_infant_mortality_rate') }}
    WHERE rate_type = 'infant_total' AND category_code = 'all'
)
SELECT * FROM expected FULL JOIN actual USING (data_year)
WHERE expected.observed_linked_deaths IS DISTINCT FROM actual.observed_linked_deaths
   OR abs(expected.weighted_period_death_estimate - actual.weighted_period_death_estimate) > 1e-9
   OR expected.live_birth_denominator IS DISTINCT FROM actual.live_birth_denominator
   OR abs(actual.mortality_rate_per_1000
       - expected.weighted_period_death_estimate * 1000 / expected.live_birth_denominator) > 1e-12
