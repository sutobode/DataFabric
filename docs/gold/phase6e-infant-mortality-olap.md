# Phase 6E - Truy van OLAP mau

Chi dung candidate da validated `gold_test_infant_mortality_030_03`. Cac vi du sau phuc vu
noi bo; khong tao serving artifact hoac ap suppression.

## Trend observed va weighted

```sql
SELECT
    data_year,
    population_scope,
    observed_linked_deaths,
    weighted_period_death_estimate,
    weight_adjustment_amount,
    observed_neonatal_deaths,
    observed_postneonatal_deaths
FROM lakehouse.gold_test_infant_mortality_030_03.mart_infant_death_trend
FOR VERSION AS OF 675419856554748871
ORDER BY data_year, population_scope;
```

Khong chia territories counts cho US denominator. `weight_adjustment_amount` chi la
`SUM(RECWT)-COUNT(*)`, khong phai exact unlinked-death count.

## US infant mortality rate

```sql
SELECT
    data_year,
    observed_linked_deaths,
    weighted_period_death_estimate,
    live_birth_denominator,
    observed_linked_deaths_per_1000,
    mortality_rate_per_1000
FROM lakehouse.gold_test_infant_mortality_030_03.mart_infant_mortality_rate
FOR VERSION AS OF 748865993776871663
WHERE rate_type = 'infant_total'
  AND category_code = 'all'
ORDER BY data_year;
```

Bao cao KPI mortality dung `mortality_rate_per_1000`, khong thay bang cot diagnostic
`observed_linked_deaths_per_1000`.

## Neonatal va postneonatal components

```sql
SELECT
    data_year,
    category_code AS death_age_group,
    weighted_period_death_estimate,
    live_birth_denominator,
    mortality_rate_per_1000
FROM lakehouse.gold_test_infant_mortality_030_03.mart_infant_mortality_rate
FOR VERSION AS OF 748865993776871663
WHERE rate_type = 'death_age_group'
ORDER BY data_year, category_code;
```

Ba component dung cung total live-birth denominator. Khong cong voi row `infant_total` vi
row do da la tong.

## PTB/LBW subgroup rates

```sql
SELECT
    data_year,
    rate_type,
    category_code,
    observed_linked_deaths,
    weighted_period_death_estimate,
    live_birth_denominator,
    mortality_rate_per_1000,
    denominator_compatibility_status
FROM lakehouse.gold_test_infant_mortality_030_03.mart_infant_mortality_rate
FOR VERSION AS OF 748865993776871663
WHERE rate_type IN ('preterm_status', 'lbw_status')
ORDER BY data_year, rate_type, category_code;
```

Giu category `unknown` rieng. Khong gop vao term/not-LBW. LBW numerator hien giu ca source
imputed weights theo Silver contract; M4 phai duyet cach dien giai truoc bao cao.

## Profile raw cause codes

```sql
SELECT
    data_year,
    category_code AS cause_recode_130,
    observed_linked_deaths,
    weighted_period_death_estimate,
    weighted_share_pct
FROM lakehouse.gold_test_infant_mortality_030_03.mart_infant_death_profile
FOR VERSION AS OF 3728617678169022811
WHERE population_scope = 'US_PERIOD'
  AND profile_type = 'cause_recode_130'
  AND observed_linked_deaths >= 10
ORDER BY data_year, weighted_period_death_estimate DESC;
```

Dieu kien `>=10` chi minh hoa primary threshold, **khong tao output public-safe**: complementary
suppression va approval van chua co. `category_code` la ma, khong hien thi nhu cause label.

## Quy tac OLAP

- Luon filter mot `profile_type` truoc khi roll-up profile.
- Khong SUM observed va weighted measure voi nhau.
- Khong SUM rate giua cac nam, population scopes hoac rate types.
- Khong dung `fact_infant_death` cho dashboard/export; fact la record-level provenance product.
- Ghim snapshot trong phan tich tai lap; khong tu chon candidate co suffix lon nhat.
