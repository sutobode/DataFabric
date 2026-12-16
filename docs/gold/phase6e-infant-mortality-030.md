# Gold Phase 6E - NCHS Linked infant mortality 0.3.0

**Trang thai:** `COMPLETED_EXPLORATORY_NOT_PUBLISHED` ngay 16/12/2026. Candidate duoc
nghiem thu la `lakehouse.gold_test_infant_mortality_030_03`; khong co publication pointer,
serving view hoac export. Tat ca cot `is_safe_for_public_serving` deu `FALSE`.

## Dau vao va phuong phap

| Dau vao | Snapshot | Vai tro |
|---|---:|---|
| `silver_030.infant_outcome` | `4894865713247272759` | Tu so NCHS Linked period 2023-2024, US va PR/GU |
| `gold_test_history_2021_2024_030_01.fact_birth_outcome` | `1590019405525355981` | Mau so live births tong hop, khong join ca the |

`data_year` cua numerator la **nam tu vong**, khong phai birth cohort. File period 2023 co
tre sinh nam 2022/2023; file 2024 co tre sinh nam 2023/2024. `cohort_seqnum` va
`cohort_death_year` chi la khoa noi bo NCHS Linked, khong duoc dung de lien ket Natality.

Hai measure phai luon tach rieng:

- `observed_linked_deaths`: so record linked quan sat duoc.
- `weighted_period_death_estimate`: tong `RECWT`; day la numerator cua period rate.

Rate chi duoc tao cho `population_scope='US_PERIOD'`, cung `data_year`, theo:

```text
mortality_rate_per_1000 = 1000 * SUM(RECWT) / live births cung nam lich
```

Khong tao rate cho territories vi khong co denominator tuong thich trong package. Khong tao
cohort rate, resident-only rate hoac individual linkage. `observed_linked_deaths_per_1000`
chi la diagnostic duoc dat ten ro, khong phai weighted mortality rate.

## Models va grain

| Model | Grain | So dong | Snapshot |
|---|---|---:|---:|
| `dim_death_age_group` | Mot nhom tuoi tu vong khong chong lap | 4 | `7275063730956118793` |
| `dim_infant_cause_group` | Mot ma `UCODR130` quan sat | 120 | `6787791062033735806` |
| `fact_infant_death` | Mot linked infant-death numerator record | 40.115 | `2815705690517742655` |
| `mart_infant_death_trend` | Nam x population scope | 4 | `675419856554748871` |
| `mart_infant_death_profile` | Nam x population scope x profile type x category/status | 442 | `3728617678169022811` |
| `mart_infant_mortality_rate` | Nam x US period x rate type x category | 20 | `748865993776871663` |

Death-age dimension giu dung phan loai nguon: early neonatal 0-6 ngay, late neonatal 7-27,
postneonatal 28-364. Cause dimension chi giu ma `UCODR130`; `cause_label=NULL` va
`label_status='label_not_available_in_local_contract'`. Khong tu dat nhan hoac clinical
grouping khi chua co reference mapping da kiem chung.

Profile types la `death_age_group`, `gestational_age_category`, `birth_weight_group`,
`infant_sex`, `plurality`, `residence_status`, `cause_recode_130`. Categories chi mutually
exclusive **ben trong tung profile type**; khong cong counts giua cac profile types.

Rate mart gom:

- `infant_total`: toan bo infant deaths.
- `death_age_group`: ba component cung dung total live-birth denominator.
- `preterm_status`: preterm/term/unknown, numerator va denominator dung cung Silver/Foundation definition.
- `lbw_status`: LBW/not-LBW/unknown, bao gom source-imputed birth weight theo contract hien tai.

## Ket qua nghiem thu

- dbt: 6/6 models thanh cong, 67/67 tests pass.
- Exact Silver-to-fact reconciliation: 0 mismatch tren 40.115 record va moi cot Silver.
- Fact key/dimension/orphan/measure/public-serving checks: 0 loi.
- Profile roll-up voi trend theo moi profile type: 0 mismatch.
- US period totals:

| Nam | Observed linked | Weighted estimate | Live births | Rate / 1.000 |
|---:|---:|---:|---:|---:|
| 2023 | 19.947 | 20.189,999338 | 3.605.081 | 5,600429 |
| 2024 | 19.836 | 20.081,001397 | 3.638.436 | 5,519130 |

- Territories chi co death estimates: 170 nam 2023 va 162 nam 2024; weight bang 1.
- 156/442 profile rows co observed count duoi 10; suppression chua apply.
- Candidate snapshots truoc/sau read-only validation khong doi; 117/117 pre-existing
  Silver/Gold heads duoc bao toan.
- Evidence build: `backups/phase6e-infant-mortality-030-03/`. Evidence read-only acceptance:
  `backups/phase6e-infant-mortality-030-validation-02/acceptance.json` (gom SHA-256 cua
  implementation files). Validation 01 duoc giu nhu lan acceptance thanh cong truoc do.

## Attempts duoc giu

- `..._01`: giu 3 bang; fail schema tests do `accepted_values` quote boolean/numeric va
  floating-point sum dung exact equality.
- `..._02`: giu 5 bang; 53 tests pass, rate model fail do qualify merged column sau
  `JOIN ... USING` tren Trino.
- `..._03`: build du 6 bang va 67 tests pass; runner ban dau fail o read-only dimension
  query cung ly do `USING`. Sua chi acceptance SQL, sau do validate-existing tren dung
  snapshots dat. Khong rebuild/overwrite candidate.

Khong xoa cac attempts hoac evidence nay. Chung la bang chung fail-closed, khong phai
products duoc phep dung.

## Gioi han

- Day la period linked numerator, khong theo doi birth cohort.
- RECWT la estimate; chenh lech weighted tru observed khong duoc goi la exact unlinked count.
- Raw ICD-10/UCODR130 khong co local label mapping da kiem chung.
- Subgroup rates la descriptive; khong suy luan nguy co nhan qua.
- M4 chua duyet cohort/subgroup/imputation semantics. M6 chua duyet suppression, display,
  quyen serving hoac export. Technical acceptance khong thay cac phe duyet nay.

Truy van mau: [phase6e-infant-mortality-olap.md](phase6e-infant-mortality-olap.md).
Ban giao: [phase6e-infant-mortality-m4-m6-handoff.md](phase6e-infant-mortality-m4-m6-handoff.md).
