# Danh mục Bronze (sinh tự động)

> Sinh tự động từ metadata trong lakehouse ngày 04/12/2026 07:19 UTC bởi `ingestion/bronze_catalog.py`. **Không sửa tay**: sửa chú thích trong code nạp rồi sinh lại (lệnh ở đầu file script). Mô tả chi tiết từng nguồn, bảng mã, điều khoản: `docs/sources/<nguồn>.md`. Mô tả bảng/cột giữ nguyên tiếng Anh như trong lakehouse.

Schema `bronze`: **18 bảng**, **1.821 cột**, 0 cột chưa có mô tả.

## Tổng quan

| Bảng | Số dòng | Số cột | Partition | Mô tả |
|---|---:|---:|---|---|
| [`_dq_results`](#dq_results) | 810 | 10 | — | Bronze data-quality results, one row per check per load. Docs: docs/runbook/operations.md |
| [`_ingestion_log`](#ingestion_log) | 141 | 14 | — | One row per load of a Bronze table: file, checksum, row counts, status. Docs: docs/runbook/operations.md |
| [`nchs__linked_den_territories`](#nchs__linked_den_territories) | 41.550 | 264 | `data_year` | CDC NCHS Linked Birth/Infant Death public-use file, Territories (Puerto Rico, Guam), denominator: all births of the year (birth certificate data). Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md |
| [`nchs__linked_den_us`](#nchs__linked_den_us) | 7.243.517 | 254 | `data_year` | CDC NCHS Linked Birth/Infant Death public-use file, United States (50 states + DC), denominator: all births of the year (birth certificate data). Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md |
| [`nchs__linked_num_territories`](#nchs__linked_num_territories) | 332 | 290 | `data_year` | CDC NCHS Linked Birth/Infant Death public-use file, Territories (Puerto Rico, Guam), numerator: infant deaths of the year linked to their birth certificate. Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md |
| [`nchs__linked_num_us`](#nchs__linked_num_us) | 39.783 | 272 | `data_year` | CDC NCHS Linked Birth/Infant Death public-use file, United States (50 states + DC), numerator: infant deaths of the year linked to their birth certificate. Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md |
| [`nchs__natality_territories`](#nchs__natality_territories) | 137.428 | 255 | `data_year` | CDC NCHS Natality public-use file, US territories (PR, VI, GU, AS, MP). One row = one birth record; fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_natality.md |
| [`nchs__natality_us`](#nchs__natality_us) | 21.829.290 | 255 | `data_year` | CDC NCHS Natality public-use file, United States (50 states + DC). One row = one birth record; fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_natality.md |
| [`physionet__tpehg_records`](#physionet__tpehg_records) | 300 | 27 | `_source_version` | PhysioNet TPEHG 1.0.1: one row per EHG recording (WFDB header + clinical comments). Signals stay in raw-files (.dat). Docs: docs/sources/physionet_tpehg.md |
| [`physionet__tpehg_signals`](#physionet__tpehg_signals) | 3.600 | 16 | `_source_version` | PhysioNet TPEHG 1.0.1: one row per signal (channel/filter) of a recording, WFDB header tokens. Docs: docs/sources/physionet_tpehg.md |
| [`stream__tpehg_signal`](#stream__tpehg_signal) | 37.009 | 12 | `event_date` | PhysioNet TPEHG EHG signals replayed through Kafka (signal-replayer). One row = one Kafka message = 1 second of all 12 signals (raw ADC integers in the JSON). Docs: docs/sources/stream_tpehg_signal.md |
| [`unicef__nutrition_observations`](#unicef__nutrition_observations) | 13.146 | 52 | `_source_version` | UNICEF SDMX NUTRITION dataflow, low birth weight indicators, raw CSV (labels=both). One row = one observation (area x indicator x disaggregation x year). Docs: docs/sources/unicef.md |
| [`who_gho__countries`](#who_gho__countries) | 468 | 11 | `_source_version` | WHO GHO COUNTRY dimension: ISO3 code, name, WHO region. Docs: docs/sources/who_gho.md |
| [`who_gho__indicators`](#who_gho__indicators) | 6.190 | 8 | `_source_version` | WHO GHO indicator catalog (code, name). Docs: docs/sources/who_gho.md |
| [`who_gho__observations`](#who_gho__observations) | 14.368 | 30 | `_source_version` | WHO GHO observations for LBW_PREVALENCE, PRETERMBIRTH_RATE, PRETERMBIRTH_NUMBER. One row = one observation (indicator x location x year x dimensions) of one extraction. Docs: docs/sources/who_gho.md |
| [`worldbank__countries`](#worldbank__countries) | 296 | 23 | `_source_version` | World Bank country list incl. aggregates (region = 'Aggregates'). Docs: docs/sources/worldbank.md |
| [`worldbank__indicators`](#worldbank__indicators) | 22 | 13 | `_source_version` | World Bank metadata of the loaded WDI indicators (definition, source organization). Docs: docs/sources/worldbank.md |
| [`worldbank__wdi_observations`](#worldbank__wdi_observations) | 386.232 | 15 | `_source_version` | World Bank WDI observations for the indicators in worldbank_wdi_indicators.yaml. One row = one (indicator, country/aggregate, year) of one extraction; value NULL = no data. Docs: docs/sources/worldbank.md |

<a id="dq_results"></a>

## `bronze._dq_results`

Bronze data-quality results, one row per check per load. Docs: docs/runbook/operations.md

- Số dòng: **810** · Số cột: 10 · Partition: không

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `batch_id` | varchar | Load id checked (joins to _ingestion_log.batch_id) |
| 2 | `table_name` | varchar | Bronze table checked |
| 3 | `source_version` | varchar | Partition (_source_version) checked |
| 4 | `check_name` | varchar | Check id, e.g. row_count_matches_user_guide |
| 5 | `severity` | varchar | error = stops the DAG; warning = reported only |
| 6 | `success` | boolean | true = check passed |
| 7 | `observed` | varchar | Observed value |
| 8 | `expected` | varchar | Expected value (from the source documentation) |
| 9 | `engine` | varchar | Who ran the check: gx (GX Core on Trino) or python |
| 10 | `checked_at` | timestamp(6) with time zone | Check time (UTC) |

</details>

<a id="ingestion_log"></a>

## `bronze._ingestion_log`

One row per load of a Bronze table: file, checksum, row counts, status. Docs: docs/runbook/operations.md

- Số dòng: **141** · Số cột: 14 · Partition: không

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `batch_id` | varchar | Load id; joins to _batch_id of the Bronze table and to _dq_results |
| 2 | `source` | varchar | Source system: nchs, who_gho, unicef, worldbank, physionet |
| 3 | `table_name` | varchar | Bronze table written by this load |
| 4 | `source_version` | varchar | Release/file name or extraction date (= _source_version) |
| 5 | `source_file` | varchar | Original file in raw-files (s3://raw-files/...) or Kafka topic |
| 6 | `sha256` | varchar | SHA-256 of the original file (empty for API/stream loads) |
| 7 | `file_size` | bigint | Size of the original file in bytes |
| 8 | `rows_in_source` | bigint | Rows counted in the source file/response |
| 9 | `rows_loaded` | bigint | Rows written to the Bronze table |
| 10 | `status` | varchar | loaded = written; see _dq_results for the validation outcome |
| 11 | `message` | varchar | Free-text note (warnings, skipped steps) |
| 12 | `run_id` | varchar | Airflow run id that performed the load |
| 13 | `started_at` | timestamp(6) with time zone | Load start (UTC) |
| 14 | `finished_at` | timestamp(6) with time zone | Load end (UTC) |

</details>

<a id="nchs__linked_den_territories"></a>

## `bronze.nchs__linked_den_territories`

CDC NCHS Linked Birth/Infant Death public-use file, Territories (Puerto Rico, Guam), denominator: all births of the year (birth certificate data). Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md

- Số dòng: **41.550** · Số cột: 264 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `VS2023LINK.Public.PSDENPUB_add_Seq_for2023Cohort_r2026_02_18` (21.026), `VS2024LINK.Public.PSDemPUB_R2026_01_27` (20.524)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `laterec` | varchar | Late Record Flag 0, blank Not late record \| positions 8-8 |
| 2 | `dob_yy` | varchar | Birth Year 2023-2024 Birth year \| positions 9-12 |
| 3 | `dob_mm` | varchar | Birth Month 01 January \| positions 13-14 |
| 4 | `dob_tt` | varchar | Time of Birth 126 0000-2359 Time of Birth \| positions 19-22 |
| 5 | `dob_wk` | varchar | Birth Day of Week 1 Sunday \| positions 23-23 |
| 6 | `ostate` | varchar | Occurrence Postal State (territories only, guide ADDENDUM) \| positions 24-25 |
| 7 | `ocntyfips` | varchar | Occurrence FIPS County 000-nnn County of Occurrence (territories only, guide ADDENDUM) \| positions 28-30 |
| 8 | `ocntypop` | varchar | Occurrence County Population 0 County of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 31-31 |
| 9 | `bfacil` | varchar | Birth Place (Revised) 33 1 Hospital \| positions 32-32 |
| 10 | `f_bfacil` | varchar | Reporting Flag for Birth Place See footnote \| positions 33-33 |
| 11 | `bfacil3` | varchar | Facility Recode 1 In Hospital \| positions 50-50 |
| 12 | `mageimp` | varchar | Mother's Age Imputed Blank Age not imputed \| positions 73-73 |
| 13 | `magerep` | varchar | Reported Age of Mother Used Flag Blank Reported age not used \| positions 74-74 |
| 14 | `mager` | varchar | Mother's Age Recode 41 12 10 - 12 years, 13 13 years, 14 14 years, 15 15 years, 16 16 years, \| positions 75-76 |
| 15 | `mager14` | varchar | Mother's Age Recode 14 01 Under 15 Years \| positions 77-78 |
| 16 | `mager9` | varchar | Mother's Age Recode 9 1 Under 15 years \| positions 79-79 |
| 17 | `mbcntry` | varchar | Mother's Birth Country AA-ZZ See Geographic Documentation (territories only, guide ADDENDUM) \| positions 80-81 |
| 18 | `mbstate_rec` | varchar | Mother's Nativity 1 Born in the U.S. (50 US States) \| positions 84-84 |
| 19 | `mrcntry` | varchar | Mother's Residence Country AA-ZZ See Geographic Documentation (territories only, guide ADDENDUM) \| positions 85-86 |
| 20 | `mrstatepstl` | varchar | Mother's Residence Postal State (territories only, guide ADDENDUM) \| positions 89-90 |
| 21 | `mrcntyfips` | varchar | Mother's FIPS County 000-998 See Geographic Tables (territories only, guide ADDENDUM) \| positions 91-93 |
| 22 | `rcnty_pop` | varchar | Population of Residence County 0 County of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 99-99 |
| 23 | `rcity_pop` | varchar | Population of Residence City 0 City of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 100-100 |
| 24 | `rectype` | varchar | Record Type 1 RESIDENT: State and county of occurrence and residence (territories only, guide ADDENDUM) \| positions 103-103 |
| 25 | `restatus` | varchar | Residence Status \| positions 104-104 |
| 26 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 |
| 27 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 |
| 28 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 |
| 29 | `mraceimp` | varchar | Mother's Race Imputed Blank Mother's race not imputed \| positions 111-111 |
| 30 | `mhispx` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 112-112 |
| 31 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 115-115 |
| 32 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin See footnote \| positions 116-116 |
| 33 | `mracehisp` | varchar | Mother's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 117-117 |
| 34 | `mar_p` | varchar | Paternity Acknowledged 123 Y Yes \| positions 119-119 |
| 35 | `dmar` | varchar | Marital Status \| positions 120-120 |
| 36 | `mar_imp` | varchar | Mother's Marital Status Imputed Blank Marital Status not imputed \| positions 121-121 |
| 37 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged See footnote \| positions 123-123 |
| 38 | `meduc` | varchar | Mother's Education 1 8th grade or less \| positions 124-124 |
| 39 | `f_meduc` | varchar | Reporting Flag for Education of Mother See footnote \| positions 126-126 |
| 40 | `fagerpt_flg` | varchar | Father's Reported Age Used Blank Father's reported age not used \| positions 142-142 |
| 41 | `fagecomb` | varchar | Father's Combined Age (Revised) 09-98 Father's combined age in years \| positions 147-148 |
| 42 | `fage11` | varchar | Father's Age Recode 11 01 Under 15 years \| positions 149-150 |
| 43 | `frace31` | varchar | Father's Race Recode 31 01 White (only) [only one race reported] \| positions 151-152 |
| 44 | `frace6` | varchar | Father's Race Recode 6 1 White (only) \| positions 153-153 |
| 45 | `frace15` | varchar | Father's Race Recode 15 01 White (only) \| positions 154-155 |
| 46 | `fhispx` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 159-159 |
| 47 | `fhisp_r` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 160-160 |
| 48 | `f_fhisp` | varchar | Reporting Flag for Father's Origin See footnote \| positions 161-161 |
| 49 | `fracehisp` | varchar | Father's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 162-162 |
| 50 | `feduc` | varchar | Father's Education 165 1 8th grade or less \| positions 163-163 |
| 51 | `f_feduc` | varchar | Reporting Flag for Education of Father See footnote \| positions 165-165 |
| 52 | `priorlive` | varchar | Prior Births Now Living 00-30 Number of children still living from previous live births \| positions 171-172 |
| 53 | `priordead` | varchar | Prior Births Now Dead 00-30 Number of children dead from previous live births \| positions 173-174 |
| 54 | `priorterm` | varchar | Prior Terminations/Fetal Death 0-30 Number of terminations/fetal deaths \| positions 175-176 |
| 55 | `lbo_rec` | varchar | Live Birth Order Recode 1-7 Live birth order \| positions 179-179 |
| 56 | `tpo_rec` | varchar | Total Pregnancy Order Recode 1-7 Total pregnancy order \| positions 182-182 |
| 57 | `illb_r` | varchar | Interval of Last Live Birth Recode 000-003 Plural delivery \| positions 198-200 |
| 58 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 00 Zero to 3 months (plural delivery) \| positions 201-202 |
| 59 | `iloo_r` | varchar | Interval Since Last Other Outcome Recode 000-003 Plural delivery \| positions 206-208 |
| 60 | `iloo_r11` | varchar | Interval Since Last Other Outcome Recode 11 00 Zero to 3 months (plural delivery) \| positions 209-210 |
| 61 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode 000-003 Plural delivery \| positions 214-216 |
| 62 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 00 Zero to 3 months (plural delivery) \| positions 217-218 |
| 63 | `precare` | varchar | Month Prenatal Care 226 00 No prenatal care \| positions 224-225 |
| 64 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began See footnote \| positions 226-226 |
| 65 | `precare5` | varchar | Month Prenatal Care Began Recode 1 1st to 3rd month \| positions 227-227 |
| 66 | `previs` | varchar | Number of Prenatal Visits (Revised) 00-98 Number of prenatal visits \| positions 238-239 |
| 67 | `previs_rec` | varchar | Number of Prenatal Visits Recode 01 No visits \| positions 242-243 |
| 68 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits See footnote \| positions 244-244 |
| 69 | `wic` | varchar | WIC 252 Y Yes \| positions 251-251 |
| 70 | `f_wic` | varchar | Reporting Flag for WIC 0 Non-Reporting \| positions 252-252 |
| 71 | `cig_0` | varchar | Cigarettes Before Pregnancy 00-97 Number of cigarettes daily \| positions 253-254 |
| 72 | `cig_1` | varchar | Cigarettes 1st Trimester 266 00-97 Number of cigarettes daily \| positions 255-256 |
| 73 | `cig_2` | varchar | Cigarettes 2nd Trimester 267 00-97 Number of cigarettes daily \| positions 257-258 |
| 74 | `cig_3` | varchar | Cigarettes 3rd Trimester 268 00-97 Number of cigarettes daily \| positions 259-260 |
| 75 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode 0 Nonsmoker \| positions 261-261 |
| 76 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode 0 Nonsmoker \| positions 262-262 |
| 77 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode 0 Nonsmoker \| positions 263-263 |
| 78 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode 0 Nonsmoker \| positions 264-264 |
| 79 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy See footnote \| positions 265-265 |
| 80 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester See footnote \| positions 266-266 |
| 81 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester See footnote \| positions 267-267 |
| 82 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester See footnote \| positions 268-268 |
| 83 | `cig_rec` | varchar | Cigarette Recode (Revised) 270 Y Yes \| positions 269-269 |
| 84 | `f_tobaco` | varchar | Reporting Flag for Tobacco use See footnote \| positions 270-270 |
| 85 | `mhtr` | varchar | Mother's Height in Inches 282 30-78 Height in inches \| positions 280-281 |
| 86 | `f_m_ht` | varchar | Reporting Flag for Mother's Height See footnote \| positions 282-282 |
| 87 | `bmi` | varchar | BMI 282 13.0-69.9 Body Mass Index \| positions 283-286 |
| 88 | `bmi_r` | varchar | Body Mass Index Recode 282 1 Underweight <18.5 \| positions 287-287 |
| 89 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode 075-375 Weight in pounds \| positions 292-294 |
| 90 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight See footnote \| positions 295-295 |
| 91 | `dwgt_r` | varchar | Delivery Weight Recode 303 100-400 Weight in pounds \| positions 299-301 |
| 92 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight See footnote \| positions 303-303 |
| 93 | `wtgain` | varchar | Weight Gain 307 00-97 Weight gain in pounds \| positions 304-305 |
| 94 | `wtgain_rec` | varchar | Weight Gain Recode 307 1 Less than 11 pounds \| positions 306-306 |
| 95 | `f_wtgain` | varchar | Reporting Flag for Weight Gain See footnote \| positions 307-307 |
| 96 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes 319 Y Yes \| positions 313-313 |
| 97 | `rf_gdiab` | varchar | Gestational Diabetes 320 N No \| positions 314-314 |
| 98 | `rf_phype` | varchar | Pre-pregnancy Hypertension 321 U Unknown or not stated \| positions 315-315 |
| 99 | `rf_ghype` | varchar | Gestational Hypertension 322 \| positions 316-316 |
| 100 | `rf_ehype` | varchar | Hypertension Eclampsia 323 \| positions 317-317 |
| 101 | `rf_ppb` | varchar | Previous Preterm Birth 324 \| positions 318-318 |
| 102 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes See footnote \| positions 319-319 |
| 103 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 |
| 104 | `f_rf_phype` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 |
| 105 | `f_rf_ghype` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 |
| 106 | `f_rf_ehype` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 |
| 107 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 |
| 108 | `rf_inft` | varchar | Infertility Treatment 328 Y Yes \| positions 325-325 |
| 109 | `rf_drg` | varchar | Fertility Enhancing Drugs 329 Y Yes \| positions 326-326 |
| 110 | `rf_art` | varchar | Asst. Reproductive Technology Y Yes \| positions 327-327 |
| 111 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment See footnote \| positions 328-328 |
| 112 | `f_rf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs See footnote \| positions 329-329 |
| 113 | `f_rf_art` | varchar | Reporting Flag for Reproductive Technology See footnote \| positions 330-330 |
| 114 | `rf_cesar` | varchar | Previous Cesareans 335 Y Yes \| positions 331-331 |
| 115 | `rf_cesarn` | varchar | Number of Previous Cesareans 00 None \| positions 332-333 |
| 116 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean See footnote \| positions 335-335 |
| 117 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans See footnote \| positions 336-336 |
| 118 | `no_risks` | varchar | No Risk Factors Checked 126 1 True \| positions 337-337 |
| 119 | `ip_gon` | varchar | Gonorrhea 348 Y Yes \| positions 343-343 |
| 120 | `ip_syph` | varchar | Syphilis 349 N No \| positions 344-344 |
| 121 | `ip_chlam` | varchar | Chlamydia 350 U Unknown or not stated \| positions 345-345 |
| 122 | `ip_hepb` | varchar | Hepatitis B 351 \| positions 346-346 |
| 123 | `ip_hepc` | varchar | Hepatitis C 352 \| positions 347-347 |
| 124 | `f_ip_gon` | varchar | Reporting Flag for Gonorrhea See footnote \| positions 348-348 |
| 125 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 |
| 126 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 |
| 127 | `f_ip_hepb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 |
| 128 | `f_ip_hepc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 |
| 129 | `no_infec` | varchar | No Infections Checked 126 1 True \| positions 353-353 |
| 130 | `ob_succ` | varchar | Successful External Cephalic Version Y Yes \| positions 360-360 |
| 131 | `ob_fail` | varchar | Failed External Cephalic Version Y Yes \| positions 361-361 |
| 132 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version See footnote \| positions 363-363 |
| 133 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version See footnote \| positions 364-364 |
| 134 | `co_seqnum` | varchar | Cohort Sequence Number xxx,xxx- xxx,xxx \| positions 365-371 |
| 135 | `co_yod` | varchar | Cohort Year of Death 20XX \| positions 372-375 |
| 136 | `ld_indl` | varchar | Induction of Labor 389 Y Yes \| positions 383-383 |
| 137 | `ld_augm` | varchar | Augmentation of Labor 390 N No \| positions 384-384 |
| 138 | `ld_ster` | varchar | Steroids 391 U Unknown or not stated \| positions 385-385 |
| 139 | `ld_antb` | varchar | Antibiotics 392 \| positions 386-386 |
| 140 | `ld_chor` | varchar | Chorioamnionitis 393 \| positions 387-387 |
| 141 | `ld_anes` | varchar | Anesthesia 394 \| positions 388-388 |
| 142 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor See footnote \| positions 389-389 |
| 143 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 |
| 144 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 |
| 145 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 |
| 146 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 |
| 147 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 |
| 148 | `no_lbrdlv` | varchar | No Characteristics of Labor Checked 1 True \| positions 395-395 |
| 149 | `me_pres` | varchar | Fetal Presentation 404 1 Cephalic \| positions 401-401 |
| 150 | `me_rout` | varchar | Final Route & Method of Delivery 1 Spontaneous \| positions 402-402 |
| 151 | `me_trial` | varchar | Trial of Labor Attempted 406 Y Yes \| positions 403-403 |
| 152 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation See footnote \| positions 404-404 |
| 153 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery See footnote \| positions 405-405 |
| 154 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted See footnote \| positions 406-406 |
| 155 | `rdmeth_rec` | varchar | Delivery Method Recode 409 1 Vaginal (excludes vaginal after previous C-section) \| positions 407-407 |
| 156 | `dmeth_rec` | varchar | Delivery Method Recode Combined 1 Vaginal \| positions 408-408 |
| 157 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode See footnote \| positions 409-409 |
| 158 | `mm_mtr` | varchar | Maternal Transfusion 421 Y Yes \| positions 415-415 |
| 159 | `mm_plac` | varchar | Perineal Laceration 422 N No \| positions 416-416 |
| 160 | `mm_rupt` | varchar | Ruptured Uterus 423 U Unknown or not stated \| positions 417-417 |
| 161 | `mm_uhyst` | varchar | Unplanned Hysterectomy 424 \| positions 418-418 |
| 162 | `mm_aicu` | varchar | Admit to Intensive Care 425 \| positions 419-419 |
| 163 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion See footnote \| positions 421-421 |
| 164 | `f_mm_plac` | varchar | PLAC Reporting Flag for Perineal Laceration \| positions 422-422 |
| 165 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 |
| 166 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 |
| 167 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 |
| 168 | `no_mmorb` | varchar | No Maternal Morbidity Checked 1 True \| positions 427-427 |
| 169 | `attend` | varchar | Attendant 1 Doctor of Medicine (MD) \| positions 433-433 |
| 170 | `mtran` | varchar | Mother Transferred 126 Y Yes \| positions 434-434 |
| 171 | `pay` | varchar | Payment Source 437 1 Medicaid \| positions 435-435 |
| 172 | `pay_rec` | varchar | Payment Recode 438 1 Medicaid \| positions 436-436 |
| 173 | `f_pay` | varchar | Reporting Flag for Source of Payment See footnote \| positions 437-437 |
| 174 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode See footnote \| positions 438-438 |
| 175 | `apgar5` | varchar | Five Minute APGAR Score 447 00-10 A score of 0-10 \| positions 444-445 |
| 176 | `apgar5r` | varchar | Five Minute APGAR Recode 1 A score of 0-3 \| positions 446-446 |
| 177 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR See footnote \| positions 447-447 |
| 178 | `apgar10` | varchar | Ten Minute APGAR Score 00-10 A score of 0-10 \| positions 448-449 |
| 179 | `apgar10r` | varchar | Ten Minute APGAR Recode 1 A score of 0-3 \| positions 450-450 |
| 180 | `f_apgar10` | varchar | Reporting Flag for Ten minute APGAR Score See footnote \| positions 451-451 |
| 181 | `dplural` | varchar | Plurality Recode 1 Single \| positions 454-454 |
| 182 | `imp_plur` | varchar | Plurality Imputed Blank Plurality is imputed \| positions 456-456 |
| 183 | `setorder_r` | varchar | Set Order Recode 126 1 1st , 2 2nd, 3 3rd, 4 4th, 5 5th to 16th \| positions 459-459 |
| 184 | `sex` | varchar | Sex of Infant M Male \| positions 475-475 |
| 185 | `imp_sex` | varchar | Imputed Sex Blank Infant Sex not Imputed \| positions 476-476 |
| 186 | `dlmp_mm` | varchar | Last Normal Menses Month 01 January \| positions 477-478 |
| 187 | `dlmp_yy` | varchar | Last Normal Menses Year nnnn Year of last normal menses \| positions 481-484 |
| 188 | `combgst_imp` | varchar | Combined Gestation Imputed Blank Combined Gestation is not imputed \| positions 488-488 |
| 189 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag Blank Clinical Estimate is not used \| positions 489-489 |
| 190 | `combgest` | varchar | Combined Gestation - Detail in Weeks 17-47 17th through 47th week of Gestation \| positions 490-491 |
| 191 | `gestrec10` | varchar | Combined Gestation Recode 10 01 Under 20 weeks \| positions 492-493 |
| 192 | `gestrec3` | varchar | Combined Gestation Recode 3 1 Under 37 weeks \| positions 494-494 |
| 193 | `lmpused` | varchar | Computed (LMP) Gestation Used Flag Blank LMP not used for gestation \| positions 498-498 |
| 194 | `oegest_comb` | varchar | Obstetric Estimate Edited 17-47 Weeks of gestation \| positions 499-500 |
| 195 | `oegest_r10` | varchar | Obstetric Estimate Recode10 01 Under 20 weeks \| positions 501-502 |
| 196 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 1 Under 37 weeks \| positions 503-503 |
| 197 | `bwtr14` | varchar | Birth Weight Recode 14 01 227 - 499 grams \| positions 509-510 |
| 198 | `bwtr4` | varchar | Birth Weight Recode 4 1 227 - 1499 grams \| positions 511-511 |
| 199 | `brthwgt` | varchar | Imputed Birth Weight 0227-8165 Number of grams \| positions 512-515 |
| 200 | `bwtimp` | varchar | Birth Weight Imputed Flag Blank Birth Weight is not imputed \| positions 516-516 |
| 201 | `ab_aven1` | varchar | Assisted Ventilation 524 Y Yes \| positions 517-517 |
| 202 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs 525 N No \| positions 518-518 |
| 203 | `ab_nicu` | varchar | Admission to NICU 526 U Unknown or not stated \| positions 519-519 |
| 204 | `ab_surf` | varchar | Surfactant 527 \| positions 520-520 |
| 205 | `ab_anti` | varchar | Antibiotics 528 \| positions 521-521 |
| 206 | `ab_seiz` | varchar | Seizures 529 \| positions 522-522 |
| 207 | `f_ab_aven1` | varchar | Reporting Flag for Assisted Ventilation See footnote \| positions 524-524 |
| 208 | `f_ab_aven6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 |
| 209 | `f_ab_nicu` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 |
| 210 | `f_ab_surf` | varchar | Reporting Flag for Surfactant \| positions 527-527 |
| 211 | `f_ab_anti` | varchar | Reporting Flag for Antibiotics \| positions 528-528 |
| 212 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 |
| 213 | `no_abnorm` | varchar | No Abnormal Conditions Checked 1 True \| positions 531-531 |
| 214 | `ca_anen` | varchar | Anencephaly 543 Y Yes \| positions 537-537 |
| 215 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida 544 N No \| positions 538-538 |
| 216 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease 545 U Unknown or not stated \| positions 539-539 |
| 217 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia 546 \| positions 540-540 |
| 218 | `ca_omph` | varchar | Omphalocele 547 \| positions 541-541 |
| 219 | `ca_gast` | varchar | Gastroschisis 548 \| positions 542-542 |
| 220 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly See footnote \| positions 543-543 |
| 221 | `f_ca_mnsb` | varchar | Flag for Meningomyelocele/Spina Bifida \| positions 544-544 |
| 222 | `f_ca_cchd` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 |
| 223 | `f_ca_cdh` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 |
| 224 | `f_ca_omph` | varchar | Reporting Flag for Omphalocele \| positions 547-547 |
| 225 | `f_ca_gast` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 |
| 226 | `ca_limb` | varchar | Limb Reduction Defect 555 Y Yes \| positions 549-549 |
| 227 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate 556 N No \| positions 550-550 |
| 228 | `ca_clpal` | varchar | Cleft Palate alone 557 U Unknown or not stated \| positions 551-551 |
| 229 | `ca_down` | varchar | Down Syndrome 558 C Confirmed \| positions 552-552 |
| 230 | `ca_disor` | varchar | Suspected Chromosomal Disorder C Confirmed \| positions 553-553 |
| 231 | `ca_hypo` | varchar | Hypospadias 560 Y Yes, anomaly reported \| positions 554-554 |
| 232 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect See footnote \| positions 555-555 |
| 233 | `f_ca_cleft` | varchar | Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 |
| 234 | `f_ca_clpal` | varchar | Reporting Flag for Cleft Plate Alone \| positions 557-557 |
| 235 | `f_ca_down` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 |
| 236 | `f_ca_disor` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 |
| 237 | `f_ca_hypo` | varchar | Reporting Flag for Hypospadias \| positions 560-560 |
| 238 | `no_congen` | varchar | No Congenital Anomalies Checked 1 True \| positions 561-561 |
| 239 | `itran` | varchar | Infant Transferred 126 Y Yes \| positions 567-567 |
| 240 | `ilive` | varchar | Infant Living at Time of Report Y Yes \| positions 568-568 |
| 241 | `bfed` | varchar | Infant Being Breastfed 570 Y Yes \| positions 569-569 |
| 242 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge See footnote \| positions 570-570 |
| 243 | `ubfacil` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Place of birth; name and position from the 17PE16CO linked User Guide \| positions 1330-1330 |
| 244 | `urf_diab` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diabetes; name and position from the 17PE16CO linked User Guide \| positions 1331-1331 |
| 245 | `urf_chype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Chronic Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1332-1332 |
| 246 | `urf_phype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Prepregnancy Associated Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1333-1333 |
| 247 | `urf_ehype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Eclampsia; name and position from the 17PE16CO linked User Guide \| positions 1334-1334 |
| 248 | `ume_forc` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Forceps; name and position from the 17PE16CO linked User Guide \| positions 1335-1335 |
| 249 | `ume_vacu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Vacuum; name and position from the 17PE16CO linked User Guide \| positions 1336-1336 |
| 250 | `uob_indu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Induction of Labor; name and position from the 17PE16CO linked User Guide \| positions 1337-1337 |
| 251 | `uld_bree` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Breech; name and position from the 17PE16CO linked User Guide \| positions 1338-1338 |
| 252 | `uca_anen` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Anencephaly; name and position from the 17PE16CO linked User Guide \| positions 1340-1340 |
| 253 | `uca_spina` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Spina Bifida / Meningocele; name and position from the 17PE16CO linked User Guide \| positions 1341-1341 |
| 254 | `uca_omph` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Omphalocele / Gastroschisis; name and position from the 17PE16CO linked User Guide \| positions 1342-1342 |
| 255 | `uca_clip` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Cleft Lip / Palate; name and position from the 17PE16CO linked User Guide \| positions 1343-1343 |
| 256 | `uca_hern` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diaphragmatic Hernia; name and position from the 17PE16CO linked User Guide \| positions 1344-1344 |
| 257 | `uca_down` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Down Syndrome; name and position from the 17PE16CO linked User Guide \| positions 1345-1345 |
| 258 | `flgnd` | varchar | Match Status 1 Record in both files \| positions 1346-1346 |
| 259 | `_source` | varchar | Source system identifier |
| 260 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 261 | `_source_version` | varchar | Source release/extraction version (partition) |
| 262 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 263 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 264 | `data_year` | integer | Year of the file: birth year (den), death year (num) |

</details>

<a id="nchs__linked_den_us"></a>

## `bronze.nchs__linked_den_us`

CDC NCHS Linked Birth/Infant Death public-use file, United States (50 states + DC), denominator: all births of the year (birth certificate data). Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md

- Số dòng: **7.243.517** · Số cột: 254 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `VS2023LINK.Public.USDENPUB_add_Seq_for2023Cohort_r2026_01_14` (3.605.081), `VS2024LINK.Public.USDENPUB_r2026_01_08` (3.638.436)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `laterec` | varchar | Late Record Flag 0, blank Not late record \| positions 8-8 |
| 2 | `dob_yy` | varchar | Birth Year 2023-2024 Birth year \| positions 9-12 |
| 3 | `dob_mm` | varchar | Birth Month 01 January \| positions 13-14 |
| 4 | `dob_tt` | varchar | Time of Birth 126 0000-2359 Time of Birth \| positions 19-22 |
| 5 | `dob_wk` | varchar | Birth Day of Week 1 Sunday \| positions 23-23 |
| 6 | `bfacil` | varchar | Birth Place (Revised) 33 1 Hospital \| positions 32-32 |
| 7 | `f_bfacil` | varchar | Reporting Flag for Birth Place See footnote \| positions 33-33 |
| 8 | `bfacil3` | varchar | Facility Recode 1 In Hospital \| positions 50-50 |
| 9 | `mageimp` | varchar | Mother's Age Imputed Blank Age not imputed \| positions 73-73 |
| 10 | `magerep` | varchar | Reported Age of Mother Used Flag Blank Reported age not used \| positions 74-74 |
| 11 | `mager` | varchar | Mother's Age Recode 41 12 10 - 12 years, 13 13 years, 14 14 years, 15 15 years, 16 16 years, \| positions 75-76 |
| 12 | `mager14` | varchar | Mother's Age Recode 14 01 Under 15 Years \| positions 77-78 |
| 13 | `mager9` | varchar | Mother's Age Recode 9 1 Under 15 years \| positions 79-79 |
| 14 | `mbstate_rec` | varchar | Mother's Nativity 1 Born in the U.S. (50 US States) \| positions 84-84 |
| 15 | `restatus` | varchar | Residence Status \| positions 104-104 |
| 16 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 |
| 17 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 |
| 18 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 |
| 19 | `mraceimp` | varchar | Mother's Race Imputed Blank Mother's race not imputed \| positions 111-111 |
| 20 | `mhispx` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 112-112 |
| 21 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 115-115 |
| 22 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin See footnote \| positions 116-116 |
| 23 | `mracehisp` | varchar | Mother's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 117-117 |
| 24 | `mar_p` | varchar | Paternity Acknowledged 123 Y Yes \| positions 119-119 |
| 25 | `dmar` | varchar | Marital Status \| positions 120-120 |
| 26 | `mar_imp` | varchar | Mother's Marital Status Imputed Blank Marital Status not imputed \| positions 121-121 |
| 27 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged See footnote \| positions 123-123 |
| 28 | `meduc` | varchar | Mother's Education 1 8th grade or less \| positions 124-124 |
| 29 | `f_meduc` | varchar | Reporting Flag for Education of Mother See footnote \| positions 126-126 |
| 30 | `fagerpt_flg` | varchar | Father's Reported Age Used Blank Father's reported age not used \| positions 142-142 |
| 31 | `fagecomb` | varchar | Father's Combined Age (Revised) 09-98 Father's combined age in years \| positions 147-148 |
| 32 | `fage11` | varchar | Father's Age Recode 11 01 Under 15 years \| positions 149-150 |
| 33 | `frace31` | varchar | Father's Race Recode 31 01 White (only) [only one race reported] \| positions 151-152 |
| 34 | `frace6` | varchar | Father's Race Recode 6 1 White (only) \| positions 153-153 |
| 35 | `frace15` | varchar | Father's Race Recode 15 01 White (only) \| positions 154-155 |
| 36 | `fhispx` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 159-159 |
| 37 | `fhisp_r` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 160-160 |
| 38 | `f_fhisp` | varchar | Reporting Flag for Father's Origin See footnote \| positions 161-161 |
| 39 | `fracehisp` | varchar | Father's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 162-162 |
| 40 | `feduc` | varchar | Father's Education 165 1 8th grade or less \| positions 163-163 |
| 41 | `f_feduc` | varchar | Reporting Flag for Education of Father See footnote \| positions 165-165 |
| 42 | `priorlive` | varchar | Prior Births Now Living 00-30 Number of children still living from previous live births \| positions 171-172 |
| 43 | `priordead` | varchar | Prior Births Now Dead 00-30 Number of children dead from previous live births \| positions 173-174 |
| 44 | `priorterm` | varchar | Prior Terminations/Fetal Death 0-30 Number of terminations/fetal deaths \| positions 175-176 |
| 45 | `lbo_rec` | varchar | Live Birth Order Recode 1-7 Live birth order \| positions 179-179 |
| 46 | `tpo_rec` | varchar | Total Pregnancy Order Recode 1-7 Total pregnancy order \| positions 182-182 |
| 47 | `illb_r` | varchar | Interval of Last Live Birth Recode 000-003 Plural delivery \| positions 198-200 |
| 48 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 00 Zero to 3 months (plural delivery) \| positions 201-202 |
| 49 | `iloo_r` | varchar | Interval Since Last Other Outcome Recode 000-003 Plural delivery \| positions 206-208 |
| 50 | `iloo_r11` | varchar | Interval Since Last Other Outcome Recode 11 00 Zero to 3 months (plural delivery) \| positions 209-210 |
| 51 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode 000-003 Plural delivery \| positions 214-216 |
| 52 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 00 Zero to 3 months (plural delivery) \| positions 217-218 |
| 53 | `precare` | varchar | Month Prenatal Care 226 00 No prenatal care \| positions 224-225 |
| 54 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began See footnote \| positions 226-226 |
| 55 | `precare5` | varchar | Month Prenatal Care Began Recode 1 1st to 3rd month \| positions 227-227 |
| 56 | `previs` | varchar | Number of Prenatal Visits (Revised) 00-98 Number of prenatal visits \| positions 238-239 |
| 57 | `previs_rec` | varchar | Number of Prenatal Visits Recode 01 No visits \| positions 242-243 |
| 58 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits See footnote \| positions 244-244 |
| 59 | `wic` | varchar | WIC 252 Y Yes \| positions 251-251 |
| 60 | `f_wic` | varchar | Reporting Flag for WIC 0 Non-Reporting \| positions 252-252 |
| 61 | `cig_0` | varchar | Cigarettes Before Pregnancy 00-97 Number of cigarettes daily \| positions 253-254 |
| 62 | `cig_1` | varchar | Cigarettes 1st Trimester 266 00-97 Number of cigarettes daily \| positions 255-256 |
| 63 | `cig_2` | varchar | Cigarettes 2nd Trimester 267 00-97 Number of cigarettes daily \| positions 257-258 |
| 64 | `cig_3` | varchar | Cigarettes 3rd Trimester 268 00-97 Number of cigarettes daily \| positions 259-260 |
| 65 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode 0 Nonsmoker \| positions 261-261 |
| 66 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode 0 Nonsmoker \| positions 262-262 |
| 67 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode 0 Nonsmoker \| positions 263-263 |
| 68 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode 0 Nonsmoker \| positions 264-264 |
| 69 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy See footnote \| positions 265-265 |
| 70 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester See footnote \| positions 266-266 |
| 71 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester See footnote \| positions 267-267 |
| 72 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester See footnote \| positions 268-268 |
| 73 | `cig_rec` | varchar | Cigarette Recode (Revised) 270 Y Yes \| positions 269-269 |
| 74 | `f_tobaco` | varchar | Reporting Flag for Tobacco use See footnote \| positions 270-270 |
| 75 | `mhtr` | varchar | Mother's Height in Inches 282 30-78 Height in inches \| positions 280-281 |
| 76 | `f_m_ht` | varchar | Reporting Flag for Mother's Height See footnote \| positions 282-282 |
| 77 | `bmi` | varchar | BMI 282 13.0-69.9 Body Mass Index \| positions 283-286 |
| 78 | `bmi_r` | varchar | Body Mass Index Recode 282 1 Underweight <18.5 \| positions 287-287 |
| 79 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode 075-375 Weight in pounds \| positions 292-294 |
| 80 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight See footnote \| positions 295-295 |
| 81 | `dwgt_r` | varchar | Delivery Weight Recode 303 100-400 Weight in pounds \| positions 299-301 |
| 82 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight See footnote \| positions 303-303 |
| 83 | `wtgain` | varchar | Weight Gain 307 00-97 Weight gain in pounds \| positions 304-305 |
| 84 | `wtgain_rec` | varchar | Weight Gain Recode 307 1 Less than 11 pounds \| positions 306-306 |
| 85 | `f_wtgain` | varchar | Reporting Flag for Weight Gain See footnote \| positions 307-307 |
| 86 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes 319 Y Yes \| positions 313-313 |
| 87 | `rf_gdiab` | varchar | Gestational Diabetes 320 N No \| positions 314-314 |
| 88 | `rf_phype` | varchar | Pre-pregnancy Hypertension 321 U Unknown or not stated \| positions 315-315 |
| 89 | `rf_ghype` | varchar | Gestational Hypertension 322 \| positions 316-316 |
| 90 | `rf_ehype` | varchar | Hypertension Eclampsia 323 \| positions 317-317 |
| 91 | `rf_ppb` | varchar | Previous Preterm Birth 324 \| positions 318-318 |
| 92 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes See footnote \| positions 319-319 |
| 93 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 |
| 94 | `f_rf_phype` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 |
| 95 | `f_rf_ghype` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 |
| 96 | `f_rf_ehype` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 |
| 97 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 |
| 98 | `rf_inft` | varchar | Infertility Treatment 328 Y Yes \| positions 325-325 |
| 99 | `rf_drg` | varchar | Fertility Enhancing Drugs 329 Y Yes \| positions 326-326 |
| 100 | `rf_art` | varchar | Asst. Reproductive Technology Y Yes \| positions 327-327 |
| 101 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment See footnote \| positions 328-328 |
| 102 | `f_rf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs See footnote \| positions 329-329 |
| 103 | `f_rf_art` | varchar | Reporting Flag for Reproductive Technology See footnote \| positions 330-330 |
| 104 | `rf_cesar` | varchar | Previous Cesareans 335 Y Yes \| positions 331-331 |
| 105 | `rf_cesarn` | varchar | Number of Previous Cesareans 00 None \| positions 332-333 |
| 106 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean See footnote \| positions 335-335 |
| 107 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans See footnote \| positions 336-336 |
| 108 | `no_risks` | varchar | No Risk Factors Checked 126 1 True \| positions 337-337 |
| 109 | `ip_gon` | varchar | Gonorrhea 348 Y Yes \| positions 343-343 |
| 110 | `ip_syph` | varchar | Syphilis 349 N No \| positions 344-344 |
| 111 | `ip_chlam` | varchar | Chlamydia 350 U Unknown or not stated \| positions 345-345 |
| 112 | `ip_hepb` | varchar | Hepatitis B 351 \| positions 346-346 |
| 113 | `ip_hepc` | varchar | Hepatitis C 352 \| positions 347-347 |
| 114 | `f_ip_gon` | varchar | Reporting Flag for Gonorrhea See footnote \| positions 348-348 |
| 115 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 |
| 116 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 |
| 117 | `f_ip_hepb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 |
| 118 | `f_ip_hepc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 |
| 119 | `no_infec` | varchar | No Infections Checked 126 1 True \| positions 353-353 |
| 120 | `ob_succ` | varchar | Successful External Cephalic Version Y Yes \| positions 360-360 |
| 121 | `ob_fail` | varchar | Failed External Cephalic Version Y Yes \| positions 361-361 |
| 122 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version See footnote \| positions 363-363 |
| 123 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version See footnote \| positions 364-364 |
| 124 | `co_seqnum` | varchar | Cohort Sequence Number xxx,xxx- xxx,xxx \| positions 365-371 |
| 125 | `co_yod` | varchar | Cohort Year of Death 20XX \| positions 372-375 |
| 126 | `ld_indl` | varchar | Induction of Labor 389 Y Yes \| positions 383-383 |
| 127 | `ld_augm` | varchar | Augmentation of Labor 390 N No \| positions 384-384 |
| 128 | `ld_ster` | varchar | Steroids 391 U Unknown or not stated \| positions 385-385 |
| 129 | `ld_antb` | varchar | Antibiotics 392 \| positions 386-386 |
| 130 | `ld_chor` | varchar | Chorioamnionitis 393 \| positions 387-387 |
| 131 | `ld_anes` | varchar | Anesthesia 394 \| positions 388-388 |
| 132 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor See footnote \| positions 389-389 |
| 133 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 |
| 134 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 |
| 135 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 |
| 136 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 |
| 137 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 |
| 138 | `no_lbrdlv` | varchar | No Characteristics of Labor Checked 1 True \| positions 395-395 |
| 139 | `me_pres` | varchar | Fetal Presentation 404 1 Cephalic \| positions 401-401 |
| 140 | `me_rout` | varchar | Final Route & Method of Delivery 1 Spontaneous \| positions 402-402 |
| 141 | `me_trial` | varchar | Trial of Labor Attempted 406 Y Yes \| positions 403-403 |
| 142 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation See footnote \| positions 404-404 |
| 143 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery See footnote \| positions 405-405 |
| 144 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted See footnote \| positions 406-406 |
| 145 | `rdmeth_rec` | varchar | Delivery Method Recode 409 1 Vaginal (excludes vaginal after previous C-section) \| positions 407-407 |
| 146 | `dmeth_rec` | varchar | Delivery Method Recode Combined 1 Vaginal \| positions 408-408 |
| 147 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode See footnote \| positions 409-409 |
| 148 | `mm_mtr` | varchar | Maternal Transfusion 421 Y Yes \| positions 415-415 |
| 149 | `mm_plac` | varchar | Perineal Laceration 422 N No \| positions 416-416 |
| 150 | `mm_rupt` | varchar | Ruptured Uterus 423 U Unknown or not stated \| positions 417-417 |
| 151 | `mm_uhyst` | varchar | Unplanned Hysterectomy 424 \| positions 418-418 |
| 152 | `mm_aicu` | varchar | Admit to Intensive Care 425 \| positions 419-419 |
| 153 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion See footnote \| positions 421-421 |
| 154 | `f_mm_plac` | varchar | PLAC Reporting Flag for Perineal Laceration \| positions 422-422 |
| 155 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 |
| 156 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 |
| 157 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 |
| 158 | `no_mmorb` | varchar | No Maternal Morbidity Checked 1 True \| positions 427-427 |
| 159 | `attend` | varchar | Attendant 1 Doctor of Medicine (MD) \| positions 433-433 |
| 160 | `mtran` | varchar | Mother Transferred 126 Y Yes \| positions 434-434 |
| 161 | `pay` | varchar | Payment Source 437 1 Medicaid \| positions 435-435 |
| 162 | `pay_rec` | varchar | Payment Recode 438 1 Medicaid \| positions 436-436 |
| 163 | `f_pay` | varchar | Reporting Flag for Source of Payment See footnote \| positions 437-437 |
| 164 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode See footnote \| positions 438-438 |
| 165 | `apgar5` | varchar | Five Minute APGAR Score 447 00-10 A score of 0-10 \| positions 444-445 |
| 166 | `apgar5r` | varchar | Five Minute APGAR Recode 1 A score of 0-3 \| positions 446-446 |
| 167 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR See footnote \| positions 447-447 |
| 168 | `apgar10` | varchar | Ten Minute APGAR Score 00-10 A score of 0-10 \| positions 448-449 |
| 169 | `apgar10r` | varchar | Ten Minute APGAR Recode 1 A score of 0-3 \| positions 450-450 |
| 170 | `f_apgar10` | varchar | Reporting Flag for Ten minute APGAR Score See footnote \| positions 451-451 |
| 171 | `dplural` | varchar | Plurality Recode 1 Single \| positions 454-454 |
| 172 | `imp_plur` | varchar | Plurality Imputed Blank Plurality is imputed \| positions 456-456 |
| 173 | `setorder_r` | varchar | Set Order Recode 126 1 1st , 2 2nd, 3 3rd, 4 4th, 5 5th to 16th \| positions 459-459 |
| 174 | `sex` | varchar | Sex of Infant M Male \| positions 475-475 |
| 175 | `imp_sex` | varchar | Imputed Sex Blank Infant Sex not Imputed \| positions 476-476 |
| 176 | `dlmp_mm` | varchar | Last Normal Menses Month 01 January \| positions 477-478 |
| 177 | `dlmp_yy` | varchar | Last Normal Menses Year nnnn Year of last normal menses \| positions 481-484 |
| 178 | `combgst_imp` | varchar | Combined Gestation Imputed Blank Combined Gestation is not imputed \| positions 488-488 |
| 179 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag Blank Clinical Estimate is not used \| positions 489-489 |
| 180 | `combgest` | varchar | Combined Gestation - Detail in Weeks 17-47 17th through 47th week of Gestation \| positions 490-491 |
| 181 | `gestrec10` | varchar | Combined Gestation Recode 10 01 Under 20 weeks \| positions 492-493 |
| 182 | `gestrec3` | varchar | Combined Gestation Recode 3 1 Under 37 weeks \| positions 494-494 |
| 183 | `lmpused` | varchar | Computed (LMP) Gestation Used Flag Blank LMP not used for gestation \| positions 498-498 |
| 184 | `oegest_comb` | varchar | Obstetric Estimate Edited 17-47 Weeks of gestation \| positions 499-500 |
| 185 | `oegest_r10` | varchar | Obstetric Estimate Recode10 01 Under 20 weeks \| positions 501-502 |
| 186 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 1 Under 37 weeks \| positions 503-503 |
| 187 | `bwtr14` | varchar | Birth Weight Recode 14 01 227 - 499 grams \| positions 509-510 |
| 188 | `bwtr4` | varchar | Birth Weight Recode 4 1 227 - 1499 grams \| positions 511-511 |
| 189 | `brthwgt` | varchar | Imputed Birth Weight 0227-8165 Number of grams \| positions 512-515 |
| 190 | `bwtimp` | varchar | Birth Weight Imputed Flag Blank Birth Weight is not imputed \| positions 516-516 |
| 191 | `ab_aven1` | varchar | Assisted Ventilation 524 Y Yes \| positions 517-517 |
| 192 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs 525 N No \| positions 518-518 |
| 193 | `ab_nicu` | varchar | Admission to NICU 526 U Unknown or not stated \| positions 519-519 |
| 194 | `ab_surf` | varchar | Surfactant 527 \| positions 520-520 |
| 195 | `ab_anti` | varchar | Antibiotics 528 \| positions 521-521 |
| 196 | `ab_seiz` | varchar | Seizures 529 \| positions 522-522 |
| 197 | `f_ab_aven1` | varchar | Reporting Flag for Assisted Ventilation See footnote \| positions 524-524 |
| 198 | `f_ab_aven6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 |
| 199 | `f_ab_nicu` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 |
| 200 | `f_ab_surf` | varchar | Reporting Flag for Surfactant \| positions 527-527 |
| 201 | `f_ab_anti` | varchar | Reporting Flag for Antibiotics \| positions 528-528 |
| 202 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 |
| 203 | `no_abnorm` | varchar | No Abnormal Conditions Checked 1 True \| positions 531-531 |
| 204 | `ca_anen` | varchar | Anencephaly 543 Y Yes \| positions 537-537 |
| 205 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida 544 N No \| positions 538-538 |
| 206 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease 545 U Unknown or not stated \| positions 539-539 |
| 207 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia 546 \| positions 540-540 |
| 208 | `ca_omph` | varchar | Omphalocele 547 \| positions 541-541 |
| 209 | `ca_gast` | varchar | Gastroschisis 548 \| positions 542-542 |
| 210 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly See footnote \| positions 543-543 |
| 211 | `f_ca_mnsb` | varchar | Flag for Meningomyelocele/Spina Bifida \| positions 544-544 |
| 212 | `f_ca_cchd` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 |
| 213 | `f_ca_cdh` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 |
| 214 | `f_ca_omph` | varchar | Reporting Flag for Omphalocele \| positions 547-547 |
| 215 | `f_ca_gast` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 |
| 216 | `ca_limb` | varchar | Limb Reduction Defect 555 Y Yes \| positions 549-549 |
| 217 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate 556 N No \| positions 550-550 |
| 218 | `ca_clpal` | varchar | Cleft Palate alone 557 U Unknown or not stated \| positions 551-551 |
| 219 | `ca_down` | varchar | Down Syndrome 558 C Confirmed \| positions 552-552 |
| 220 | `ca_disor` | varchar | Suspected Chromosomal Disorder C Confirmed \| positions 553-553 |
| 221 | `ca_hypo` | varchar | Hypospadias 560 Y Yes, anomaly reported \| positions 554-554 |
| 222 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect See footnote \| positions 555-555 |
| 223 | `f_ca_cleft` | varchar | Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 |
| 224 | `f_ca_clpal` | varchar | Reporting Flag for Cleft Plate Alone \| positions 557-557 |
| 225 | `f_ca_down` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 |
| 226 | `f_ca_disor` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 |
| 227 | `f_ca_hypo` | varchar | Reporting Flag for Hypospadias \| positions 560-560 |
| 228 | `no_congen` | varchar | No Congenital Anomalies Checked 1 True \| positions 561-561 |
| 229 | `itran` | varchar | Infant Transferred 126 Y Yes \| positions 567-567 |
| 230 | `ilive` | varchar | Infant Living at Time of Report Y Yes \| positions 568-568 |
| 231 | `bfed` | varchar | Infant Being Breastfed 570 Y Yes \| positions 569-569 |
| 232 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge See footnote \| positions 570-570 |
| 233 | `ubfacil` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Place of birth; name and position from the 17PE16CO linked User Guide \| positions 1330-1330 |
| 234 | `urf_diab` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diabetes; name and position from the 17PE16CO linked User Guide \| positions 1331-1331 |
| 235 | `urf_chype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Chronic Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1332-1332 |
| 236 | `urf_phype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Prepregnancy Associated Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1333-1333 |
| 237 | `urf_ehype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Eclampsia; name and position from the 17PE16CO linked User Guide \| positions 1334-1334 |
| 238 | `ume_forc` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Forceps; name and position from the 17PE16CO linked User Guide \| positions 1335-1335 |
| 239 | `ume_vacu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Vacuum; name and position from the 17PE16CO linked User Guide \| positions 1336-1336 |
| 240 | `uob_indu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Induction of Labor; name and position from the 17PE16CO linked User Guide \| positions 1337-1337 |
| 241 | `uld_bree` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Breech; name and position from the 17PE16CO linked User Guide \| positions 1338-1338 |
| 242 | `uca_anen` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Anencephaly; name and position from the 17PE16CO linked User Guide \| positions 1340-1340 |
| 243 | `uca_spina` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Spina Bifida / Meningocele; name and position from the 17PE16CO linked User Guide \| positions 1341-1341 |
| 244 | `uca_omph` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Omphalocele / Gastroschisis; name and position from the 17PE16CO linked User Guide \| positions 1342-1342 |
| 245 | `uca_clip` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Cleft Lip / Palate; name and position from the 17PE16CO linked User Guide \| positions 1343-1343 |
| 246 | `uca_hern` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diaphragmatic Hernia; name and position from the 17PE16CO linked User Guide \| positions 1344-1344 |
| 247 | `uca_down` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Down Syndrome; name and position from the 17PE16CO linked User Guide \| positions 1345-1345 |
| 248 | `flgnd` | varchar | Match Status 1 Record in both files \| positions 1346-1346 |
| 249 | `_source` | varchar | Source system identifier |
| 250 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 251 | `_source_version` | varchar | Source release/extraction version (partition) |
| 252 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 253 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 254 | `data_year` | integer | Year of the file: birth year (den), death year (num) |

</details>

<a id="nchs__linked_num_territories"></a>

## `bronze.nchs__linked_num_territories`

CDC NCHS Linked Birth/Infant Death public-use file, Territories (Puerto Rico, Guam), numerator: infant deaths of the year linked to their birth certificate. Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md

- Số dòng: **332** · Số cột: 290 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `VS2023LINK.Public.PSNUMPUB_R2025_02_05` (170), `VS2024LINK.Public.PSNUMPUB_R2026_01_27` (162)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `laterec` | varchar | Late Record Flag 0, blank Not late record \| positions 8-8 |
| 2 | `dob_yy` | varchar | Birth Year 2023-2024 Birth year \| positions 9-12 |
| 3 | `dob_mm` | varchar | Birth Month 01 January \| positions 13-14 |
| 4 | `dob_tt` | varchar | Time of Birth 126 0000-2359 Time of Birth \| positions 19-22 |
| 5 | `dob_wk` | varchar | Birth Day of Week 1 Sunday \| positions 23-23 |
| 6 | `ostate` | varchar | Occurrence Postal State (territories only, guide ADDENDUM) \| positions 24-25 |
| 7 | `ocntyfips` | varchar | Occurrence FIPS County 000-nnn County of Occurrence (territories only, guide ADDENDUM) \| positions 28-30 |
| 8 | `ocntypop` | varchar | Occurrence County Population 0 County of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 31-31 |
| 9 | `bfacil` | varchar | Birth Place (Revised) 33 1 Hospital \| positions 32-32 |
| 10 | `f_bfacil` | varchar | Reporting Flag for Birth Place See footnote \| positions 33-33 |
| 11 | `bfacil3` | varchar | Facility Recode 1 In Hospital \| positions 50-50 |
| 12 | `mageimp` | varchar | Mother's Age Imputed Blank Age not imputed \| positions 73-73 |
| 13 | `magerep` | varchar | Reported Age of Mother Used Flag Blank Reported age not used \| positions 74-74 |
| 14 | `mager` | varchar | Mother's Age Recode 41 12 10 - 12 years, 13 13 years, 14 14 years, 15 15 years, 16 16 years, \| positions 75-76 |
| 15 | `mager14` | varchar | Mother's Age Recode 14 01 Under 15 Years \| positions 77-78 |
| 16 | `mager9` | varchar | Mother's Age Recode 9 1 Under 15 years \| positions 79-79 |
| 17 | `mbcntry` | varchar | Mother's Birth Country AA-ZZ See Geographic Documentation (territories only, guide ADDENDUM) \| positions 80-81 |
| 18 | `mbstate_rec` | varchar | Mother's Nativity 1 Born in the U.S. (50 US States) \| positions 84-84 |
| 19 | `mrcntry` | varchar | Mother's Residence Country AA-ZZ See Geographic Documentation (territories only, guide ADDENDUM) \| positions 85-86 |
| 20 | `mrstatepstl` | varchar | Mother's Residence Postal State (territories only, guide ADDENDUM) \| positions 89-90 |
| 21 | `mrcntyfips` | varchar | Mother's FIPS County 000-998 See Geographic Tables (territories only, guide ADDENDUM) \| positions 91-93 |
| 22 | `rcnty_pop` | varchar | Population of Residence County 0 County of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 99-99 |
| 23 | `rcity_pop` | varchar | Population of Residence City 0 City of 1,000,000 or more (territories only, guide ADDENDUM) \| positions 100-100 |
| 24 | `rectype` | varchar | Record Type 1 RESIDENT: State and county of occurrence and residence (territories only, guide ADDENDUM) \| positions 103-103 |
| 25 | `restatus` | varchar | Residence Status \| positions 104-104 |
| 26 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 |
| 27 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 |
| 28 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 |
| 29 | `mraceimp` | varchar | Mother's Race Imputed Blank Mother's race not imputed \| positions 111-111 |
| 30 | `mhispx` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 112-112 |
| 31 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 115-115 |
| 32 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin See footnote \| positions 116-116 |
| 33 | `mracehisp` | varchar | Mother's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 117-117 |
| 34 | `mar_p` | varchar | Paternity Acknowledged 123 Y Yes \| positions 119-119 |
| 35 | `dmar` | varchar | Marital Status \| positions 120-120 |
| 36 | `mar_imp` | varchar | Mother's Marital Status Imputed Blank Marital Status not imputed \| positions 121-121 |
| 37 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged See footnote \| positions 123-123 |
| 38 | `meduc` | varchar | Mother's Education 1 8th grade or less \| positions 124-124 |
| 39 | `f_meduc` | varchar | Reporting Flag for Education of Mother See footnote \| positions 126-126 |
| 40 | `fagerpt_flg` | varchar | Father's Reported Age Used Blank Father's reported age not used \| positions 142-142 |
| 41 | `fagecomb` | varchar | Father's Combined Age (Revised) 09-98 Father's combined age in years \| positions 147-148 |
| 42 | `fage11` | varchar | Father's Age Recode 11 01 Under 15 years \| positions 149-150 |
| 43 | `frace31` | varchar | Father's Race Recode 31 01 White (only) [only one race reported] \| positions 151-152 |
| 44 | `frace6` | varchar | Father's Race Recode 6 1 White (only) \| positions 153-153 |
| 45 | `frace15` | varchar | Father's Race Recode 15 01 White (only) \| positions 154-155 |
| 46 | `fhispx` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 159-159 |
| 47 | `fhisp_r` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 160-160 |
| 48 | `f_fhisp` | varchar | Reporting Flag for Father's Origin See footnote \| positions 161-161 |
| 49 | `fracehisp` | varchar | Father's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 162-162 |
| 50 | `feduc` | varchar | Father's Education 165 1 8th grade or less \| positions 163-163 |
| 51 | `f_feduc` | varchar | Reporting Flag for Education of Father See footnote \| positions 165-165 |
| 52 | `priorlive` | varchar | Prior Births Now Living 00-30 Number of children still living from previous live births \| positions 171-172 |
| 53 | `priordead` | varchar | Prior Births Now Dead 00-30 Number of children dead from previous live births \| positions 173-174 |
| 54 | `priorterm` | varchar | Prior Terminations/Fetal Death 0-30 Number of terminations/fetal deaths \| positions 175-176 |
| 55 | `lbo_rec` | varchar | Live Birth Order Recode 1-7 Live birth order \| positions 179-179 |
| 56 | `tpo_rec` | varchar | Total Pregnancy Order Recode 1-7 Total pregnancy order \| positions 182-182 |
| 57 | `illb_r` | varchar | Interval of Last Live Birth Recode 000-003 Plural delivery \| positions 198-200 |
| 58 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 00 Zero to 3 months (plural delivery) \| positions 201-202 |
| 59 | `iloo_r` | varchar | Interval Since Last Other Outcome Recode 000-003 Plural delivery \| positions 206-208 |
| 60 | `iloo_r11` | varchar | Interval Since Last Other Outcome Recode 11 00 Zero to 3 months (plural delivery) \| positions 209-210 |
| 61 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode 000-003 Plural delivery \| positions 214-216 |
| 62 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 00 Zero to 3 months (plural delivery) \| positions 217-218 |
| 63 | `precare` | varchar | Month Prenatal Care 226 00 No prenatal care \| positions 224-225 |
| 64 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began See footnote \| positions 226-226 |
| 65 | `precare5` | varchar | Month Prenatal Care Began Recode 1 1st to 3rd month \| positions 227-227 |
| 66 | `previs` | varchar | Number of Prenatal Visits (Revised) 00-98 Number of prenatal visits \| positions 238-239 |
| 67 | `previs_rec` | varchar | Number of Prenatal Visits Recode 01 No visits \| positions 242-243 |
| 68 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits See footnote \| positions 244-244 |
| 69 | `wic` | varchar | WIC 252 Y Yes \| positions 251-251 |
| 70 | `f_wic` | varchar | Reporting Flag for WIC 0 Non-Reporting \| positions 252-252 |
| 71 | `cig_0` | varchar | Cigarettes Before Pregnancy 00-97 Number of cigarettes daily \| positions 253-254 |
| 72 | `cig_1` | varchar | Cigarettes 1st Trimester 266 00-97 Number of cigarettes daily \| positions 255-256 |
| 73 | `cig_2` | varchar | Cigarettes 2nd Trimester 267 00-97 Number of cigarettes daily \| positions 257-258 |
| 74 | `cig_3` | varchar | Cigarettes 3rd Trimester 268 00-97 Number of cigarettes daily \| positions 259-260 |
| 75 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode 0 Nonsmoker \| positions 261-261 |
| 76 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode 0 Nonsmoker \| positions 262-262 |
| 77 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode 0 Nonsmoker \| positions 263-263 |
| 78 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode 0 Nonsmoker \| positions 264-264 |
| 79 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy See footnote \| positions 265-265 |
| 80 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester See footnote \| positions 266-266 |
| 81 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester See footnote \| positions 267-267 |
| 82 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester See footnote \| positions 268-268 |
| 83 | `cig_rec` | varchar | Cigarette Recode (Revised) 270 Y Yes \| positions 269-269 |
| 84 | `f_tobaco` | varchar | Reporting Flag for Tobacco use See footnote \| positions 270-270 |
| 85 | `mhtr` | varchar | Mother's Height in Inches 282 30-78 Height in inches \| positions 280-281 |
| 86 | `f_m_ht` | varchar | Reporting Flag for Mother's Height See footnote \| positions 282-282 |
| 87 | `bmi` | varchar | BMI 282 13.0-69.9 Body Mass Index \| positions 283-286 |
| 88 | `bmi_r` | varchar | Body Mass Index Recode 282 1 Underweight <18.5 \| positions 287-287 |
| 89 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode 075-375 Weight in pounds \| positions 292-294 |
| 90 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight See footnote \| positions 295-295 |
| 91 | `dwgt_r` | varchar | Delivery Weight Recode 303 100-400 Weight in pounds \| positions 299-301 |
| 92 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight See footnote \| positions 303-303 |
| 93 | `wtgain` | varchar | Weight Gain 307 00-97 Weight gain in pounds \| positions 304-305 |
| 94 | `wtgain_rec` | varchar | Weight Gain Recode 307 1 Less than 11 pounds \| positions 306-306 |
| 95 | `f_wtgain` | varchar | Reporting Flag for Weight Gain See footnote \| positions 307-307 |
| 96 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes 319 Y Yes \| positions 313-313 |
| 97 | `rf_gdiab` | varchar | Gestational Diabetes 320 N No \| positions 314-314 |
| 98 | `rf_phype` | varchar | Pre-pregnancy Hypertension 321 U Unknown or not stated \| positions 315-315 |
| 99 | `rf_ghype` | varchar | Gestational Hypertension 322 \| positions 316-316 |
| 100 | `rf_ehype` | varchar | Hypertension Eclampsia 323 \| positions 317-317 |
| 101 | `rf_ppb` | varchar | Previous Preterm Birth 324 \| positions 318-318 |
| 102 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes See footnote \| positions 319-319 |
| 103 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 |
| 104 | `f_rf_phype` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 |
| 105 | `f_rf_ghype` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 |
| 106 | `f_rf_ehype` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 |
| 107 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 |
| 108 | `rf_inft` | varchar | Infertility Treatment 328 Y Yes \| positions 325-325 |
| 109 | `rf_drg` | varchar | Fertility Enhancing Drugs 329 Y Yes \| positions 326-326 |
| 110 | `rf_art` | varchar | Asst. Reproductive Technology Y Yes \| positions 327-327 |
| 111 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment See footnote \| positions 328-328 |
| 112 | `f_rf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs See footnote \| positions 329-329 |
| 113 | `f_rf_art` | varchar | Reporting Flag for Reproductive Technology See footnote \| positions 330-330 |
| 114 | `rf_cesar` | varchar | Previous Cesareans 335 Y Yes \| positions 331-331 |
| 115 | `rf_cesarn` | varchar | Number of Previous Cesareans 00 None \| positions 332-333 |
| 116 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean See footnote \| positions 335-335 |
| 117 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans See footnote \| positions 336-336 |
| 118 | `no_risks` | varchar | No Risk Factors Checked 126 1 True \| positions 337-337 |
| 119 | `ip_gon` | varchar | Gonorrhea 348 Y Yes \| positions 343-343 |
| 120 | `ip_syph` | varchar | Syphilis 349 N No \| positions 344-344 |
| 121 | `ip_chlam` | varchar | Chlamydia 350 U Unknown or not stated \| positions 345-345 |
| 122 | `ip_hepb` | varchar | Hepatitis B 351 \| positions 346-346 |
| 123 | `ip_hepc` | varchar | Hepatitis C 352 \| positions 347-347 |
| 124 | `f_ip_gon` | varchar | Reporting Flag for Gonorrhea See footnote \| positions 348-348 |
| 125 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 |
| 126 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 |
| 127 | `f_ip_hepb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 |
| 128 | `f_ip_hepc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 |
| 129 | `no_infec` | varchar | No Infections Checked 126 1 True \| positions 353-353 |
| 130 | `ob_succ` | varchar | Successful External Cephalic Version Y Yes \| positions 360-360 |
| 131 | `ob_fail` | varchar | Failed External Cephalic Version Y Yes \| positions 361-361 |
| 132 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version See footnote \| positions 363-363 |
| 133 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version See footnote \| positions 364-364 |
| 134 | `co_seqnum` | varchar | Cohort Sequence Number xxx,xxx- xxx,xxx \| positions 365-371 |
| 135 | `co_yod` | varchar | Cohort Year of Death 20XX \| positions 372-375 |
| 136 | `ld_indl` | varchar | Induction of Labor 389 Y Yes \| positions 383-383 |
| 137 | `ld_augm` | varchar | Augmentation of Labor 390 N No \| positions 384-384 |
| 138 | `ld_ster` | varchar | Steroids 391 U Unknown or not stated \| positions 385-385 |
| 139 | `ld_antb` | varchar | Antibiotics 392 \| positions 386-386 |
| 140 | `ld_chor` | varchar | Chorioamnionitis 393 \| positions 387-387 |
| 141 | `ld_anes` | varchar | Anesthesia 394 \| positions 388-388 |
| 142 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor See footnote \| positions 389-389 |
| 143 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 |
| 144 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 |
| 145 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 |
| 146 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 |
| 147 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 |
| 148 | `no_lbrdlv` | varchar | No Characteristics of Labor Checked 1 True \| positions 395-395 |
| 149 | `me_pres` | varchar | Fetal Presentation 404 1 Cephalic \| positions 401-401 |
| 150 | `me_rout` | varchar | Final Route & Method of Delivery 1 Spontaneous \| positions 402-402 |
| 151 | `me_trial` | varchar | Trial of Labor Attempted 406 Y Yes \| positions 403-403 |
| 152 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation See footnote \| positions 404-404 |
| 153 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery See footnote \| positions 405-405 |
| 154 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted See footnote \| positions 406-406 |
| 155 | `rdmeth_rec` | varchar | Delivery Method Recode 409 1 Vaginal (excludes vaginal after previous C-section) \| positions 407-407 |
| 156 | `dmeth_rec` | varchar | Delivery Method Recode Combined 1 Vaginal \| positions 408-408 |
| 157 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode See footnote \| positions 409-409 |
| 158 | `mm_mtr` | varchar | Maternal Transfusion 421 Y Yes \| positions 415-415 |
| 159 | `mm_plac` | varchar | Perineal Laceration 422 N No \| positions 416-416 |
| 160 | `mm_rupt` | varchar | Ruptured Uterus 423 U Unknown or not stated \| positions 417-417 |
| 161 | `mm_uhyst` | varchar | Unplanned Hysterectomy 424 \| positions 418-418 |
| 162 | `mm_aicu` | varchar | Admit to Intensive Care 425 \| positions 419-419 |
| 163 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion See footnote \| positions 421-421 |
| 164 | `f_mm_plac` | varchar | PLAC Reporting Flag for Perineal Laceration \| positions 422-422 |
| 165 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 |
| 166 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 |
| 167 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 |
| 168 | `no_mmorb` | varchar | No Maternal Morbidity Checked 1 True \| positions 427-427 |
| 169 | `attend` | varchar | Attendant 1 Doctor of Medicine (MD) \| positions 433-433 |
| 170 | `mtran` | varchar | Mother Transferred 126 Y Yes \| positions 434-434 |
| 171 | `pay` | varchar | Payment Source 437 1 Medicaid \| positions 435-435 |
| 172 | `pay_rec` | varchar | Payment Recode 438 1 Medicaid \| positions 436-436 |
| 173 | `f_pay` | varchar | Reporting Flag for Source of Payment See footnote \| positions 437-437 |
| 174 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode See footnote \| positions 438-438 |
| 175 | `apgar5` | varchar | Five Minute APGAR Score 447 00-10 A score of 0-10 \| positions 444-445 |
| 176 | `apgar5r` | varchar | Five Minute APGAR Recode 1 A score of 0-3 \| positions 446-446 |
| 177 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR See footnote \| positions 447-447 |
| 178 | `apgar10` | varchar | Ten Minute APGAR Score 00-10 A score of 0-10 \| positions 448-449 |
| 179 | `apgar10r` | varchar | Ten Minute APGAR Recode 1 A score of 0-3 \| positions 450-450 |
| 180 | `f_apgar10` | varchar | Reporting Flag for Ten minute APGAR Score See footnote \| positions 451-451 |
| 181 | `dplural` | varchar | Plurality Recode 1 Single \| positions 454-454 |
| 182 | `imp_plur` | varchar | Plurality Imputed Blank Plurality is imputed \| positions 456-456 |
| 183 | `setorder_r` | varchar | Set Order Recode 126 1 1st , 2 2nd, 3 3rd, 4 4th, 5 5th to 16th \| positions 459-459 |
| 184 | `sex` | varchar | Sex of Infant M Male \| positions 475-475 |
| 185 | `imp_sex` | varchar | Imputed Sex Blank Infant Sex not Imputed \| positions 476-476 |
| 186 | `dlmp_mm` | varchar | Last Normal Menses Month 01 January \| positions 477-478 |
| 187 | `dlmp_yy` | varchar | Last Normal Menses Year nnnn Year of last normal menses \| positions 481-484 |
| 188 | `combgst_imp` | varchar | Combined Gestation Imputed Blank Combined Gestation is not imputed \| positions 488-488 |
| 189 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag Blank Clinical Estimate is not used \| positions 489-489 |
| 190 | `combgest` | varchar | Combined Gestation - Detail in Weeks 17-47 17th through 47th week of Gestation \| positions 490-491 |
| 191 | `gestrec10` | varchar | Combined Gestation Recode 10 01 Under 20 weeks \| positions 492-493 |
| 192 | `gestrec3` | varchar | Combined Gestation Recode 3 1 Under 37 weeks \| positions 494-494 |
| 193 | `lmpused` | varchar | Computed (LMP) Gestation Used Flag Blank LMP not used for gestation \| positions 498-498 |
| 194 | `oegest_comb` | varchar | Obstetric Estimate Edited 17-47 Weeks of gestation \| positions 499-500 |
| 195 | `oegest_r10` | varchar | Obstetric Estimate Recode10 01 Under 20 weeks \| positions 501-502 |
| 196 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 1 Under 37 weeks \| positions 503-503 |
| 197 | `bwtr14` | varchar | Birth Weight Recode 14 01 227 - 499 grams \| positions 509-510 |
| 198 | `bwtr4` | varchar | Birth Weight Recode 4 1 227 - 1499 grams \| positions 511-511 |
| 199 | `brthwgt` | varchar | Imputed Birth Weight 0227-8165 Number of grams \| positions 512-515 |
| 200 | `bwtimp` | varchar | Birth Weight Imputed Flag Blank Birth Weight is not imputed \| positions 516-516 |
| 201 | `ab_aven1` | varchar | Assisted Ventilation 524 Y Yes \| positions 517-517 |
| 202 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs 525 N No \| positions 518-518 |
| 203 | `ab_nicu` | varchar | Admission to NICU 526 U Unknown or not stated \| positions 519-519 |
| 204 | `ab_surf` | varchar | Surfactant 527 \| positions 520-520 |
| 205 | `ab_anti` | varchar | Antibiotics 528 \| positions 521-521 |
| 206 | `ab_seiz` | varchar | Seizures 529 \| positions 522-522 |
| 207 | `f_ab_aven1` | varchar | Reporting Flag for Assisted Ventilation See footnote \| positions 524-524 |
| 208 | `f_ab_aven6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 |
| 209 | `f_ab_nicu` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 |
| 210 | `f_ab_surf` | varchar | Reporting Flag for Surfactant \| positions 527-527 |
| 211 | `f_ab_anti` | varchar | Reporting Flag for Antibiotics \| positions 528-528 |
| 212 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 |
| 213 | `no_abnorm` | varchar | No Abnormal Conditions Checked 1 True \| positions 531-531 |
| 214 | `ca_anen` | varchar | Anencephaly 543 Y Yes \| positions 537-537 |
| 215 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida 544 N No \| positions 538-538 |
| 216 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease 545 U Unknown or not stated \| positions 539-539 |
| 217 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia 546 \| positions 540-540 |
| 218 | `ca_omph` | varchar | Omphalocele 547 \| positions 541-541 |
| 219 | `ca_gast` | varchar | Gastroschisis 548 \| positions 542-542 |
| 220 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly See footnote \| positions 543-543 |
| 221 | `f_ca_mnsb` | varchar | Flag for Meningomyelocele/Spina Bifida \| positions 544-544 |
| 222 | `f_ca_cchd` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 |
| 223 | `f_ca_cdh` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 |
| 224 | `f_ca_omph` | varchar | Reporting Flag for Omphalocele \| positions 547-547 |
| 225 | `f_ca_gast` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 |
| 226 | `ca_limb` | varchar | Limb Reduction Defect 555 Y Yes \| positions 549-549 |
| 227 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate 556 N No \| positions 550-550 |
| 228 | `ca_clpal` | varchar | Cleft Palate alone 557 U Unknown or not stated \| positions 551-551 |
| 229 | `ca_down` | varchar | Down Syndrome 558 C Confirmed \| positions 552-552 |
| 230 | `ca_disor` | varchar | Suspected Chromosomal Disorder C Confirmed \| positions 553-553 |
| 231 | `ca_hypo` | varchar | Hypospadias 560 Y Yes, anomaly reported \| positions 554-554 |
| 232 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect See footnote \| positions 555-555 |
| 233 | `f_ca_cleft` | varchar | Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 |
| 234 | `f_ca_clpal` | varchar | Reporting Flag for Cleft Plate Alone \| positions 557-557 |
| 235 | `f_ca_down` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 |
| 236 | `f_ca_disor` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 |
| 237 | `f_ca_hypo` | varchar | Reporting Flag for Hypospadias \| positions 560-560 |
| 238 | `no_congen` | varchar | No Congenital Anomalies Checked 1 True \| positions 561-561 |
| 239 | `itran` | varchar | Infant Transferred 126 Y Yes \| positions 567-567 |
| 240 | `ilive` | varchar | Infant Living at Time of Report Y Yes \| positions 568-568 |
| 241 | `bfed` | varchar | Infant Being Breastfed 570 Y Yes \| positions 569-569 |
| 242 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge See footnote \| positions 570-570 |
| 243 | `ubfacil` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Place of birth; name and position from the 17PE16CO linked User Guide \| positions 1330-1330 |
| 244 | `urf_diab` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diabetes; name and position from the 17PE16CO linked User Guide \| positions 1331-1331 |
| 245 | `urf_chype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Chronic Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1332-1332 |
| 246 | `urf_phype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Prepregnancy Associated Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1333-1333 |
| 247 | `urf_ehype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Eclampsia; name and position from the 17PE16CO linked User Guide \| positions 1334-1334 |
| 248 | `ume_forc` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Forceps; name and position from the 17PE16CO linked User Guide \| positions 1335-1335 |
| 249 | `ume_vacu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Vacuum; name and position from the 17PE16CO linked User Guide \| positions 1336-1336 |
| 250 | `uob_indu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Induction of Labor; name and position from the 17PE16CO linked User Guide \| positions 1337-1337 |
| 251 | `uld_bree` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Breech; name and position from the 17PE16CO linked User Guide \| positions 1338-1338 |
| 252 | `uca_anen` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Anencephaly; name and position from the 17PE16CO linked User Guide \| positions 1340-1340 |
| 253 | `uca_spina` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Spina Bifida / Meningocele; name and position from the 17PE16CO linked User Guide \| positions 1341-1341 |
| 254 | `uca_omph` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Omphalocele / Gastroschisis; name and position from the 17PE16CO linked User Guide \| positions 1342-1342 |
| 255 | `uca_clip` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Cleft Lip / Palate; name and position from the 17PE16CO linked User Guide \| positions 1343-1343 |
| 256 | `uca_hern` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diaphragmatic Hernia; name and position from the 17PE16CO linked User Guide \| positions 1344-1344 |
| 257 | `uca_down` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Down Syndrome; name and position from the 17PE16CO linked User Guide \| positions 1345-1345 |
| 258 | `flgnd` | varchar | Match Status 1 Record in both files \| positions 1346-1346 |
| 259 | `agedx` | varchar | Age at Death in Days 000 0 days, also includes unknown hours and \| positions 1356-1358 |
| 260 | `ager5x` | varchar | Infant age recode 5 1 Under 1 hour, also includes unknown hours and \| positions 1359-1359 |
| 261 | `ager22x` | varchar | Infant age recode 22 Blank Age 1 year and over or not stated \| positions 1360-1361 |
| 262 | `manner` | varchar | Manner of Death 1 Accident \| positions 1362-1362 |
| 263 | `dispo` | varchar | Method of Disposition B Burial \| positions 1363-1363 |
| 264 | `autopsy` | varchar | Autopsy Y Yes \| positions 1364-1364 |
| 265 | `place` | varchar | Place of injury for causes W00-Y34, except Y06.- 0 Home \| positions 1366-1366 |
| 266 | `ucod` | varchar | ICD Code (10th Revision) \| positions 1368-1371 |
| 267 | `ucodr130` | varchar | 130 Infant Cause Recode \| positions 1373-1375 |
| 268 | `recwt` | varchar | Record Weight for period file 1.0-1.XXXXXX \| positions 1377-1384 |
| 269 | `eanum` | varchar | Number of Entity-Axis Conditions 00-20 Code range \| positions 1387-1388 |
| 270 | `entity` | varchar | Entity-Axis Conditions \| positions 1389-1528 |
| 271 | `ranum` | varchar | Number of Record-Axis Conditions 00-20 Code range \| positions 1531-1532 |
| 272 | `record` | varchar | Record-Axis Conditions \| positions 1533-1632 |
| 273 | `d_restatus` | varchar | Death Resident Status (territories only, guide ADDENDUM) \| positions 1635-1635 |
| 274 | `dostate` | varchar | State of Occurrence (FIPS) of Death (territories only, guide ADDENDUM) \| positions 1636-1637 |
| 275 | `docnty` | varchar | County of Occurrence (FIPS) of Death (territories only, guide ADDENDUM) \| positions 1638-1640 |
| 276 | `undoc_1643` | varchar | Undocumented (guide: FILLER048 1641-1643). Territories numerator only; values 2/9 like the county-population codes - probably population of the county of occurrence of death, not confirmed by NCHS \| positions 1643-1643 |
| 277 | `drstate` | varchar | State of Residence (FIPS) (territories only, guide ADDENDUM) \| positions 1644-1645 |
| 278 | `drstcntry` | varchar | State/Country of Residence of Death Recode (territories only, guide ADDENDUM) \| positions 1648-1649 |
| 279 | `drcnty` | varchar | County of Residence (FIPS) of Death (territories only, guide ADDENDUM) \| positions 1650-1652 |
| 280 | `drcntypop` | varchar | Population Size of County of Residence of Death (territories only, guide ADDENDUM) \| positions 1666-1666 |
| 281 | `hospd` | varchar | Place of Death and Decendent's Status 1 Hospital, clinic or Medical Center - Inpatient \| positions 1670-1670 |
| 282 | `dweekday` | varchar | Day of Week of Death 1 Sunday \| positions 1671-1671 |
| 283 | `dod_yy` | varchar | Death Year 2023 2023 \| positions 1672-1675 |
| 284 | `dod_mm` | varchar | Month of Death 01 January \| positions 1742-1743 |
| 285 | `_source` | varchar | Source system identifier |
| 286 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 287 | `_source_version` | varchar | Source release/extraction version (partition) |
| 288 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 289 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 290 | `data_year` | integer | Year of the file: birth year (den), death year (num) |

</details>

<a id="nchs__linked_num_us"></a>

## `bronze.nchs__linked_num_us`

CDC NCHS Linked Birth/Infant Death public-use file, United States (50 states + DC), numerator: infant deaths of the year linked to their birth certificate. Fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_linked.md

- Số dòng: **39.783** · Số cột: 272 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `VS2023LINK.Public.USNUMPUB_R2024_11_27` (19.947), `VS2024LINK.Public.USNUMPUB_R2026_01_14` (19.836)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `laterec` | varchar | Late Record Flag 0, blank Not late record \| positions 8-8 |
| 2 | `dob_yy` | varchar | Birth Year 2023-2024 Birth year \| positions 9-12 |
| 3 | `dob_mm` | varchar | Birth Month 01 January \| positions 13-14 |
| 4 | `dob_tt` | varchar | Time of Birth 126 0000-2359 Time of Birth \| positions 19-22 |
| 5 | `dob_wk` | varchar | Birth Day of Week 1 Sunday \| positions 23-23 |
| 6 | `bfacil` | varchar | Birth Place (Revised) 33 1 Hospital \| positions 32-32 |
| 7 | `f_bfacil` | varchar | Reporting Flag for Birth Place See footnote \| positions 33-33 |
| 8 | `bfacil3` | varchar | Facility Recode 1 In Hospital \| positions 50-50 |
| 9 | `mageimp` | varchar | Mother's Age Imputed Blank Age not imputed \| positions 73-73 |
| 10 | `magerep` | varchar | Reported Age of Mother Used Flag Blank Reported age not used \| positions 74-74 |
| 11 | `mager` | varchar | Mother's Age Recode 41 12 10 - 12 years, 13 13 years, 14 14 years, 15 15 years, 16 16 years, \| positions 75-76 |
| 12 | `mager14` | varchar | Mother's Age Recode 14 01 Under 15 Years \| positions 77-78 |
| 13 | `mager9` | varchar | Mother's Age Recode 9 1 Under 15 years \| positions 79-79 |
| 14 | `mbstate_rec` | varchar | Mother's Nativity 1 Born in the U.S. (50 US States) \| positions 84-84 |
| 15 | `restatus` | varchar | Residence Status \| positions 104-104 |
| 16 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 |
| 17 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 |
| 18 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 |
| 19 | `mraceimp` | varchar | Mother's Race Imputed Blank Mother's race not imputed \| positions 111-111 |
| 20 | `mhispx` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 112-112 |
| 21 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode 0 Non-Hispanic \| positions 115-115 |
| 22 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin See footnote \| positions 116-116 |
| 23 | `mracehisp` | varchar | Mother's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 117-117 |
| 24 | `mar_p` | varchar | Paternity Acknowledged 123 Y Yes \| positions 119-119 |
| 25 | `dmar` | varchar | Marital Status \| positions 120-120 |
| 26 | `mar_imp` | varchar | Mother's Marital Status Imputed Blank Marital Status not imputed \| positions 121-121 |
| 27 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged See footnote \| positions 123-123 |
| 28 | `meduc` | varchar | Mother's Education 1 8th grade or less \| positions 124-124 |
| 29 | `f_meduc` | varchar | Reporting Flag for Education of Mother See footnote \| positions 126-126 |
| 30 | `fagerpt_flg` | varchar | Father's Reported Age Used Blank Father's reported age not used \| positions 142-142 |
| 31 | `fagecomb` | varchar | Father's Combined Age (Revised) 09-98 Father's combined age in years \| positions 147-148 |
| 32 | `fage11` | varchar | Father's Age Recode 11 01 Under 15 years \| positions 149-150 |
| 33 | `frace31` | varchar | Father's Race Recode 31 01 White (only) [only one race reported] \| positions 151-152 |
| 34 | `frace6` | varchar | Father's Race Recode 6 1 White (only) \| positions 153-153 |
| 35 | `frace15` | varchar | Father's Race Recode 15 01 White (only) \| positions 154-155 |
| 36 | `fhispx` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 159-159 |
| 37 | `fhisp_r` | varchar | Father's Hispanic Origin Recode 0 Non-Hispanic \| positions 160-160 |
| 38 | `f_fhisp` | varchar | Reporting Flag for Father's Origin See footnote \| positions 161-161 |
| 39 | `fracehisp` | varchar | Father's Race/Hispanic Origin 1 Non-Hispanic White (only) \| positions 162-162 |
| 40 | `feduc` | varchar | Father's Education 165 1 8th grade or less \| positions 163-163 |
| 41 | `f_feduc` | varchar | Reporting Flag for Education of Father See footnote \| positions 165-165 |
| 42 | `priorlive` | varchar | Prior Births Now Living 00-30 Number of children still living from previous live births \| positions 171-172 |
| 43 | `priordead` | varchar | Prior Births Now Dead 00-30 Number of children dead from previous live births \| positions 173-174 |
| 44 | `priorterm` | varchar | Prior Terminations/Fetal Death 0-30 Number of terminations/fetal deaths \| positions 175-176 |
| 45 | `lbo_rec` | varchar | Live Birth Order Recode 1-7 Live birth order \| positions 179-179 |
| 46 | `tpo_rec` | varchar | Total Pregnancy Order Recode 1-7 Total pregnancy order \| positions 182-182 |
| 47 | `illb_r` | varchar | Interval of Last Live Birth Recode 000-003 Plural delivery \| positions 198-200 |
| 48 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 00 Zero to 3 months (plural delivery) \| positions 201-202 |
| 49 | `iloo_r` | varchar | Interval Since Last Other Outcome Recode 000-003 Plural delivery \| positions 206-208 |
| 50 | `iloo_r11` | varchar | Interval Since Last Other Outcome Recode 11 00 Zero to 3 months (plural delivery) \| positions 209-210 |
| 51 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode 000-003 Plural delivery \| positions 214-216 |
| 52 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 00 Zero to 3 months (plural delivery) \| positions 217-218 |
| 53 | `precare` | varchar | Month Prenatal Care 226 00 No prenatal care \| positions 224-225 |
| 54 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began See footnote \| positions 226-226 |
| 55 | `precare5` | varchar | Month Prenatal Care Began Recode 1 1st to 3rd month \| positions 227-227 |
| 56 | `previs` | varchar | Number of Prenatal Visits (Revised) 00-98 Number of prenatal visits \| positions 238-239 |
| 57 | `previs_rec` | varchar | Number of Prenatal Visits Recode 01 No visits \| positions 242-243 |
| 58 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits See footnote \| positions 244-244 |
| 59 | `wic` | varchar | WIC 252 Y Yes \| positions 251-251 |
| 60 | `f_wic` | varchar | Reporting Flag for WIC 0 Non-Reporting \| positions 252-252 |
| 61 | `cig_0` | varchar | Cigarettes Before Pregnancy 00-97 Number of cigarettes daily \| positions 253-254 |
| 62 | `cig_1` | varchar | Cigarettes 1st Trimester 266 00-97 Number of cigarettes daily \| positions 255-256 |
| 63 | `cig_2` | varchar | Cigarettes 2nd Trimester 267 00-97 Number of cigarettes daily \| positions 257-258 |
| 64 | `cig_3` | varchar | Cigarettes 3rd Trimester 268 00-97 Number of cigarettes daily \| positions 259-260 |
| 65 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode 0 Nonsmoker \| positions 261-261 |
| 66 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode 0 Nonsmoker \| positions 262-262 |
| 67 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode 0 Nonsmoker \| positions 263-263 |
| 68 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode 0 Nonsmoker \| positions 264-264 |
| 69 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy See footnote \| positions 265-265 |
| 70 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester See footnote \| positions 266-266 |
| 71 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester See footnote \| positions 267-267 |
| 72 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester See footnote \| positions 268-268 |
| 73 | `cig_rec` | varchar | Cigarette Recode (Revised) 270 Y Yes \| positions 269-269 |
| 74 | `f_tobaco` | varchar | Reporting Flag for Tobacco use See footnote \| positions 270-270 |
| 75 | `mhtr` | varchar | Mother's Height in Inches 282 30-78 Height in inches \| positions 280-281 |
| 76 | `f_m_ht` | varchar | Reporting Flag for Mother's Height See footnote \| positions 282-282 |
| 77 | `bmi` | varchar | BMI 282 13.0-69.9 Body Mass Index \| positions 283-286 |
| 78 | `bmi_r` | varchar | Body Mass Index Recode 282 1 Underweight <18.5 \| positions 287-287 |
| 79 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode 075-375 Weight in pounds \| positions 292-294 |
| 80 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight See footnote \| positions 295-295 |
| 81 | `dwgt_r` | varchar | Delivery Weight Recode 303 100-400 Weight in pounds \| positions 299-301 |
| 82 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight See footnote \| positions 303-303 |
| 83 | `wtgain` | varchar | Weight Gain 307 00-97 Weight gain in pounds \| positions 304-305 |
| 84 | `wtgain_rec` | varchar | Weight Gain Recode 307 1 Less than 11 pounds \| positions 306-306 |
| 85 | `f_wtgain` | varchar | Reporting Flag for Weight Gain See footnote \| positions 307-307 |
| 86 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes 319 Y Yes \| positions 313-313 |
| 87 | `rf_gdiab` | varchar | Gestational Diabetes 320 N No \| positions 314-314 |
| 88 | `rf_phype` | varchar | Pre-pregnancy Hypertension 321 U Unknown or not stated \| positions 315-315 |
| 89 | `rf_ghype` | varchar | Gestational Hypertension 322 \| positions 316-316 |
| 90 | `rf_ehype` | varchar | Hypertension Eclampsia 323 \| positions 317-317 |
| 91 | `rf_ppb` | varchar | Previous Preterm Birth 324 \| positions 318-318 |
| 92 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes See footnote \| positions 319-319 |
| 93 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 |
| 94 | `f_rf_phype` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 |
| 95 | `f_rf_ghype` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 |
| 96 | `f_rf_ehype` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 |
| 97 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 |
| 98 | `rf_inft` | varchar | Infertility Treatment 328 Y Yes \| positions 325-325 |
| 99 | `rf_drg` | varchar | Fertility Enhancing Drugs 329 Y Yes \| positions 326-326 |
| 100 | `rf_art` | varchar | Asst. Reproductive Technology Y Yes \| positions 327-327 |
| 101 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment See footnote \| positions 328-328 |
| 102 | `f_rf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs See footnote \| positions 329-329 |
| 103 | `f_rf_art` | varchar | Reporting Flag for Reproductive Technology See footnote \| positions 330-330 |
| 104 | `rf_cesar` | varchar | Previous Cesareans 335 Y Yes \| positions 331-331 |
| 105 | `rf_cesarn` | varchar | Number of Previous Cesareans 00 None \| positions 332-333 |
| 106 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean See footnote \| positions 335-335 |
| 107 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans See footnote \| positions 336-336 |
| 108 | `no_risks` | varchar | No Risk Factors Checked 126 1 True \| positions 337-337 |
| 109 | `ip_gon` | varchar | Gonorrhea 348 Y Yes \| positions 343-343 |
| 110 | `ip_syph` | varchar | Syphilis 349 N No \| positions 344-344 |
| 111 | `ip_chlam` | varchar | Chlamydia 350 U Unknown or not stated \| positions 345-345 |
| 112 | `ip_hepb` | varchar | Hepatitis B 351 \| positions 346-346 |
| 113 | `ip_hepc` | varchar | Hepatitis C 352 \| positions 347-347 |
| 114 | `f_ip_gon` | varchar | Reporting Flag for Gonorrhea See footnote \| positions 348-348 |
| 115 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 |
| 116 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 |
| 117 | `f_ip_hepb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 |
| 118 | `f_ip_hepc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 |
| 119 | `no_infec` | varchar | No Infections Checked 126 1 True \| positions 353-353 |
| 120 | `ob_succ` | varchar | Successful External Cephalic Version Y Yes \| positions 360-360 |
| 121 | `ob_fail` | varchar | Failed External Cephalic Version Y Yes \| positions 361-361 |
| 122 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version See footnote \| positions 363-363 |
| 123 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version See footnote \| positions 364-364 |
| 124 | `co_seqnum` | varchar | Cohort Sequence Number xxx,xxx- xxx,xxx \| positions 365-371 |
| 125 | `co_yod` | varchar | Cohort Year of Death 20XX \| positions 372-375 |
| 126 | `ld_indl` | varchar | Induction of Labor 389 Y Yes \| positions 383-383 |
| 127 | `ld_augm` | varchar | Augmentation of Labor 390 N No \| positions 384-384 |
| 128 | `ld_ster` | varchar | Steroids 391 U Unknown or not stated \| positions 385-385 |
| 129 | `ld_antb` | varchar | Antibiotics 392 \| positions 386-386 |
| 130 | `ld_chor` | varchar | Chorioamnionitis 393 \| positions 387-387 |
| 131 | `ld_anes` | varchar | Anesthesia 394 \| positions 388-388 |
| 132 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor See footnote \| positions 389-389 |
| 133 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 |
| 134 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 |
| 135 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 |
| 136 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 |
| 137 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 |
| 138 | `no_lbrdlv` | varchar | No Characteristics of Labor Checked 1 True \| positions 395-395 |
| 139 | `me_pres` | varchar | Fetal Presentation 404 1 Cephalic \| positions 401-401 |
| 140 | `me_rout` | varchar | Final Route & Method of Delivery 1 Spontaneous \| positions 402-402 |
| 141 | `me_trial` | varchar | Trial of Labor Attempted 406 Y Yes \| positions 403-403 |
| 142 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation See footnote \| positions 404-404 |
| 143 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery See footnote \| positions 405-405 |
| 144 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted See footnote \| positions 406-406 |
| 145 | `rdmeth_rec` | varchar | Delivery Method Recode 409 1 Vaginal (excludes vaginal after previous C-section) \| positions 407-407 |
| 146 | `dmeth_rec` | varchar | Delivery Method Recode Combined 1 Vaginal \| positions 408-408 |
| 147 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode See footnote \| positions 409-409 |
| 148 | `mm_mtr` | varchar | Maternal Transfusion 421 Y Yes \| positions 415-415 |
| 149 | `mm_plac` | varchar | Perineal Laceration 422 N No \| positions 416-416 |
| 150 | `mm_rupt` | varchar | Ruptured Uterus 423 U Unknown or not stated \| positions 417-417 |
| 151 | `mm_uhyst` | varchar | Unplanned Hysterectomy 424 \| positions 418-418 |
| 152 | `mm_aicu` | varchar | Admit to Intensive Care 425 \| positions 419-419 |
| 153 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion See footnote \| positions 421-421 |
| 154 | `f_mm_plac` | varchar | PLAC Reporting Flag for Perineal Laceration \| positions 422-422 |
| 155 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 |
| 156 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 |
| 157 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 |
| 158 | `no_mmorb` | varchar | No Maternal Morbidity Checked 1 True \| positions 427-427 |
| 159 | `attend` | varchar | Attendant 1 Doctor of Medicine (MD) \| positions 433-433 |
| 160 | `mtran` | varchar | Mother Transferred 126 Y Yes \| positions 434-434 |
| 161 | `pay` | varchar | Payment Source 437 1 Medicaid \| positions 435-435 |
| 162 | `pay_rec` | varchar | Payment Recode 438 1 Medicaid \| positions 436-436 |
| 163 | `f_pay` | varchar | Reporting Flag for Source of Payment See footnote \| positions 437-437 |
| 164 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode See footnote \| positions 438-438 |
| 165 | `apgar5` | varchar | Five Minute APGAR Score 447 00-10 A score of 0-10 \| positions 444-445 |
| 166 | `apgar5r` | varchar | Five Minute APGAR Recode 1 A score of 0-3 \| positions 446-446 |
| 167 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR See footnote \| positions 447-447 |
| 168 | `apgar10` | varchar | Ten Minute APGAR Score 00-10 A score of 0-10 \| positions 448-449 |
| 169 | `apgar10r` | varchar | Ten Minute APGAR Recode 1 A score of 0-3 \| positions 450-450 |
| 170 | `f_apgar10` | varchar | Reporting Flag for Ten minute APGAR Score See footnote \| positions 451-451 |
| 171 | `dplural` | varchar | Plurality Recode 1 Single \| positions 454-454 |
| 172 | `imp_plur` | varchar | Plurality Imputed Blank Plurality is imputed \| positions 456-456 |
| 173 | `setorder_r` | varchar | Set Order Recode 126 1 1st , 2 2nd, 3 3rd, 4 4th, 5 5th to 16th \| positions 459-459 |
| 174 | `sex` | varchar | Sex of Infant M Male \| positions 475-475 |
| 175 | `imp_sex` | varchar | Imputed Sex Blank Infant Sex not Imputed \| positions 476-476 |
| 176 | `dlmp_mm` | varchar | Last Normal Menses Month 01 January \| positions 477-478 |
| 177 | `dlmp_yy` | varchar | Last Normal Menses Year nnnn Year of last normal menses \| positions 481-484 |
| 178 | `combgst_imp` | varchar | Combined Gestation Imputed Blank Combined Gestation is not imputed \| positions 488-488 |
| 179 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag Blank Clinical Estimate is not used \| positions 489-489 |
| 180 | `combgest` | varchar | Combined Gestation - Detail in Weeks 17-47 17th through 47th week of Gestation \| positions 490-491 |
| 181 | `gestrec10` | varchar | Combined Gestation Recode 10 01 Under 20 weeks \| positions 492-493 |
| 182 | `gestrec3` | varchar | Combined Gestation Recode 3 1 Under 37 weeks \| positions 494-494 |
| 183 | `lmpused` | varchar | Computed (LMP) Gestation Used Flag Blank LMP not used for gestation \| positions 498-498 |
| 184 | `oegest_comb` | varchar | Obstetric Estimate Edited 17-47 Weeks of gestation \| positions 499-500 |
| 185 | `oegest_r10` | varchar | Obstetric Estimate Recode10 01 Under 20 weeks \| positions 501-502 |
| 186 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 1 Under 37 weeks \| positions 503-503 |
| 187 | `bwtr14` | varchar | Birth Weight Recode 14 01 227 - 499 grams \| positions 509-510 |
| 188 | `bwtr4` | varchar | Birth Weight Recode 4 1 227 - 1499 grams \| positions 511-511 |
| 189 | `brthwgt` | varchar | Imputed Birth Weight 0227-8165 Number of grams \| positions 512-515 |
| 190 | `bwtimp` | varchar | Birth Weight Imputed Flag Blank Birth Weight is not imputed \| positions 516-516 |
| 191 | `ab_aven1` | varchar | Assisted Ventilation 524 Y Yes \| positions 517-517 |
| 192 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs 525 N No \| positions 518-518 |
| 193 | `ab_nicu` | varchar | Admission to NICU 526 U Unknown or not stated \| positions 519-519 |
| 194 | `ab_surf` | varchar | Surfactant 527 \| positions 520-520 |
| 195 | `ab_anti` | varchar | Antibiotics 528 \| positions 521-521 |
| 196 | `ab_seiz` | varchar | Seizures 529 \| positions 522-522 |
| 197 | `f_ab_aven1` | varchar | Reporting Flag for Assisted Ventilation See footnote \| positions 524-524 |
| 198 | `f_ab_aven6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 |
| 199 | `f_ab_nicu` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 |
| 200 | `f_ab_surf` | varchar | Reporting Flag for Surfactant \| positions 527-527 |
| 201 | `f_ab_anti` | varchar | Reporting Flag for Antibiotics \| positions 528-528 |
| 202 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 |
| 203 | `no_abnorm` | varchar | No Abnormal Conditions Checked 1 True \| positions 531-531 |
| 204 | `ca_anen` | varchar | Anencephaly 543 Y Yes \| positions 537-537 |
| 205 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida 544 N No \| positions 538-538 |
| 206 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease 545 U Unknown or not stated \| positions 539-539 |
| 207 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia 546 \| positions 540-540 |
| 208 | `ca_omph` | varchar | Omphalocele 547 \| positions 541-541 |
| 209 | `ca_gast` | varchar | Gastroschisis 548 \| positions 542-542 |
| 210 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly See footnote \| positions 543-543 |
| 211 | `f_ca_mnsb` | varchar | Flag for Meningomyelocele/Spina Bifida \| positions 544-544 |
| 212 | `f_ca_cchd` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 |
| 213 | `f_ca_cdh` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 |
| 214 | `f_ca_omph` | varchar | Reporting Flag for Omphalocele \| positions 547-547 |
| 215 | `f_ca_gast` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 |
| 216 | `ca_limb` | varchar | Limb Reduction Defect 555 Y Yes \| positions 549-549 |
| 217 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate 556 N No \| positions 550-550 |
| 218 | `ca_clpal` | varchar | Cleft Palate alone 557 U Unknown or not stated \| positions 551-551 |
| 219 | `ca_down` | varchar | Down Syndrome 558 C Confirmed \| positions 552-552 |
| 220 | `ca_disor` | varchar | Suspected Chromosomal Disorder C Confirmed \| positions 553-553 |
| 221 | `ca_hypo` | varchar | Hypospadias 560 Y Yes, anomaly reported \| positions 554-554 |
| 222 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect See footnote \| positions 555-555 |
| 223 | `f_ca_cleft` | varchar | Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 |
| 224 | `f_ca_clpal` | varchar | Reporting Flag for Cleft Plate Alone \| positions 557-557 |
| 225 | `f_ca_down` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 |
| 226 | `f_ca_disor` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 |
| 227 | `f_ca_hypo` | varchar | Reporting Flag for Hypospadias \| positions 560-560 |
| 228 | `no_congen` | varchar | No Congenital Anomalies Checked 1 True \| positions 561-561 |
| 229 | `itran` | varchar | Infant Transferred 126 Y Yes \| positions 567-567 |
| 230 | `ilive` | varchar | Infant Living at Time of Report Y Yes \| positions 568-568 |
| 231 | `bfed` | varchar | Infant Being Breastfed 570 Y Yes \| positions 569-569 |
| 232 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge See footnote \| positions 570-570 |
| 233 | `ubfacil` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Place of birth; name and position from the 17PE16CO linked User Guide \| positions 1330-1330 |
| 234 | `urf_diab` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diabetes; name and position from the 17PE16CO linked User Guide \| positions 1331-1331 |
| 235 | `urf_chype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Chronic Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1332-1332 |
| 236 | `urf_phype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Prepregnancy Associated Hypertension; name and position from the 17PE16CO linked User Guide \| positions 1333-1333 |
| 237 | `urf_ehype` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Eclampsia; name and position from the 17PE16CO linked User Guide \| positions 1334-1334 |
| 238 | `ume_forc` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Forceps; name and position from the 17PE16CO linked User Guide \| positions 1335-1335 |
| 239 | `ume_vacu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Vacuum; name and position from the 17PE16CO linked User Guide \| positions 1336-1336 |
| 240 | `uob_indu` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Induction of Labor; name and position from the 17PE16CO linked User Guide \| positions 1337-1337 |
| 241 | `uld_bree` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Breech; name and position from the 17PE16CO linked User Guide \| positions 1338-1338 |
| 242 | `uca_anen` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Anencephaly; name and position from the 17PE16CO linked User Guide \| positions 1340-1340 |
| 243 | `uca_spina` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Spina Bifida / Meningocele; name and position from the 17PE16CO linked User Guide \| positions 1341-1341 |
| 244 | `uca_omph` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Omphalocele / Gastroschisis; name and position from the 17PE16CO linked User Guide \| positions 1342-1342 |
| 245 | `uca_clip` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Cleft Lip / Palate; name and position from the 17PE16CO linked User Guide \| positions 1343-1343 |
| 246 | `uca_hern` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Diaphragmatic Hernia; name and position from the 17PE16CO linked User Guide \| positions 1344-1344 |
| 247 | `uca_down` | varchar | Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): Down Syndrome; name and position from the 17PE16CO linked User Guide \| positions 1345-1345 |
| 248 | `flgnd` | varchar | Match Status 1 Record in both files \| positions 1346-1346 |
| 249 | `agedx` | varchar | Age at Death in Days 000 0 days, also includes unknown hours and \| positions 1356-1358 |
| 250 | `ager5x` | varchar | Infant age recode 5 1 Under 1 hour, also includes unknown hours and \| positions 1359-1359 |
| 251 | `ager22x` | varchar | Infant age recode 22 Blank Age 1 year and over or not stated \| positions 1360-1361 |
| 252 | `manner` | varchar | Manner of Death 1 Accident \| positions 1362-1362 |
| 253 | `dispo` | varchar | Method of Disposition B Burial \| positions 1363-1363 |
| 254 | `autopsy` | varchar | Autopsy Y Yes \| positions 1364-1364 |
| 255 | `place` | varchar | Place of injury for causes W00-Y34, except Y06.- 0 Home \| positions 1366-1366 |
| 256 | `ucod` | varchar | ICD Code (10th Revision) \| positions 1368-1371 |
| 257 | `ucodr130` | varchar | 130 Infant Cause Recode \| positions 1373-1375 |
| 258 | `recwt` | varchar | Record Weight for period file 1.0-1.XXXXXX \| positions 1377-1384 |
| 259 | `eanum` | varchar | Number of Entity-Axis Conditions 00-20 Code range \| positions 1387-1388 |
| 260 | `entity` | varchar | Entity-Axis Conditions \| positions 1389-1528 |
| 261 | `ranum` | varchar | Number of Record-Axis Conditions 00-20 Code range \| positions 1531-1532 |
| 262 | `record` | varchar | Record-Axis Conditions \| positions 1533-1632 |
| 263 | `hospd` | varchar | Place of Death and Decendent's Status 1 Hospital, clinic or Medical Center - Inpatient \| positions 1670-1670 |
| 264 | `dweekday` | varchar | Day of Week of Death 1 Sunday \| positions 1671-1671 |
| 265 | `dod_yy` | varchar | Death Year 2023 2023 \| positions 1672-1675 |
| 266 | `dod_mm` | varchar | Month of Death 01 January \| positions 1742-1743 |
| 267 | `_source` | varchar | Source system identifier |
| 268 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 269 | `_source_version` | varchar | Source release/extraction version (partition) |
| 270 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 271 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 272 | `data_year` | integer | Year of the file: birth year (den), death year (num) |

</details>

<a id="nchs__natality_territories"></a>

## `bronze.nchs__natality_territories`

CDC NCHS Natality public-use file, US territories (PR, VI, GU, AS, MP). One row = one birth record; fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_natality.md

- Số dòng: **137.428** · Số cột: 255 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `Nat2020PublicPS.r20210831` (23.484), `Nat2021PS` (23.458), `Nat2022PublicPS.c20230516.r20231002` (23.011), `Nat2023PublicPS.c20240509.r20240724` (22.441), `Nat2024PublicPS.c20250512.r20250709` (22.662), `Nat2025PublicPS.c20260624.r20260926` (22.372)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `dob_yy` | varchar | Birth Year \| positions 9-12 \| years 2016-2025 |
| 2 | `dob_mm` | varchar | Birth Month \| positions 13-14 \| years 2016-2025 |
| 3 | `dob_tt` | varchar | Time of Birth \| positions 19-22 \| years 2016-2025 |
| 4 | `dob_wk` | varchar | Birth Day of Week \| positions 23-23 \| years 2016-2025 |
| 5 | `octerr` | varchar | Mother's Occurrence Territory/Possession \| positions 24-25 \| years 2016-2025 |
| 6 | `ocntyfips` | varchar | Occurrence FIPS County \| positions 28-30 \| years 2016-2025 |
| 7 | `ocntypop` | varchar | Occurrence County Pop \| positions 31-31 \| years 2016-2025 |
| 8 | `bfacil` | varchar | Birth Place \| positions 32-32 \| years 2016-2025 |
| 9 | `f_bfacil` | varchar | Reporting Flag for Birth Place \| positions 33-33 \| years 2022-2025 |
| 10 | `f_facility` | varchar | Reporting Flag for Birth Place \| positions 33-33 \| years 2016-2021 |
| 11 | `bfacil3` | varchar | Birth Place Recode \| positions 50-50 \| years 2016-2025 |
| 12 | `mage_impflg` | varchar | Mother's Age Imputed \| positions 73-73 \| years 2016-2025 |
| 13 | `mage_repflg` | varchar | Reported Age of Mother Used Flag \| positions 74-74 \| years 2016-2025 |
| 14 | `mager` | varchar | Mother's Single Years of Age \| positions 75-76 \| years 2016-2025 |
| 15 | `mager14` | varchar | Mother's Age Recode 14 \| positions 77-78 \| years 2016-2025 |
| 16 | `mager9` | varchar | Mother's Age Recode 9 \| positions 79-79 \| years 2016-2025 |
| 17 | `mbcntry` | varchar | Mother's Birth Country \| positions 80-81 \| years 2016-2025 |
| 18 | `mbstate_rec` | varchar | Mother's Nativity \| positions 84-84 \| years 2016-2025 |
| 19 | `mrcntry` | varchar | Mother's Residence Country \| positions 85-86 \| years 2016-2024 |
| 20 | `mrterr` | varchar | Mother's Residence Territory \| positions 89-90 \| years 2016-2025 |
| 21 | `rcnty` | varchar | Residence FIPS county \| positions 91-93 \| years 2016-2025 |
| 22 | `rcnty_pop` | varchar | Population of Residence County \| positions 99-99 \| years 2016-2025 |
| 23 | `rcity_pop` | varchar | Population of Residence City \| positions 100-100 \| years 2016-2024 |
| 24 | `rectype` | varchar | Record Type \| positions 103-103 \| years 2016-2025 |
| 25 | `restatus` | varchar | Residence Status \| positions 104-104 \| years 2016-2025 |
| 26 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 \| years 2016-2025 |
| 27 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 \| years 2016-2025 |
| 28 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 \| years 2016-2025 |
| 29 | `mbrace` | varchar | Bridged Race Mother \| positions 110-110 \| years 2016-2019 |
| 30 | `mraceimp` | varchar | Mother's Race Imputed Flag \| positions 111-111 \| years 2016-2025 |
| 31 | `mhispx` | varchar | Mother's Hispanic Origin \| positions 112-112 \| years 2018-2025 |
| 32 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode \| positions 115-115 \| years 2016-2025 |
| 33 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin \| positions 116-116 \| years 2016-2025 |
| 34 | `mracehisp` | varchar | Mother's Race/Hispanic Origin \| positions 117-117 \| years 2016-2025 |
| 35 | `mar_p` | varchar | Paternity Acknowledged \| positions 119-119 \| years 2016-2025 |
| 36 | `dmar` | varchar | Marital Status \| positions 120-120 \| years 2016-2025 |
| 37 | `mar_imp` | varchar | Mother's Marital Status Imputed \| positions 121-121 \| years 2016-2025 |
| 38 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged \| positions 123-123 \| years 2016-2025 |
| 39 | `meduc` | varchar | Mother's Education \| positions 124-124 \| years 2016-2025 |
| 40 | `f_meduc` | varchar | Reporting Flag for Education of Mother \| positions 126-126 \| years 2016-2025 |
| 41 | `f_mbcntry` | varchar | Reporting Flag for Mother's Birth Country \| positions 127-127 \| years 2025-2025 |
| 42 | `fagerpt_flg` | varchar | Father's Reported Age Used \| positions 142-142 \| years 2016-2025 |
| 43 | `fagecomb` | varchar | Father's Combined Age \| positions 147-148 \| years 2016-2025 |
| 44 | `fagerec11` | varchar | Father's Age Recode 11 \| positions 149-150 \| years 2016-2025 |
| 45 | `frace31` | varchar | Father's Race Recode 31 \| positions 151-152 \| years 2016-2025 |
| 46 | `frace6` | varchar | Father's Race Recode 6 \| positions 153-153 \| years 2016-2025 |
| 47 | `frace15` | varchar | Father's Race Recode 15 \| positions 154-155 \| years 2016-2025 |
| 48 | `fbrace` | varchar | Bridged Race Father \| positions 156-156 \| years 2016-2016 |
| 49 | `fhispx` | varchar | Father's Hispanic Origin \| positions 159-159 \| years 2018-2025 |
| 50 | `fhisp_r` | varchar | Father's Hispanic Origin Recode \| positions 160-160 \| years 2016-2025 |
| 51 | `f_fhisp` | varchar | Reporting Flag for Father's Origin \| positions 161-161 \| years 2016-2025 |
| 52 | `fracehisp` | varchar | Father's Race/Hispanic Origin \| positions 162-162 \| years 2016-2025 |
| 53 | `feduc` | varchar | Father's Education \| positions 163-163 \| years 2016-2025 |
| 54 | `f_feduc` | varchar | Reporting Flag for Education of Father \| positions 165-165 \| years 2017-2025 |
| 55 | `priorlive` | varchar | Prior Births Now Living \| positions 171-172 \| years 2016-2025 |
| 56 | `priordead` | varchar | Prior Births Now Dead \| positions 173-174 \| years 2016-2025 |
| 57 | `priorterm` | varchar | Prior Other Terminations \| positions 175-176 \| years 2016-2025 |
| 58 | `lbo_rec` | varchar | Live Birth Order Recode \| positions 179-179 \| years 2016-2025 |
| 59 | `tbo_rec` | varchar | Total Birth Order Recode \| positions 182-182 \| years 2016-2025 |
| 60 | `illb_r` | varchar | Interval Since Last Live Birth Recode \| positions 198-200 \| years 2016-2025 |
| 61 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 \| positions 201-202 \| years 2016-2025 |
| 62 | `ilop_r` | varchar | Interval Since Last Other Pregnancy Recode \| positions 206-208 \| years 2016-2025 |
| 63 | `ilop_r11` | varchar | Interval Since Last Other Pregnancy Recode 11 \| positions 209-210 \| years 2016-2025 |
| 64 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode \| positions 214-216 \| years 2016-2025 |
| 65 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 \| positions 217-218 \| years 2016-2025 |
| 66 | `f_otno` | varchar | Reporting Flag for Prior Other Terminations \| positions 219-219 \| years 2025-2025 |
| 67 | `f_tbo` | varchar | Reporting Flag for Total Birth Order \| positions 220-220 \| years 2025-2025 |
| 68 | `f_iloo` | varchar | Reporting Flag for Interval Since Last Other Outcome \| positions 221-221 \| years 2025-2025 |
| 69 | `f_ilp` | varchar | Reporting Flag for Interval Since Last Pregnancy \| positions 222-222 \| years 2025-2025 |
| 70 | `precare` | varchar | Month Prenatal Care Began \| positions 224-225 \| years 2016-2025 |
| 71 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began \| positions 226-226 \| years 2016-2025 |
| 72 | `precare5` | varchar | Month Prenatal Care Began Recode \| positions 227-227 \| years 2016-2025 |
| 73 | `previs` | varchar | Number of Prenatal Visits \| positions 238-239 \| years 2016-2025 |
| 74 | `previs_rec` | varchar | Number of Prenatal Visits Recode \| positions 242-243 \| years 2016-2025 |
| 75 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits \| positions 244-244 \| years 2016-2025 |
| 76 | `wic` | varchar | WIC \| positions 251-251 \| years 2016-2025 |
| 77 | `f_wic` | varchar | Reporting Flag for WIC \| positions 252-252 \| years 2016-2025 |
| 78 | `cig_0` | varchar | Cigarettes Before Pregnancy \| positions 253-254 \| years 2016-2025 |
| 79 | `cig_1` | varchar | Cigarettes 1st Trimester \| positions 255-256 \| years 2016-2025 |
| 80 | `cig_2` | varchar | Cigarettes 2nd Trimester \| positions 257-258 \| years 2016-2025 |
| 81 | `cig_3` | varchar | Cigarettes 3rd Trimester \| positions 259-260 \| years 2016-2025 |
| 82 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode \| positions 261-261 \| years 2016-2025 |
| 83 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode \| positions 262-262 \| years 2016-2025 |
| 84 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode \| positions 263-263 \| years 2016-2025 |
| 85 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode \| positions 264-264 \| years 2016-2025 |
| 86 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy \| positions 265-265 \| years 2016-2025 |
| 87 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester \| positions 266-266 \| years 2016-2025 |
| 88 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester \| positions 267-267 \| years 2016-2025 |
| 89 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester \| positions 268-268 \| years 2016-2025 |
| 90 | `cig_rec` | varchar | Cigarette Recode \| positions 269-269 \| years 2016-2025 |
| 91 | `f_tobaco` | varchar | Reporting Flag for Tobacco use \| positions 270-270 \| years 2016-2025 |
| 92 | `m_ht_in` | varchar | Mother's Height in Total Inches \| positions 280-281 \| years 2016-2025 |
| 93 | `f_m_ht` | varchar | Reporting Flag for Mother's Height \| positions 282-282 \| years 2016-2025 |
| 94 | `bmi` | varchar | Body Mass Index \| positions 283-286 \| years 2016-2025 |
| 95 | `bmi_r` | varchar | Body Mass Index Recode \| positions 287-287 \| years 2016-2025 |
| 96 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode \| positions 292-294 \| years 2016-2025 |
| 97 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight \| positions 295-295 \| years 2016-2025 |
| 98 | `dwgt_r` | varchar | Delivery Weight Recode \| positions 299-301 \| years 2016-2025 |
| 99 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight \| positions 303-303 \| years 2016-2025 |
| 100 | `wtgain` | varchar | Weight Gain \| positions 304-305 \| years 2016-2025 |
| 101 | `wtgain_rec` | varchar | Weight Gain Recode \| positions 306-306 \| years 2016-2025 |
| 102 | `f_wtgain` | varchar | Reporting Flag for Weight Gain \| positions 307-307 \| years 2016-2025 |
| 103 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes \| positions 313-313 \| years 2016-2025 |
| 104 | `rf_gdiab` | varchar | Gestational Diabetes \| positions 314-314 \| years 2016-2025 |
| 105 | `rf_phype` | varchar | Pre-pregnancy Hypertension \| positions 315-315 \| years 2016-2025 |
| 106 | `rf_ghype` | varchar | Gestational Hypertension \| positions 316-316 \| years 2016-2025 |
| 107 | `rf_ehype` | varchar | Hypertension Eclampsia \| positions 317-317 \| years 2016-2025 |
| 108 | `rf_ppterm` | varchar | Previous Preterm Birth \| positions 318-318 \| years 2016-2025 |
| 109 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes \| positions 319-319 \| years 2016-2025 |
| 110 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 \| years 2016-2025 |
| 111 | `f_rf_phyper` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 \| years 2016-2025 |
| 112 | `f_rf_ghyper` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 \| years 2016-2025 |
| 113 | `f_rf_eclamp` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 \| years 2016-2025 |
| 114 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 \| years 2016-2025 |
| 115 | `rf_inftr` | varchar | Infertility Treatment Used \| positions 325-325 \| years 2016-2025 |
| 116 | `rf_fedrg` | varchar | Fertility Enhancing Drugs \| positions 326-326 \| years 2016-2025 |
| 117 | `rf_artec` | varchar | Asst. Reproductive Technology \| positions 327-327 \| years 2016-2025 |
| 118 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment \| positions 328-328 \| years 2016-2025 |
| 119 | `f_rf_inf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs \| positions 329-329 \| years 2016-2025 |
| 120 | `f_rf_inf_art` | varchar | Reporting Flag for Reproductive Technology \| positions 330-330 \| years 2016-2025 |
| 121 | `rf_cesar` | varchar | Previous Cesarean \| positions 331-331 \| years 2016-2025 |
| 122 | `rf_cesarn` | varchar | Number of Previous Cesareans \| positions 332-333 \| years 2016-2025 |
| 123 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean \| positions 335-335 \| years 2016-2025 |
| 124 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans \| positions 336-336 \| years 2016-2025 |
| 125 | `no_risks` | varchar | No Risk Factors Reported \| positions 337-337 \| years 2016-2025 |
| 126 | `ip_gon` | varchar | Gonorrhea \| positions 343-343 \| years 2016-2025 |
| 127 | `ip_syph` | varchar | Syphilis \| positions 344-344 \| years 2016-2025 |
| 128 | `ip_chlam` | varchar | Chlamydia \| positions 345-345 \| years 2016-2025 |
| 129 | `ip_hepb` | varchar | Hepatitis B \| positions 346-346 \| years 2016-2025 |
| 130 | `ip_hepc` | varchar | Hepatitis C \| positions 347-347 \| years 2016-2025 |
| 131 | `f_ip_gonor` | varchar | Reporting Flag for Gonorrhea \| positions 348-348 \| years 2016-2025 |
| 132 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 \| years 2016-2025 |
| 133 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 \| years 2016-2025 |
| 134 | `f_ip_hepatb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 \| years 2016-2025 |
| 135 | `f_ip_hepatc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 \| years 2016-2025 |
| 136 | `no_infec` | varchar | No Infections Reported \| positions 353-353 \| years 2016-2025 |
| 137 | `ob_ecvs` | varchar | Successful External Cephalic Version \| positions 360-360 \| years 2016-2025 |
| 138 | `ob_ecvf` | varchar | Failed External Cephalic Version \| positions 361-361 \| years 2016-2025 |
| 139 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version \| positions 363-363 \| years 2016-2025 |
| 140 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version \| positions 364-364 \| years 2016-2025 |
| 141 | `ld_indl` | varchar | Induction of Labor \| positions 383-383 \| years 2016-2025 |
| 142 | `ld_augm` | varchar | Augmentation of Labor \| positions 384-384 \| years 2016-2025 |
| 143 | `ld_ster` | varchar | Steroids \| positions 385-385 \| years 2016-2025 |
| 144 | `ld_antb` | varchar | Antibiotics \| positions 386-386 \| years 2016-2025 |
| 145 | `ld_chor` | varchar | Chorioamnionitis \| positions 387-387 \| years 2016-2025 |
| 146 | `ld_anes` | varchar | Anesthesia \| positions 388-388 \| years 2016-2025 |
| 147 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor \| positions 389-389 \| years 2016-2025 |
| 148 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 \| years 2016-2025 |
| 149 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 \| years 2016-2025 |
| 150 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 \| years 2016-2025 |
| 151 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 \| years 2016-2025 |
| 152 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 \| years 2016-2025 |
| 153 | `no_lbrdlv` | varchar | No Characteristics of Labor Reported \| positions 395-395 \| years 2016-2025 |
| 154 | `me_pres` | varchar | Fetal Presentation at Delivery \| positions 401-401 \| years 2016-2025 |
| 155 | `me_rout` | varchar | Final Route & Method of Delivery \| positions 402-402 \| years 2016-2025 |
| 156 | `me_trial` | varchar | Trial of Labor Attempted (if cesarean) \| positions 403-403 \| years 2016-2025 |
| 157 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation \| positions 404-404 \| years 2016-2025 |
| 158 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery \| positions 405-405 \| years 2016-2025 |
| 159 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted \| positions 406-406 \| years 2016-2025 |
| 160 | `rdmeth_rec` | varchar | Delivery Method Recode (detailed) \| positions 407-407 \| years 2016-2025 |
| 161 | `dmeth_rec` | varchar | Delivery Method Recode \| positions 408-408 \| years 2016-2025 |
| 162 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode \| positions 409-409 \| years 2016-2025 |
| 163 | `mm_mtr` | varchar | Maternal Transfusion \| positions 415-415 \| years 2016-2025 |
| 164 | `mm_plac` | varchar | Perineal Laceration \| positions 416-416 \| years 2016-2025 |
| 165 | `mm_rupt` | varchar | Ruptured Uterus \| positions 417-417 \| years 2016-2025 |
| 166 | `mm_uhyst` | varchar | Unplanned Hysterectomy \| positions 418-418 \| years 2016-2025 |
| 167 | `mm_aicu` | varchar | Admit to Intensive Care \| positions 419-419 \| years 2016-2025 |
| 168 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion \| positions 421-421 \| years 2016-2025 |
| 169 | `f_mm_plac` | varchar | Reporting Flag for Perineal Laceration \| positions 422-422 \| years 2016-2025 |
| 170 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 \| years 2016-2025 |
| 171 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 \| years 2016-2025 |
| 172 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 \| years 2016-2025 |
| 173 | `no_mmorb` | varchar | No Maternal Morbidity Reported \| positions 427-427 \| years 2016-2025 |
| 174 | `attend` | varchar | Attendant at Birth \| positions 433-433 \| years 2016-2025 |
| 175 | `mtran` | varchar | Mother Transferred \| positions 434-434 \| years 2016-2025 |
| 176 | `pay` | varchar | Payment Source for Delivery \| positions 435-435 \| years 2016-2025 |
| 177 | `pay_rec` | varchar | Payment Recode \| positions 436-436 \| years 2016-2025 |
| 178 | `f_pay` | varchar | Reporting Flag for Source of Payment \| positions 437-437 \| years 2016-2025 |
| 179 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode \| positions 438-438 \| years 2016-2025 |
| 180 | `f_attend` | varchar | Reporting Flag for Attendant \| positions 439-439 \| years 2025-2025 |
| 181 | `apgar5` | varchar | Five Minute APGAR Score \| positions 444-445 \| years 2016-2025 |
| 182 | `apgar5r` | varchar | Five Minute APGAR Recode \| positions 446-446 \| years 2016-2025 |
| 183 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR \| positions 447-447 \| years 2016-2025 |
| 184 | `apgar10` | varchar | Ten Minute APGAR Score \| positions 448-449 \| years 2016-2025 |
| 185 | `apgar10r` | varchar | Ten Minute APGAR Recode \| positions 450-450 \| years 2016-2025 |
| 186 | `dplural` | varchar | Plurality Recode \| positions 454-454 \| years 2016-2025 |
| 187 | `imp_plur` | varchar | Plurality Imputed \| positions 456-456 \| years 2016-2025 |
| 188 | `setorder_r` | varchar | Set Order Recode \| positions 459-459 \| years 2016-2025 |
| 189 | `sex` | varchar | Sex of Infant \| positions 475-475 \| years 2016-2025 |
| 190 | `imp_sex` | varchar | Imputed Sex \| positions 476-476 \| years 2016-2025 |
| 191 | `dlmp_mm` | varchar | Last Normal Menses Month \| positions 477-478 \| years 2016-2025 |
| 192 | `dlmp_yy` | varchar | Last Normal Menses Year \| positions 481-484 \| years 2016-2025 |
| 193 | `compgst_imp` | varchar | Combined Gestation Imputation Flag \| positions 488-488 \| years 2016-2025 |
| 194 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag \| positions 489-489 \| years 2016-2025 |
| 195 | `combgest` | varchar | Combined Gestation - Detail in Weeks \| positions 490-491 \| years 2016-2025 |
| 196 | `gestrec10` | varchar | Combined Gestation Recode 10 \| positions 492-493 \| years 2016-2025 |
| 197 | `gestrec3` | varchar | Combined Gestation Recode 3 \| positions 494-494 \| years 2016-2025 |
| 198 | `lmpused` | varchar | Combined Gestation Used Flag \| positions 498-498 \| years 2016-2025 |
| 199 | `oegest_comb` | varchar | Obstetric Estimate Edited \| positions 499-500 \| years 2016-2025 |
| 200 | `oegest_r10` | varchar | Obstetric Estimate Recode10 \| positions 501-502 \| years 2016-2025 |
| 201 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 \| positions 503-503 \| years 2016-2025 |
| 202 | `dbwt` | varchar | Birth Weight - Detail in Grams (Edited) \| positions 504-507 \| years 2016-2025 |
| 203 | `bwtr12` | varchar | Birth Weight Recode 12 \| positions 509-510 \| years 2016-2025 |
| 204 | `bwtr4` | varchar | Birth Weight Recode 4 \| positions 511-511 \| years 2016-2025 |
| 205 | `f_lmpyy` | varchar | Reporting Flag for Date of Last Normal Menses Year \| positions 512-512 \| years 2025-2025 |
| 206 | `ab_aven1` | varchar | Assisted Ventilation (immediately) \| positions 517-517 \| years 2016-2025 |
| 207 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs \| positions 518-518 \| years 2016-2025 |
| 208 | `ab_nicu` | varchar | Admission to NICU \| positions 519-519 \| years 2016-2025 |
| 209 | `ab_surf` | varchar | Surfactant \| positions 520-520 \| years 2016-2025 |
| 210 | `ab_anti` | varchar | Antibiotics for Newborn \| positions 521-521 \| years 2016-2025 |
| 211 | `ab_seiz` | varchar | Seizures \| positions 522-522 \| years 2016-2025 |
| 212 | `f_ab_vent` | varchar | Reporting Flag for Assisted Ventilation (immediately) \| positions 524-524 \| years 2016-2025 |
| 213 | `f_ab_vent6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 \| years 2016-2025 |
| 214 | `f_ab_niuc` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 \| years 2016-2025 |
| 215 | `f_ab_surfac` | varchar | Reporting Flag for Surfactant \| positions 527-527 \| years 2016-2025 |
| 216 | `f_ab_antibio` | varchar | Reporting Flag for Antibiotics \| positions 528-528 \| years 2016-2025 |
| 217 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 \| years 2016-2025 |
| 218 | `no_abnorm` | varchar | No Abnormal Conditions Checked \| positions 531-531 \| years 2016-2025 |
| 219 | `ca_anen` | varchar | Anencephaly \| positions 537-537 \| years 2016-2025 |
| 220 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida \| positions 538-538 \| years 2016-2025 |
| 221 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease \| positions 539-539 \| years 2016-2025 |
| 222 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia \| positions 540-540 \| years 2016-2025 |
| 223 | `ca_omph` | varchar | Omphalocele \| positions 541-541 \| years 2016-2025 |
| 224 | `ca_gast` | varchar | Gastroschisis \| positions 542-542 \| years 2016-2025 |
| 225 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly \| positions 543-543 \| years 2016-2025 |
| 226 | `f_ca_menin` | varchar | Reporting Flag for Meningomyelocele/Spina Bifida \| positions 544-544 \| years 2016-2025 |
| 227 | `f_ca_heart` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 \| years 2016-2025 |
| 228 | `f_ca_hernia` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 \| years 2016-2025 |
| 229 | `f_ca_ompha` | varchar | Reporting Flag for Omphalocele \| positions 547-547 \| years 2016-2025 |
| 230 | `f_ca_gastro` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 \| years 2016-2025 |
| 231 | `ca_limb` | varchar | Limb Reduction Defect \| positions 549-549 \| years 2016-2025 |
| 232 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate \| positions 550-550 \| years 2016-2025 |
| 233 | `ca_clpal` | varchar | Cleft Palate alone \| positions 551-551 \| years 2016-2025 |
| 234 | `ca_down` | varchar | Down Syndrome \| positions 552-552 \| years 2016-2025 |
| 235 | `ca_disor` | varchar | Suspected Chromosomal Disorder \| positions 553-553 \| years 2016-2025 |
| 236 | `ca_hypo` | varchar | Hypospadias \| positions 554-554 \| years 2016-2025 |
| 237 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect \| positions 555-555 \| years 2016-2025 |
| 238 | `f_ca_cleftlp` | varchar | Reporting Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 \| years 2016-2025 |
| 239 | `f_ca_cleft` | varchar | Reporting Flag for Cleft Palate Alone \| positions 557-557 \| years 2016-2025 |
| 240 | `f_ca_downs` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 \| years 2016-2025 |
| 241 | `f_ca_chrom` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 \| years 2016-2025 |
| 242 | `f_ca_hypos` | varchar | Reporting Flag for Hypospadias \| positions 560-560 \| years 2016-2025 |
| 243 | `no_congen` | varchar | No Congenital Anomalies Checked \| positions 561-561 \| years 2016-2025 |
| 244 | `itran` | varchar | Infant Transferred \| positions 567-567 \| years 2016-2025 |
| 245 | `ilive` | varchar | Infant Living at Time of Report \| positions 568-568 \| years 2016-2025 |
| 246 | `bfed` | varchar | Infant Breastfed at Discharge \| positions 569-569 \| years 2016-2025 |
| 247 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge \| positions 570-570 \| years 2016-2025 |
| 248 | `_source` | varchar | Source system identifier |
| 249 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 250 | `_source_version` | varchar | Source release/extraction version (partition) |
| 251 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 252 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 253 | `data_year` | integer | Data year of the NCHS file (partition) |
| 254 | `undoc_451` | varchar | Undocumented (User Guide: filler 451-453). Always '1' in the 2025 US file; position follows APGAR10R like F_APGAR5 follows APGAR5R - probably the reporting flag for the ten-minute APGAR, not confirmed by NCHS \| positions 451-451 \| years 2025-2025 |
| 255 | `undoc_513` | varchar | Undocumented (User Guide: filler 513-516), but DLMP_MM says 'Use reporting flag in field 513'; values 0/1 - reporting flag for Last Normal Menses Month \| positions 513-513 \| years 2025-2025 |

</details>

<a id="nchs__natality_us"></a>

## `bronze.nchs__natality_us`

CDC NCHS Natality public-use file, United States (50 states + DC). One row = one birth record; fixed-width fields cut by layout, original codes as untrimmed strings. Docs: docs/sources/nchs_natality.md

- Số dòng: **21.829.290** · Số cột: 255 · Partition: `data_year`
- Theo `_source_version` (kỳ nạp, số dòng): `Nat2020PublicUS.c20210506.r20210812` (3.619.826), `Nat2021US` (3.669.928), `Nat2022PublicUS.c20230504.r20230822` (3.676.029), `Nat2023PublicUS.c20240509.r20240724` (3.605.081), `Nat2024PublicUS.c20250512.r20250708` (3.638.436), `Nat2025PublicUS.c20260624.r20260922` (3.619.990)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `dob_yy` | varchar | Birth Year \| positions 9-12 \| years 2016-2025 |
| 2 | `dob_mm` | varchar | Birth Month \| positions 13-14 \| years 2016-2025 |
| 3 | `dob_tt` | varchar | Time of Birth \| positions 19-22 \| years 2016-2025 |
| 4 | `dob_wk` | varchar | Birth Day of Week \| positions 23-23 \| years 2016-2025 |
| 5 | `octerr` | varchar | Mother's Occurrence Territory/Possession \| positions 24-25 \| years 2016-2025 |
| 6 | `ocntyfips` | varchar | Occurrence FIPS County \| positions 28-30 \| years 2016-2025 |
| 7 | `ocntypop` | varchar | Occurrence County Pop \| positions 31-31 \| years 2016-2025 |
| 8 | `bfacil` | varchar | Birth Place \| positions 32-32 \| years 2016-2025 |
| 9 | `f_bfacil` | varchar | Reporting Flag for Birth Place \| positions 33-33 \| years 2022-2025 |
| 10 | `f_facility` | varchar | Reporting Flag for Birth Place \| positions 33-33 \| years 2016-2021 |
| 11 | `bfacil3` | varchar | Birth Place Recode \| positions 50-50 \| years 2016-2025 |
| 12 | `mage_impflg` | varchar | Mother's Age Imputed \| positions 73-73 \| years 2016-2025 |
| 13 | `mage_repflg` | varchar | Reported Age of Mother Used Flag \| positions 74-74 \| years 2016-2025 |
| 14 | `mager` | varchar | Mother's Single Years of Age \| positions 75-76 \| years 2016-2025 |
| 15 | `mager14` | varchar | Mother's Age Recode 14 \| positions 77-78 \| years 2016-2025 |
| 16 | `mager9` | varchar | Mother's Age Recode 9 \| positions 79-79 \| years 2016-2025 |
| 17 | `mbcntry` | varchar | Mother's Birth Country \| positions 80-81 \| years 2016-2025 |
| 18 | `mbstate_rec` | varchar | Mother's Nativity \| positions 84-84 \| years 2016-2025 |
| 19 | `mrcntry` | varchar | Mother's Residence Country \| positions 85-86 \| years 2016-2024 |
| 20 | `mrterr` | varchar | Mother's Residence Territory \| positions 89-90 \| years 2016-2025 |
| 21 | `rcnty` | varchar | Residence FIPS county \| positions 91-93 \| years 2016-2025 |
| 22 | `rcnty_pop` | varchar | Population of Residence County \| positions 99-99 \| years 2016-2025 |
| 23 | `rcity_pop` | varchar | Population of Residence City \| positions 100-100 \| years 2016-2024 |
| 24 | `rectype` | varchar | Record Type \| positions 103-103 \| years 2016-2025 |
| 25 | `restatus` | varchar | Residence Status \| positions 104-104 \| years 2016-2025 |
| 26 | `mrace31` | varchar | Mother's Race Recode 31 \| positions 105-106 \| years 2016-2025 |
| 27 | `mrace6` | varchar | Mother's Race Recode 6 \| positions 107-107 \| years 2016-2025 |
| 28 | `mrace15` | varchar | Mother's Race Recode 15 \| positions 108-109 \| years 2016-2025 |
| 29 | `mbrace` | varchar | Bridged Race Mother \| positions 110-110 \| years 2016-2019 |
| 30 | `mraceimp` | varchar | Mother's Race Imputed Flag \| positions 111-111 \| years 2016-2025 |
| 31 | `mhispx` | varchar | Mother's Hispanic Origin \| positions 112-112 \| years 2018-2025 |
| 32 | `mhisp_r` | varchar | Mother's Hispanic Origin Recode \| positions 115-115 \| years 2016-2025 |
| 33 | `f_mhisp` | varchar | Reporting Flag for Mother's Origin \| positions 116-116 \| years 2016-2025 |
| 34 | `mracehisp` | varchar | Mother's Race/Hispanic Origin \| positions 117-117 \| years 2016-2025 |
| 35 | `mar_p` | varchar | Paternity Acknowledged \| positions 119-119 \| years 2016-2025 |
| 36 | `dmar` | varchar | Marital Status \| positions 120-120 \| years 2016-2025 |
| 37 | `mar_imp` | varchar | Mother's Marital Status Imputed \| positions 121-121 \| years 2016-2025 |
| 38 | `f_mar_p` | varchar | Reporting Flag for Paternity Acknowledged \| positions 123-123 \| years 2016-2025 |
| 39 | `meduc` | varchar | Mother's Education \| positions 124-124 \| years 2016-2025 |
| 40 | `f_meduc` | varchar | Reporting Flag for Education of Mother \| positions 126-126 \| years 2016-2025 |
| 41 | `f_mbcntry` | varchar | Reporting Flag for Mother's Birth Country \| positions 127-127 \| years 2025-2025 |
| 42 | `fagerpt_flg` | varchar | Father's Reported Age Used \| positions 142-142 \| years 2016-2025 |
| 43 | `fagecomb` | varchar | Father's Combined Age \| positions 147-148 \| years 2016-2025 |
| 44 | `fagerec11` | varchar | Father's Age Recode 11 \| positions 149-150 \| years 2016-2025 |
| 45 | `frace31` | varchar | Father's Race Recode 31 \| positions 151-152 \| years 2016-2025 |
| 46 | `frace6` | varchar | Father's Race Recode 6 \| positions 153-153 \| years 2016-2025 |
| 47 | `frace15` | varchar | Father's Race Recode 15 \| positions 154-155 \| years 2016-2025 |
| 48 | `fbrace` | varchar | Bridged Race Father \| positions 156-156 \| years 2016-2016 |
| 49 | `fhispx` | varchar | Father's Hispanic Origin \| positions 159-159 \| years 2018-2025 |
| 50 | `fhisp_r` | varchar | Father's Hispanic Origin Recode \| positions 160-160 \| years 2016-2025 |
| 51 | `f_fhisp` | varchar | Reporting Flag for Father's Origin \| positions 161-161 \| years 2016-2025 |
| 52 | `fracehisp` | varchar | Father's Race/Hispanic Origin \| positions 162-162 \| years 2016-2025 |
| 53 | `feduc` | varchar | Father's Education \| positions 163-163 \| years 2016-2025 |
| 54 | `f_feduc` | varchar | Reporting Flag for Education of Father \| positions 165-165 \| years 2017-2025 |
| 55 | `priorlive` | varchar | Prior Births Now Living \| positions 171-172 \| years 2016-2025 |
| 56 | `priordead` | varchar | Prior Births Now Dead \| positions 173-174 \| years 2016-2025 |
| 57 | `priorterm` | varchar | Prior Other Terminations \| positions 175-176 \| years 2016-2025 |
| 58 | `lbo_rec` | varchar | Live Birth Order Recode \| positions 179-179 \| years 2016-2025 |
| 59 | `tbo_rec` | varchar | Total Birth Order Recode \| positions 182-182 \| years 2016-2025 |
| 60 | `illb_r` | varchar | Interval Since Last Live Birth Recode \| positions 198-200 \| years 2016-2025 |
| 61 | `illb_r11` | varchar | Interval Since Last Live Birth Recode 11 \| positions 201-202 \| years 2016-2025 |
| 62 | `ilop_r` | varchar | Interval Since Last Other Pregnancy Recode \| positions 206-208 \| years 2016-2025 |
| 63 | `ilop_r11` | varchar | Interval Since Last Other Pregnancy Recode 11 \| positions 209-210 \| years 2016-2025 |
| 64 | `ilp_r` | varchar | Interval Since Last Pregnancy Recode \| positions 214-216 \| years 2016-2025 |
| 65 | `ilp_r11` | varchar | Interval Since Last Pregnancy Recode 11 \| positions 217-218 \| years 2016-2025 |
| 66 | `f_otno` | varchar | Reporting Flag for Prior Other Terminations \| positions 219-219 \| years 2025-2025 |
| 67 | `f_tbo` | varchar | Reporting Flag for Total Birth Order \| positions 220-220 \| years 2025-2025 |
| 68 | `f_iloo` | varchar | Reporting Flag for Interval Since Last Other Outcome \| positions 221-221 \| years 2025-2025 |
| 69 | `f_ilp` | varchar | Reporting Flag for Interval Since Last Pregnancy \| positions 222-222 \| years 2025-2025 |
| 70 | `precare` | varchar | Month Prenatal Care Began \| positions 224-225 \| years 2016-2025 |
| 71 | `f_mpcb` | varchar | Reporting Flag for Month Prenatal Care Began \| positions 226-226 \| years 2016-2025 |
| 72 | `precare5` | varchar | Month Prenatal Care Began Recode \| positions 227-227 \| years 2016-2025 |
| 73 | `previs` | varchar | Number of Prenatal Visits \| positions 238-239 \| years 2016-2025 |
| 74 | `previs_rec` | varchar | Number of Prenatal Visits Recode \| positions 242-243 \| years 2016-2025 |
| 75 | `f_tpcv` | varchar | Reporting Flag for Total Prenatal Care Visits \| positions 244-244 \| years 2016-2025 |
| 76 | `wic` | varchar | WIC \| positions 251-251 \| years 2016-2025 |
| 77 | `f_wic` | varchar | Reporting Flag for WIC \| positions 252-252 \| years 2016-2025 |
| 78 | `cig_0` | varchar | Cigarettes Before Pregnancy \| positions 253-254 \| years 2016-2025 |
| 79 | `cig_1` | varchar | Cigarettes 1st Trimester \| positions 255-256 \| years 2016-2025 |
| 80 | `cig_2` | varchar | Cigarettes 2nd Trimester \| positions 257-258 \| years 2016-2025 |
| 81 | `cig_3` | varchar | Cigarettes 3rd Trimester \| positions 259-260 \| years 2016-2025 |
| 82 | `cig0_r` | varchar | Cigarettes Before Pregnancy Recode \| positions 261-261 \| years 2016-2025 |
| 83 | `cig1_r` | varchar | Cigarettes 1st Trimester Recode \| positions 262-262 \| years 2016-2025 |
| 84 | `cig2_r` | varchar | Cigarettes 2nd Trimester Recode \| positions 263-263 \| years 2016-2025 |
| 85 | `cig3_r` | varchar | Cigarettes 3rd Trimester Recode \| positions 264-264 \| years 2016-2025 |
| 86 | `f_cigs_0` | varchar | Reporting Flag for Cigarettes before Pregnancy \| positions 265-265 \| years 2016-2025 |
| 87 | `f_cigs_1` | varchar | Reporting Flag for Cigarettes 1st Trimester \| positions 266-266 \| years 2016-2025 |
| 88 | `f_cigs_2` | varchar | Reporting Flag for Cigarettes 2nd Trimester \| positions 267-267 \| years 2016-2025 |
| 89 | `f_cigs_3` | varchar | Reporting Flag for Cigarettes 3rd Trimester \| positions 268-268 \| years 2016-2025 |
| 90 | `cig_rec` | varchar | Cigarette Recode \| positions 269-269 \| years 2016-2025 |
| 91 | `f_tobaco` | varchar | Reporting Flag for Tobacco use \| positions 270-270 \| years 2016-2025 |
| 92 | `m_ht_in` | varchar | Mother's Height in Total Inches \| positions 280-281 \| years 2016-2025 |
| 93 | `f_m_ht` | varchar | Reporting Flag for Mother's Height \| positions 282-282 \| years 2016-2025 |
| 94 | `bmi` | varchar | Body Mass Index \| positions 283-286 \| years 2016-2025 |
| 95 | `bmi_r` | varchar | Body Mass Index Recode \| positions 287-287 \| years 2016-2025 |
| 96 | `pwgt_r` | varchar | Pre-pregnancy Weight Recode \| positions 292-294 \| years 2016-2025 |
| 97 | `f_pwgt` | varchar | Reporting Flag for Pre-pregnancy Weight \| positions 295-295 \| years 2016-2025 |
| 98 | `dwgt_r` | varchar | Delivery Weight Recode \| positions 299-301 \| years 2016-2025 |
| 99 | `f_dwgt` | varchar | Reporting Flag for Delivery Weight \| positions 303-303 \| years 2016-2025 |
| 100 | `wtgain` | varchar | Weight Gain \| positions 304-305 \| years 2016-2025 |
| 101 | `wtgain_rec` | varchar | Weight Gain Recode \| positions 306-306 \| years 2016-2025 |
| 102 | `f_wtgain` | varchar | Reporting Flag for Weight Gain \| positions 307-307 \| years 2016-2025 |
| 103 | `rf_pdiab` | varchar | Pre-pregnancy Diabetes \| positions 313-313 \| years 2016-2025 |
| 104 | `rf_gdiab` | varchar | Gestational Diabetes \| positions 314-314 \| years 2016-2025 |
| 105 | `rf_phype` | varchar | Pre-pregnancy Hypertension \| positions 315-315 \| years 2016-2025 |
| 106 | `rf_ghype` | varchar | Gestational Hypertension \| positions 316-316 \| years 2016-2025 |
| 107 | `rf_ehype` | varchar | Hypertension Eclampsia \| positions 317-317 \| years 2016-2025 |
| 108 | `rf_ppterm` | varchar | Previous Preterm Birth \| positions 318-318 \| years 2016-2025 |
| 109 | `f_rf_pdiab` | varchar | Reporting Flag for Pre-pregnancy Diabetes \| positions 319-319 \| years 2016-2025 |
| 110 | `f_rf_gdiab` | varchar | Reporting Flag for Gestational Diabetes \| positions 320-320 \| years 2016-2025 |
| 111 | `f_rf_phyper` | varchar | Reporting Flag for Pre-pregnancy Hypertension \| positions 321-321 \| years 2016-2025 |
| 112 | `f_rf_ghyper` | varchar | Reporting Flag for Gestational Hypertension \| positions 322-322 \| years 2016-2025 |
| 113 | `f_rf_eclamp` | varchar | Reporting Flag for Hypertension Eclampsia \| positions 323-323 \| years 2016-2025 |
| 114 | `f_rf_ppb` | varchar | Reporting Flag for Previous Preterm Birth \| positions 324-324 \| years 2016-2025 |
| 115 | `rf_inftr` | varchar | Infertility Treatment Used \| positions 325-325 \| years 2016-2025 |
| 116 | `rf_fedrg` | varchar | Fertility Enhancing Drugs \| positions 326-326 \| years 2016-2025 |
| 117 | `rf_artec` | varchar | Asst. Reproductive Technology \| positions 327-327 \| years 2016-2025 |
| 118 | `f_rf_inft` | varchar | Reporting Flag for Infertility Treatment \| positions 328-328 \| years 2016-2025 |
| 119 | `f_rf_inf_drg` | varchar | Reporting Flag for Fertility Enhance Drugs \| positions 329-329 \| years 2016-2025 |
| 120 | `f_rf_inf_art` | varchar | Reporting Flag for Reproductive Technology \| positions 330-330 \| years 2016-2025 |
| 121 | `rf_cesar` | varchar | Previous Cesarean \| positions 331-331 \| years 2016-2025 |
| 122 | `rf_cesarn` | varchar | Number of Previous Cesareans \| positions 332-333 \| years 2016-2025 |
| 123 | `f_rf_cesar` | varchar | Reporting Flag for Previous Cesarean \| positions 335-335 \| years 2016-2025 |
| 124 | `f_rf_ncesar` | varchar | Reporting Flag for Number of Previous Cesareans \| positions 336-336 \| years 2016-2025 |
| 125 | `no_risks` | varchar | No Risk Factors Reported \| positions 337-337 \| years 2016-2025 |
| 126 | `ip_gon` | varchar | Gonorrhea \| positions 343-343 \| years 2016-2025 |
| 127 | `ip_syph` | varchar | Syphilis \| positions 344-344 \| years 2016-2025 |
| 128 | `ip_chlam` | varchar | Chlamydia \| positions 345-345 \| years 2016-2025 |
| 129 | `ip_hepb` | varchar | Hepatitis B \| positions 346-346 \| years 2016-2025 |
| 130 | `ip_hepc` | varchar | Hepatitis C \| positions 347-347 \| years 2016-2025 |
| 131 | `f_ip_gonor` | varchar | Reporting Flag for Gonorrhea \| positions 348-348 \| years 2016-2025 |
| 132 | `f_ip_syph` | varchar | Reporting Flag for Syphilis \| positions 349-349 \| years 2016-2025 |
| 133 | `f_ip_chlam` | varchar | Reporting Flag for Chlamydia \| positions 350-350 \| years 2016-2025 |
| 134 | `f_ip_hepatb` | varchar | Reporting Flag for Hepatitis B \| positions 351-351 \| years 2016-2025 |
| 135 | `f_ip_hepatc` | varchar | Reporting Flag for Hepatitis C \| positions 352-352 \| years 2016-2025 |
| 136 | `no_infec` | varchar | No Infections Reported \| positions 353-353 \| years 2016-2025 |
| 137 | `ob_ecvs` | varchar | Successful External Cephalic Version \| positions 360-360 \| years 2016-2025 |
| 138 | `ob_ecvf` | varchar | Failed External Cephalic Version \| positions 361-361 \| years 2016-2025 |
| 139 | `f_ob_succ` | varchar | Reporting Flag for Successful External Cephalic Version \| positions 363-363 \| years 2016-2025 |
| 140 | `f_ob_fail` | varchar | Reporting Flag for Failed External Cephalic Version \| positions 364-364 \| years 2016-2025 |
| 141 | `ld_indl` | varchar | Induction of Labor \| positions 383-383 \| years 2016-2025 |
| 142 | `ld_augm` | varchar | Augmentation of Labor \| positions 384-384 \| years 2016-2025 |
| 143 | `ld_ster` | varchar | Steroids \| positions 385-385 \| years 2016-2025 |
| 144 | `ld_antb` | varchar | Antibiotics \| positions 386-386 \| years 2016-2025 |
| 145 | `ld_chor` | varchar | Chorioamnionitis \| positions 387-387 \| years 2016-2025 |
| 146 | `ld_anes` | varchar | Anesthesia \| positions 388-388 \| years 2016-2025 |
| 147 | `f_ld_indl` | varchar | Reporting Flag for Induction of Labor \| positions 389-389 \| years 2016-2025 |
| 148 | `f_ld_augm` | varchar | Reporting Flag for Augmentation of Labor \| positions 390-390 \| years 2016-2025 |
| 149 | `f_ld_ster` | varchar | Reporting Flag for Steroids \| positions 391-391 \| years 2016-2025 |
| 150 | `f_ld_antb` | varchar | Reporting Flag for Antibiotics \| positions 392-392 \| years 2016-2025 |
| 151 | `f_ld_chor` | varchar | Reporting Flag for Chorioamnionitis \| positions 393-393 \| years 2016-2025 |
| 152 | `f_ld_anes` | varchar | Reporting Flag for Anesthesia \| positions 394-394 \| years 2016-2025 |
| 153 | `no_lbrdlv` | varchar | No Characteristics of Labor Reported \| positions 395-395 \| years 2016-2025 |
| 154 | `me_pres` | varchar | Fetal Presentation at Delivery \| positions 401-401 \| years 2016-2025 |
| 155 | `me_rout` | varchar | Final Route & Method of Delivery \| positions 402-402 \| years 2016-2025 |
| 156 | `me_trial` | varchar | Trial of Labor Attempted (if cesarean) \| positions 403-403 \| years 2016-2025 |
| 157 | `f_me_pres` | varchar | Reporting Flag for Fetal Presentation \| positions 404-404 \| years 2016-2025 |
| 158 | `f_me_rout` | varchar | Reporting Flag for Final Route and Method of Delivery \| positions 405-405 \| years 2016-2025 |
| 159 | `f_me_trial` | varchar | Reporting Flag for Trial of Labor Attempted \| positions 406-406 \| years 2016-2025 |
| 160 | `rdmeth_rec` | varchar | Delivery Method Recode (detailed) \| positions 407-407 \| years 2016-2025 |
| 161 | `dmeth_rec` | varchar | Delivery Method Recode \| positions 408-408 \| years 2016-2025 |
| 162 | `f_dmeth_rec` | varchar | Reporting Flag for Method of Delivery Recode \| positions 409-409 \| years 2016-2025 |
| 163 | `mm_mtr` | varchar | Maternal Transfusion \| positions 415-415 \| years 2016-2025 |
| 164 | `mm_plac` | varchar | Perineal Laceration \| positions 416-416 \| years 2016-2025 |
| 165 | `mm_rupt` | varchar | Ruptured Uterus \| positions 417-417 \| years 2016-2025 |
| 166 | `mm_uhyst` | varchar | Unplanned Hysterectomy \| positions 418-418 \| years 2016-2025 |
| 167 | `mm_aicu` | varchar | Admit to Intensive Care \| positions 419-419 \| years 2016-2025 |
| 168 | `f_mm_mtr` | varchar | Reporting Flag for Maternal Transfusion \| positions 421-421 \| years 2016-2025 |
| 169 | `f_mm_plac` | varchar | Reporting Flag for Perineal Laceration \| positions 422-422 \| years 2016-2025 |
| 170 | `f_mm_rupt` | varchar | Reporting Flag for Ruptured Uterus \| positions 423-423 \| years 2016-2025 |
| 171 | `f_mm_uhyst` | varchar | Reporting Flag for Unplanned Hysterectomy \| positions 424-424 \| years 2016-2025 |
| 172 | `f_mm_aicu` | varchar | Reporting Flag for Admission to Intensive Care \| positions 425-425 \| years 2016-2025 |
| 173 | `no_mmorb` | varchar | No Maternal Morbidity Reported \| positions 427-427 \| years 2016-2025 |
| 174 | `attend` | varchar | Attendant at Birth \| positions 433-433 \| years 2016-2025 |
| 175 | `mtran` | varchar | Mother Transferred \| positions 434-434 \| years 2016-2025 |
| 176 | `pay` | varchar | Payment Source for Delivery \| positions 435-435 \| years 2016-2025 |
| 177 | `pay_rec` | varchar | Payment Recode \| positions 436-436 \| years 2016-2025 |
| 178 | `f_pay` | varchar | Reporting Flag for Source of Payment \| positions 437-437 \| years 2016-2025 |
| 179 | `f_pay_rec` | varchar | Reporting Flag for Payment Recode \| positions 438-438 \| years 2016-2025 |
| 180 | `f_attend` | varchar | Reporting Flag for Attendant \| positions 439-439 \| years 2025-2025 |
| 181 | `apgar5` | varchar | Five Minute APGAR Score \| positions 444-445 \| years 2016-2025 |
| 182 | `apgar5r` | varchar | Five Minute APGAR Recode \| positions 446-446 \| years 2016-2025 |
| 183 | `f_apgar5` | varchar | Reporting Flag for Five minute APGAR \| positions 447-447 \| years 2016-2025 |
| 184 | `apgar10` | varchar | Ten Minute APGAR Score \| positions 448-449 \| years 2016-2025 |
| 185 | `apgar10r` | varchar | Ten Minute APGAR Recode \| positions 450-450 \| years 2016-2025 |
| 186 | `undoc_451` | varchar | Undocumented (User Guide: filler 451-453). Always '1' in the 2025 US file; position follows APGAR10R like F_APGAR5 follows APGAR5R - probably the reporting flag for the ten-minute APGAR, not confirmed by NCHS \| positions 451-451 \| years 2025-2025 |
| 187 | `dplural` | varchar | Plurality Recode \| positions 454-454 \| years 2016-2025 |
| 188 | `imp_plur` | varchar | Plurality Imputed \| positions 456-456 \| years 2016-2025 |
| 189 | `setorder_r` | varchar | Set Order Recode \| positions 459-459 \| years 2016-2025 |
| 190 | `sex` | varchar | Sex of Infant \| positions 475-475 \| years 2016-2025 |
| 191 | `imp_sex` | varchar | Imputed Sex \| positions 476-476 \| years 2016-2025 |
| 192 | `dlmp_mm` | varchar | Last Normal Menses Month \| positions 477-478 \| years 2016-2025 |
| 193 | `dlmp_yy` | varchar | Last Normal Menses Year \| positions 481-484 \| years 2016-2025 |
| 194 | `compgst_imp` | varchar | Combined Gestation Imputation Flag \| positions 488-488 \| years 2016-2025 |
| 195 | `obgest_flg` | varchar | Obstetric Estimate of Gestation Used Flag \| positions 489-489 \| years 2016-2025 |
| 196 | `combgest` | varchar | Combined Gestation - Detail in Weeks \| positions 490-491 \| years 2016-2025 |
| 197 | `gestrec10` | varchar | Combined Gestation Recode 10 \| positions 492-493 \| years 2016-2025 |
| 198 | `gestrec3` | varchar | Combined Gestation Recode 3 \| positions 494-494 \| years 2016-2025 |
| 199 | `lmpused` | varchar | Combined Gestation Used Flag \| positions 498-498 \| years 2016-2025 |
| 200 | `oegest_comb` | varchar | Obstetric Estimate Edited \| positions 499-500 \| years 2016-2025 |
| 201 | `oegest_r10` | varchar | Obstetric Estimate Recode10 \| positions 501-502 \| years 2016-2025 |
| 202 | `oegest_r3` | varchar | Obstetric Estimate Recode 3 \| positions 503-503 \| years 2016-2025 |
| 203 | `dbwt` | varchar | Birth Weight - Detail in Grams (Edited) \| positions 504-507 \| years 2016-2025 |
| 204 | `bwtr12` | varchar | Birth Weight Recode 12 \| positions 509-510 \| years 2016-2025 |
| 205 | `bwtr4` | varchar | Birth Weight Recode 4 \| positions 511-511 \| years 2016-2025 |
| 206 | `f_lmpyy` | varchar | Reporting Flag for Date of Last Normal Menses Year \| positions 512-512 \| years 2025-2025 |
| 207 | `undoc_513` | varchar | Undocumented (User Guide: filler 513-516), but DLMP_MM says 'Use reporting flag in field 513'; values 0/1 - reporting flag for Last Normal Menses Month \| positions 513-513 \| years 2025-2025 |
| 208 | `ab_aven1` | varchar | Assisted Ventilation (immediately) \| positions 517-517 \| years 2016-2025 |
| 209 | `ab_aven6` | varchar | Assisted Ventilation > 6 hrs \| positions 518-518 \| years 2016-2025 |
| 210 | `ab_nicu` | varchar | Admission to NICU \| positions 519-519 \| years 2016-2025 |
| 211 | `ab_surf` | varchar | Surfactant \| positions 520-520 \| years 2016-2025 |
| 212 | `ab_anti` | varchar | Antibiotics for Newborn \| positions 521-521 \| years 2016-2025 |
| 213 | `ab_seiz` | varchar | Seizures \| positions 522-522 \| years 2016-2025 |
| 214 | `f_ab_vent` | varchar | Reporting Flag for Assisted Ventilation (immediately) \| positions 524-524 \| years 2016-2025 |
| 215 | `f_ab_vent6` | varchar | Reporting Flag for Assisted Ventilation >6 hrs \| positions 525-525 \| years 2016-2025 |
| 216 | `f_ab_niuc` | varchar | Reporting Flag for Admission to NICU \| positions 526-526 \| years 2016-2025 |
| 217 | `f_ab_surfac` | varchar | Reporting Flag for Surfactant \| positions 527-527 \| years 2016-2025 |
| 218 | `f_ab_antibio` | varchar | Reporting Flag for Antibiotics \| positions 528-528 \| years 2016-2025 |
| 219 | `f_ab_seiz` | varchar | Reporting Flag for Seizures \| positions 529-529 \| years 2016-2025 |
| 220 | `no_abnorm` | varchar | No Abnormal Conditions Checked \| positions 531-531 \| years 2016-2025 |
| 221 | `ca_anen` | varchar | Anencephaly \| positions 537-537 \| years 2016-2025 |
| 222 | `ca_mnsb` | varchar | Meningomyelocele / Spina Bifida \| positions 538-538 \| years 2016-2025 |
| 223 | `ca_cchd` | varchar | Cyanotic Congenital Heart Disease \| positions 539-539 \| years 2016-2025 |
| 224 | `ca_cdh` | varchar | Congenital Diaphragmatic Hernia \| positions 540-540 \| years 2016-2025 |
| 225 | `ca_omph` | varchar | Omphalocele \| positions 541-541 \| years 2016-2025 |
| 226 | `ca_gast` | varchar | Gastroschisis \| positions 542-542 \| years 2016-2025 |
| 227 | `f_ca_anen` | varchar | Reporting Flag for Anencephaly \| positions 543-543 \| years 2016-2025 |
| 228 | `f_ca_menin` | varchar | Reporting Flag for Meningomyelocele/Spina Bifida \| positions 544-544 \| years 2016-2025 |
| 229 | `f_ca_heart` | varchar | Reporting Flag for Cyanotic Congenital Heart Disease \| positions 545-545 \| years 2016-2025 |
| 230 | `f_ca_hernia` | varchar | Reporting Flag for Congenital Diaphragmatic Hernia \| positions 546-546 \| years 2016-2025 |
| 231 | `f_ca_ompha` | varchar | Reporting Flag for Omphalocele \| positions 547-547 \| years 2016-2025 |
| 232 | `f_ca_gastro` | varchar | Reporting Flag for Gastroschisis \| positions 548-548 \| years 2016-2025 |
| 233 | `ca_limb` | varchar | Limb Reduction Defect \| positions 549-549 \| years 2016-2025 |
| 234 | `ca_cleft` | varchar | Cleft Lip w/ or w/o Cleft Palate \| positions 550-550 \| years 2016-2025 |
| 235 | `ca_clpal` | varchar | Cleft Palate alone \| positions 551-551 \| years 2016-2025 |
| 236 | `ca_down` | varchar | Down Syndrome \| positions 552-552 \| years 2016-2025 |
| 237 | `ca_disor` | varchar | Suspected Chromosomal Disorder \| positions 553-553 \| years 2016-2025 |
| 238 | `ca_hypo` | varchar | Hypospadias \| positions 554-554 \| years 2016-2025 |
| 239 | `f_ca_limb` | varchar | Reporting Flag for Limb Reduction Defect \| positions 555-555 \| years 2016-2025 |
| 240 | `f_ca_cleftlp` | varchar | Reporting Flag for Cleft Lip with or without Cleft Palate \| positions 556-556 \| years 2016-2025 |
| 241 | `f_ca_cleft` | varchar | Reporting Flag for Cleft Palate Alone \| positions 557-557 \| years 2016-2025 |
| 242 | `f_ca_downs` | varchar | Reporting Flag for Down Syndrome \| positions 558-558 \| years 2016-2025 |
| 243 | `f_ca_chrom` | varchar | Reporting Flag for Suspected Chromosomal Disorder \| positions 559-559 \| years 2016-2025 |
| 244 | `f_ca_hypos` | varchar | Reporting Flag for Hypospadias \| positions 560-560 \| years 2016-2025 |
| 245 | `no_congen` | varchar | No Congenital Anomalies Checked \| positions 561-561 \| years 2016-2025 |
| 246 | `itran` | varchar | Infant Transferred \| positions 567-567 \| years 2016-2025 |
| 247 | `ilive` | varchar | Infant Living at Time of Report \| positions 568-568 \| years 2016-2025 |
| 248 | `bfed` | varchar | Infant Breastfed at Discharge \| positions 569-569 \| years 2016-2025 |
| 249 | `f_bfed` | varchar | Reporting Flag for Breastfed at Discharge \| positions 570-570 \| years 2016-2025 |
| 250 | `_source` | varchar | Source system identifier |
| 251 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 252 | `_source_version` | varchar | Source release/extraction version (partition) |
| 253 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 254 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 255 | `data_year` | integer | Data year of the NCHS file (partition) |

</details>

<a id="physionet__tpehg_records"></a>

## `bronze.physionet__tpehg_records`

PhysioNet TPEHG 1.0.1: one row per EHG recording (WFDB header + clinical comments). Signals stay in raw-files (.dat). Docs: docs/sources/physionet_tpehg.md

- Số dòng: **300** · Số cột: 27 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `1.0.1` (300)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `record_name` | varchar | WFDB record line: record_name |
| 2 | `n_signals` | varchar | WFDB record line: n_signals |
| 3 | `sampling_frequency` | varchar | WFDB record line: sampling_frequency |
| 4 | `n_samples` | varchar | WFDB record line: n_samples |
| 5 | `recid` | varchar | header comment '# RecID <value>' |
| 6 | `gestation` | varchar | header comment '# Gestation <value>' |
| 7 | `rectime` | varchar | header comment '# Rectime <value>' |
| 8 | `age` | varchar | header comment '# Age <value>' |
| 9 | `parity` | varchar | header comment '# Parity <value>' |
| 10 | `abortions` | varchar | header comment '# Abortions <value>' |
| 11 | `weight` | varchar | header comment '# Weight <value>' |
| 12 | `hypertension` | varchar | header comment '# Hypertension <value>' |
| 13 | `diabetes` | varchar | header comment '# Diabetes <value>' |
| 14 | `placental_position` | varchar | header comment '# Placental_position <value>' |
| 15 | `bleeding_first_trimester` | varchar | header comment '# Bleeding_first_trimester <value>' |
| 16 | `bleeding_second_trimester` | varchar | header comment '# Bleeding_second_trimester <value>' |
| 17 | `funneling` | varchar | header comment '# Funneling <value>' |
| 18 | `smoker` | varchar | header comment '# Smoker <value>' |
| 19 | `hea_file` | varchar | raw-files URI of the .hea file |
| 20 | `hea_sha256` | varchar | SHA-256 of the .hea file (SHA256SUMS.txt) |
| 21 | `dat_file` | varchar | raw-files URI of the .dat signal file |
| 22 | `dat_sha256` | varchar | SHA-256 of the .dat file (SHA256SUMS.txt) |
| 23 | `_source` | varchar | Source system identifier |
| 24 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 25 | `_source_version` | varchar | Source release/extraction version (partition) |
| 26 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 27 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="physionet__tpehg_signals"></a>

## `bronze.physionet__tpehg_signals`

PhysioNet TPEHG 1.0.1: one row per signal (channel/filter) of a recording, WFDB header tokens. Docs: docs/sources/physionet_tpehg.md

- Số dòng: **3.600** · Số cột: 16 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `1.0.1` (3.600)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `record_name` | varchar | WFDB record name |
| 2 | `signal_index` | varchar | 0-based position of the signal line in the header |
| 3 | `file_name` | varchar | WFDB signal line: file_name |
| 4 | `format` | varchar | WFDB signal line: format |
| 5 | `adc_gain` | varchar | WFDB signal line: adc_gain |
| 6 | `adc_resolution` | varchar | WFDB signal line: adc_resolution |
| 7 | `adc_zero` | varchar | WFDB signal line: adc_zero |
| 8 | `initial_value` | varchar | WFDB signal line: initial_value |
| 9 | `checksum` | varchar | WFDB signal line: checksum |
| 10 | `block_size` | varchar | WFDB signal line: block_size |
| 11 | `description` | varchar | WFDB signal line: description |
| 12 | `_source` | varchar | Source system identifier |
| 13 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 14 | `_source_version` | varchar | Source release/extraction version (partition) |
| 15 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 16 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="stream__tpehg_signal"></a>

## `bronze.stream__tpehg_signal`

PhysioNet TPEHG EHG signals replayed through Kafka (signal-replayer). One row = one Kafka message = 1 second of all 12 signals (raw ADC integers in the JSON). Docs: docs/sources/stream_tpehg_signal.md

- Số dòng: **37.009** · Số cột: 12 · Partition: `event_date`
- Theo `_source_version` (kỳ nạp, số dòng): `1.0.1` (37.009)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `kafka_key` | varchar | Kafka message key = TPEHG record name |
| 2 | `kafka_value` | varchar | Kafka message value: JSON payload as sent by signal-replayer |
| 3 | `kafka_topic` | varchar | Kafka topic |
| 4 | `kafka_partition` | integer | Kafka partition |
| 5 | `kafka_offset` | bigint | Kafka offset (unique per topic + partition) |
| 6 | `kafka_timestamp` | timestamp(6) with time zone | Kafka record timestamp (producer create time) |
| 7 | `_source` | varchar | Source system identifier |
| 8 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 9 | `_source_version` | varchar | Source release/extraction version (partition) |
| 10 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 11 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |
| 12 | `event_date` | date | Date of kafka_timestamp (partition) |

</details>

<a id="unicef__nutrition_observations"></a>

## `bronze.unicef__nutrition_observations`

UNICEF SDMX NUTRITION dataflow, low birth weight indicators, raw CSV (labels=both). One row = one observation (area x indicator x disaggregation x year). Docs: docs/sources/unicef.md

- Số dòng: **13.146** · Số cột: 52 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (6.573), `2026-12-03` (6.573)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `ref_area` | varchar | source header: REF_AREA |
| 2 | `ref_area__label` | varchar | source header: Geographic area |
| 3 | `indicator` | varchar | source header: INDICATOR |
| 4 | `indicator__label` | varchar | source header: Indicator |
| 5 | `sex` | varchar | source header: SEX |
| 6 | `sex__label` | varchar | source header: Sex |
| 7 | `age` | varchar | source header: AGE |
| 8 | `age__label` | varchar | source header: Current age |
| 9 | `wealth_quintile` | varchar | source header: WEALTH_QUINTILE |
| 10 | `wealth_quintile__label` | varchar | source header: Wealth Quintile |
| 11 | `residence` | varchar | source header: RESIDENCE |
| 12 | `residence__label` | varchar | source header: Residence |
| 13 | `maternal_edu_lvl` | varchar | source header: MATERNAL_EDU_LVL |
| 14 | `maternal_edu_lvl__label` | varchar | source header: Mother's Education Level |
| 15 | `head_of_house` | varchar | source header: HEAD_OF_HOUSE |
| 16 | `head_of_house__label` | varchar | source header: Head of House |
| 17 | `reporting_lvl` | varchar | source header: REPORTING_LVL |
| 18 | `reporting_lvl__label` | varchar | source header: Reporting level |
| 19 | `indicator_metadata` | varchar | source header: INDICATOR_METADATA |
| 20 | `unit_multiplier` | varchar | source header: UNIT_MULTIPLIER |
| 21 | `unit_multiplier__label` | varchar | source header: Unit multiplier |
| 22 | `unit_measure` | varchar | source header: UNIT_MEASURE |
| 23 | `unit_measure__label` | varchar | source header: Unit of measure |
| 24 | `source_link` | varchar | source header: SOURCE_LINK |
| 25 | `series_footnote` | varchar | source header: SERIES_FOOTNOTE |
| 26 | `custodian` | varchar | source header: CUSTODIAN |
| 27 | `publication_date` | varchar | source header: PUBLICATION_DATE |
| 28 | `time_period` | varchar | source header: TIME_PERIOD |
| 29 | `obs_value` | varchar | source header: OBS_VALUE |
| 30 | `data_source_priority` | varchar | source header: DATA_SOURCE_PRIORITY |
| 31 | `sowc_flag_a` | varchar | source header: SOWC_FLAG_A |
| 32 | `sowc_flag_a__label` | varchar | source header: SOWC flag A |
| 33 | `data_source` | varchar | source header: DATA_SOURCE |
| 34 | `obs_status` | varchar | source header: OBS_STATUS |
| 35 | `obs_status__label` | varchar | source header: Observation Status |
| 36 | `obs_conf` | varchar | source header: OBS_CONF |
| 37 | `obs_conf__label` | varchar | source header: Observation confidentaility |
| 38 | `lower_bound` | varchar | source header: LOWER_BOUND |
| 39 | `upper_bound` | varchar | source header: UPPER_BOUND |
| 40 | `std_err` | varchar | source header: STD_ERR |
| 41 | `wgtd_sampl_size` | varchar | source header: WGTD_SAMPL_SIZE |
| 42 | `time_period_method` | varchar | source header: TIME_PERIOD_METHOD |
| 43 | `time_period_method__label` | varchar | source header: Time period activity related to when the data are collected |
| 44 | `coverage_time` | varchar | source header: COVERAGE_TIME |
| 45 | `freq_coll` | varchar | source header: FREQ_COLL |
| 46 | `freq_coll__label` | varchar | source header: Time interval at which the source data are collected |
| 47 | `obs_footnote` | varchar | source header: OBS_FOOTNOTE |
| 48 | `_source` | varchar | Source system identifier |
| 49 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 50 | `_source_version` | varchar | Source release/extraction version (partition) |
| 51 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 52 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="who_gho__countries"></a>

## `bronze.who_gho__countries`

WHO GHO COUNTRY dimension: ISO3 code, name, WHO region. Docs: docs/sources/who_gho.md

- Số dòng: **468** · Số cột: 11 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (234), `2026-12-03` (234)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `code` | varchar | source field: Code |
| 2 | `title` | varchar | source field: Title |
| 3 | `dimension` | varchar | source field: Dimension |
| 4 | `parentdimension` | varchar | source field: ParentDimension |
| 5 | `parentcode` | varchar | source field: ParentCode |
| 6 | `parenttitle` | varchar | source field: ParentTitle |
| 7 | `_source` | varchar | Source system identifier |
| 8 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 9 | `_source_version` | varchar | Source release/extraction version (partition) |
| 10 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 11 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="who_gho__indicators"></a>

## `bronze.who_gho__indicators`

WHO GHO indicator catalog (code, name). Docs: docs/sources/who_gho.md

- Số dòng: **6.190** · Số cột: 8 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (3.095), `2026-12-03` (3.095)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `indicatorcode` | varchar | source field: IndicatorCode |
| 2 | `indicatorname` | varchar | source field: IndicatorName |
| 3 | `language` | varchar | source field: Language |
| 4 | `_source` | varchar | Source system identifier |
| 5 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 6 | `_source_version` | varchar | Source release/extraction version (partition) |
| 7 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 8 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="who_gho__observations"></a>

## `bronze.who_gho__observations`

WHO GHO observations for LBW_PREVALENCE, PRETERMBIRTH_RATE, PRETERMBIRTH_NUMBER. One row = one observation (indicator x location x year x dimensions) of one extraction. Docs: docs/sources/who_gho.md

- Số dòng: **14.368** · Số cột: 30 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (7.184), `2026-12-03` (7.184)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `id` | varchar | source field: Id |
| 2 | `indicatorcode` | varchar | source field: IndicatorCode |
| 3 | `spatialdimtype` | varchar | source field: SpatialDimType |
| 4 | `spatialdim` | varchar | source field: SpatialDim |
| 5 | `parentlocationcode` | varchar | source field: ParentLocationCode |
| 6 | `timedimtype` | varchar | source field: TimeDimType |
| 7 | `parentlocation` | varchar | source field: ParentLocation |
| 8 | `dim1type` | varchar | source field: Dim1Type |
| 9 | `dim1` | varchar | source field: Dim1 |
| 10 | `timedim` | varchar | source field: TimeDim |
| 11 | `dim2type` | varchar | source field: Dim2Type |
| 12 | `dim2` | varchar | source field: Dim2 |
| 13 | `dim3type` | varchar | source field: Dim3Type |
| 14 | `dim3` | varchar | source field: Dim3 |
| 15 | `datasourcedimtype` | varchar | source field: DataSourceDimType |
| 16 | `datasourcedim` | varchar | source field: DataSourceDim |
| 17 | `value` | varchar | source field: Value |
| 18 | `numericvalue` | varchar | source field: NumericValue |
| 19 | `low` | varchar | source field: Low |
| 20 | `high` | varchar | source field: High |
| 21 | `comments` | varchar | source field: Comments |
| 22 | `date` | varchar | source field: Date |
| 23 | `timedimensionvalue` | varchar | source field: TimeDimensionValue |
| 24 | `timedimensionbegin` | varchar | source field: TimeDimensionBegin |
| 25 | `timedimensionend` | varchar | source field: TimeDimensionEnd |
| 26 | `_source` | varchar | Source system identifier |
| 27 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 28 | `_source_version` | varchar | Source release/extraction version (partition) |
| 29 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 30 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="worldbank__countries"></a>

## `bronze.worldbank__countries`

World Bank country list incl. aggregates (region = 'Aggregates'). Docs: docs/sources/worldbank.md

- Số dòng: **296** · Số cột: 23 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (296)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `id` | varchar | JSON path: id |
| 2 | `iso2code` | varchar | JSON path: iso2Code |
| 3 | `name` | varchar | JSON path: name |
| 4 | `region__id` | varchar | JSON path: region.id |
| 5 | `region__iso2code` | varchar | JSON path: region.iso2code |
| 6 | `region__value` | varchar | JSON path: region.value |
| 7 | `adminregion__id` | varchar | JSON path: adminregion.id |
| 8 | `adminregion__iso2code` | varchar | JSON path: adminregion.iso2code |
| 9 | `adminregion__value` | varchar | JSON path: adminregion.value |
| 10 | `incomelevel__id` | varchar | JSON path: incomeLevel.id |
| 11 | `incomelevel__iso2code` | varchar | JSON path: incomeLevel.iso2code |
| 12 | `incomelevel__value` | varchar | JSON path: incomeLevel.value |
| 13 | `lendingtype__id` | varchar | JSON path: lendingType.id |
| 14 | `lendingtype__iso2code` | varchar | JSON path: lendingType.iso2code |
| 15 | `lendingtype__value` | varchar | JSON path: lendingType.value |
| 16 | `capitalcity` | varchar | JSON path: capitalCity |
| 17 | `longitude` | varchar | JSON path: longitude |
| 18 | `latitude` | varchar | JSON path: latitude |
| 19 | `_source` | varchar | Source system identifier |
| 20 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 21 | `_source_version` | varchar | Source release/extraction version (partition) |
| 22 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 23 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="worldbank__indicators"></a>

## `bronze.worldbank__indicators`

World Bank metadata of the loaded WDI indicators (definition, source organization). Docs: docs/sources/worldbank.md

- Số dòng: **22** · Số cột: 13 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (22)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `id` | varchar | JSON path: id |
| 2 | `name` | varchar | JSON path: name |
| 3 | `unit` | varchar | JSON path: unit |
| 4 | `source__id` | varchar | JSON path: source.id |
| 5 | `source__value` | varchar | JSON path: source.value |
| 6 | `sourcenote` | varchar | JSON path: sourceNote |
| 7 | `sourceorganization` | varchar | JSON path: sourceOrganization |
| 8 | `topics` | varchar | JSON path: topics |
| 9 | `_source` | varchar | Source system identifier |
| 10 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 11 | `_source_version` | varchar | Source release/extraction version (partition) |
| 12 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 13 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>

<a id="worldbank__wdi_observations"></a>

## `bronze.worldbank__wdi_observations`

World Bank WDI observations for the indicators in worldbank_wdi_indicators.yaml. One row = one (indicator, country/aggregate, year) of one extraction; value NULL = no data. Docs: docs/sources/worldbank.md

- Số dòng: **386.232** · Số cột: 15 · Partition: `_source_version`
- Theo `_source_version` (kỳ nạp, số dòng): `2026-12-01` (386.232)

<details><summary>Danh sách cột</summary>

| # | Cột | Kiểu | Mô tả |
|---:|---|---|---|
| 1 | `indicator__id` | varchar | JSON path: indicator.id |
| 2 | `indicator__value` | varchar | JSON path: indicator.value |
| 3 | `country__id` | varchar | JSON path: country.id |
| 4 | `country__value` | varchar | JSON path: country.value |
| 5 | `countryiso3code` | varchar | JSON path: countryiso3code |
| 6 | `date` | varchar | JSON path: date |
| 7 | `value` | varchar | JSON path: value |
| 8 | `unit` | varchar | JSON path: unit |
| 9 | `obs_status` | varchar | JSON path: obs_status |
| 10 | `decimal` | varchar | JSON path: decimal |
| 11 | `_source` | varchar | Source system identifier |
| 12 | `_source_file` | varchar | Raw file URI in raw-files bucket |
| 13 | `_source_version` | varchar | Source release/extraction version (partition) |
| 14 | `_ingested_at` | timestamp(6) with time zone | UTC time the batch was written |
| 15 | `_batch_id` | varchar | Ingestion batch id (see bronze._ingestion_log) |

</details>
