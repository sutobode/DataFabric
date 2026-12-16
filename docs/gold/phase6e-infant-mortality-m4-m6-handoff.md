# Phase 6E - Ban giao M4/M6

Candidate `gold_test_infant_mortality_030_03` da dat technical acceptance nhung **chua duoc
business-approve, publish hoac public-serve**.

## M4 can quyet dinh

1. Duyet period methodology: death-year numerator `SUM(RECWT)` chia live births cung nam;
   khong goi la birth-cohort rate.
2. Duyet KPI dung weighted rate; observed linked count chi la volume/provenance diagnostic.
3. Duyet ba rate families: infant total, death-age components, PTB/LBW status. Neu khong
   duyet subgroup rate thi M6 chi duoc dung `infant_total` va counts/profile noi bo.
4. Duyet xu ly `unknown` denominator/numerator; khong tu loai category nay.
5. Duyet LBW semantics: Silver `is_lbw` hien bao gom birth weight source-imputed; co the
   can them mart/version moi neu business rule yeu cau valid-only.
6. Duyet cach dien giai PTB/LBW associations; khong dung ngon ngu nhan qua hoac clinical risk.
7. Cung cap/duyet reference mapping UCODR130 neu can cause labels. Hien Gold chi co raw codes,
   khong duoc tu dat nhan.

## M6 can quyet dinh

1. Ap primary suppression nguong `<10` va complementary suppression tren serving mart moi;
   khong sua candidate. Profile hien co 156 small cells: cause 148, GA 3, plurality 3,
   residence 2.
2. Kiem tra suy nguoc qua totals, weighted estimates, shares, hai nam va cac profile types.
3. Khong dung `is_suppressed=NULL` nhu `FALSE`; day la policy chua apply.
4. Chi dung aggregate marts. Khong ket noi dashboard vao `fact_infant_death`.
5. Hien ro unit `/1.000 live births`, period year, numerator method `RECWT`, denominator va
   trang thai exploratory/unpublished.
6. Territories chi hien counts/estimates neu duoc duyet; khong hien mortality rate.
7. Raw cause codes khong phai display labels. An cause view cho den khi co mapping duoc M4
   duyet va suppression hoan tat.
8. Sau approval, tao candidate serving moi, test suppression va pin snapshot; khong ALTER,
   overwrite hay activate namespace Phase 6E hien tai.

## Products cho review noi bo

| Nhu cau | Model | Han che |
|---|---|---|
| Trend death volume | `mart_infant_death_trend` | Observed va weighted phai tach |
| US period KPI | `mart_infant_mortality_rate` | Chi US 2023-2024; 20 rows |
| Breakdown | `mart_infant_death_profile` | 156 small cells; categories theo profile type |
| Age lookup | `dim_death_age_group` | Source-defined, khong chong lap |
| Cause lookup | `dim_infant_cause_group` | Raw code, label NULL |

Snapshots va counts authoritative nam trong
`backups/phase6e-infant-mortality-030-validation-02/acceptance.json`. M4/M6 khong can va
khong duoc rebuild Silver, Foundation hoac Phase 6E de review.
