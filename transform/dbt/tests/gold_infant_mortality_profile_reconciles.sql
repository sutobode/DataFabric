WITH trend AS (
    SELECT data_year, population_scope, observed_linked_deaths, weighted_period_death_estimate
    FROM {{ ref('mart_infant_death_trend') }}
), profile AS (
    SELECT data_year, population_scope, profile_type,
        SUM(observed_linked_deaths) AS observed_linked_deaths,
        SUM(weighted_period_death_estimate) AS weighted_period_death_estimate
    FROM {{ ref('mart_infant_death_profile') }} GROUP BY 1, 2, 3
)
SELECT * FROM profile INNER JOIN trend USING (data_year, population_scope)
WHERE profile.observed_linked_deaths IS DISTINCT FROM trend.observed_linked_deaths
   OR abs(profile.weighted_period_death_estimate - trend.weighted_period_death_estimate) > 1e-9
