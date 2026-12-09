# Phase 3B — Maternal descriptive associations

**Exploratory, unpublished.** Tên bảng `mart_maternal_risk` không có nghĩa mô hình dự báo rủi ro lâm sàng. Đơn vị đếm là **birth record**, không phải số người mẹ duy nhất. Không odds ratio, kiểm định ý nghĩa thống kê, regression hoặc suy luận nhân quả.

## 1. Feature coverage đã xác minh

Đối chiếu schema thực của `lakehouse.gold_test_history_2021_2024_01.fact_birth_outcome` và contract Foundation:

| Yêu cầu phân tích | Foundation có gì? | Phase 3B |
|---|---|---|
| Tuổi mẹ | `mother_age_years INTEGER`, `mother_age_status VARCHAR` | **Có**, từng giá trị/status nguồn |
| Học vấn | `mother_education VARCHAR`, `mother_education_status`, `is_education_eligible BOOLEAN` | **Có**, codes/status đã chuẩn hóa trong Foundation |
| Hút thuốc | Không có `smoked_during_pregnancy`, cigarettes hoặc status tương ứng | Chờ Foundation version mới |
| Đái tháo đường | Không có pre-pregnancy/gestational diabetes hoặc statuses | Chờ Foundation version mới |
| Tăng huyết áp | Không có pre-pregnancy/gestational hypertension, eclampsia hoặc statuses | Chờ Foundation version mới |
| Tiền sử sinh non | Không có `prior_preterm_birth` hoặc status | Chờ Foundation version mới |
| BMI, khám thai, tiền sử sinh, marital status, payment/race | Không có trong fact hiện tại | Không giả định hoặc truy vượt Silver |
| Nhóm tuổi mẹ | Không có `mother_age_group9` trong Foundation | Không dựng ngưỡng tuổi mới |

Infant sex/plurality có nhưng không phải thuộc tính mẹ; singleton chỉ dùng lại như cohort. Không có mother/patient identifier để nối ca theo mẹ. Việc một cột có thể có trong Silver **không** làm nó thành input của mart này.

Age profile thực ở Foundation: valid/imputed, miền nguồn 12–50, không NULL trên cả bốn năm. Source-imputed lần lượt **504/538/620/709** records (2021–2024), giữ nguyên. Các trạng thái missing khác vẫn được hỗ trợ/test bằng fixtures, không coi là đã quan sát trên dữ liệu thật.

## 2. Grain và mappings

Version định nghĩa factor: **`maternal_descriptive_0.1.0`**; KPI giữ **`exploratory_0.1.0`** của Phase 3A.

PK logic: `(publication_id, data_year, cohort_id, factor_name, stratum_type, stratum_key)`.

- `factor_name`: chỉ `mother_age_years` hoặc `mother_education`.
- `stratum_type='all'`, `stratum_key='ALL'`: tổng cohort cho từng factor; factor_value/status/eligibility NULL. Hai factor totals lặp cùng outcome totals: **không cộng giữa factors**.
- `stratum_type='factor_value'`: eligible → `eligible:<status>:<value>`; ineligible → `status:<status>`, không phân loại theo retained raw value.
- Age raw value = CAST(`mother_age_years` AS VARCHAR), status = `mother_age_status`, eligible = status IN (`valid`,`imputed`) AND value IS NOT NULL.
- Education raw value/status/eligibility = cùng fields Foundation, không tính lại eligibility nguồn.
- `factor_value` giữ raw value khi eligible, NULL khi ineligible; `factor_status` giữ lý do nguồn. `is_factor_eligible` chỉ rõ phân loại. Đếm retained ineligible values riêng, không sửa fact.
- Age **12 là ≤12, 50 là ≥50 theo Foundation contract**, không phải tuổi chính xác ở hai biên. Không chia teen/advanced-age hoặc nhãn nguy cơ. Numeric string là mã tuổi nguồn, không phải một ngưỡng lâm sàng mới.
- Spine = các factor categories thực có ở Foundation của từng năm × ba cohorts. Cell không có births trong cohort là structural zero; không tạo category ngoài input.

## 3. Schema và measures

Schema/type/nullability chính xác: `transform/dbt/models/gold/marts/maternal_schema.yml`.

Tái sử dụng metadata Phase 3A: publication IDs riêng nguồn/đích, ba Foundation snapshot IDs, input kind, KPI version, năm/cohort và serving/suppression fields. Thêm:

| Field | Type / null | Ý nghĩa |
|---|---|---|
| `factor_contract_version` | VARCHAR NN | `maternal_descriptive_0.1.0` |
| `analysis_kind` | VARCHAR NN | `descriptive_association` |
| `factor_name`, `stratum_type`, `stratum_key` | VARCHAR NN | Grain như trên |
| `factor_value`, `factor_status` | VARCHAR nullable | NULL ở total; value NULL ở ineligible |
| `is_factor_eligible` | BOOLEAN nullable | NULL ở total |
| `n_births`, `n_preterm`, `n_known_ga`, `n_missing_ga`, `n_lbw`, `n_known_bw`, `n_missing_bw` | BIGINT NN | Định nghĩa outcome counts Phase 3A |
| `n_factor_eligible`, `n_factor_ineligible`, `n_factor_imputed`, `n_retained_ineligible_value` | BIGINT NN | Trạng thái exposure/factor, không dùng thay outcome denominator |
| `ptb_pct`, `lbw_pct` | DOUBLE nullable | COUNT_IF(event) / COUNT(event) ×100 |

Denominator 0 → NULL; zero numerator/positive denominator → 0. Missing outcome = births trừ known; rates không được AVG khi roll-up. Giữ ineligible groups: tỷ lệ ở đó mô tả nhóm thiếu exposure, **không** phải risk estimate của một giá trị factor. Source-imputed là nhóm riêng, không tự impute hoặc đổi thành valid.

## 4. Cohort, serving và OPEN

Giữ đúng ba định nghĩa [Phase 3A](phase3a-contract.md): US all (`in_us_total`), US resident (thêm `in_cohort_resident`), US singleton (thêm `is_singleton`). Chỉ TRUE được giữ. Cohorts chồng lấn, không additive.

`cohort_approval_status=OPEN_M4`, `suppression_policy_status=OPEN_M4_M6`, threshold/state suppression NULL, safe public serving FALSE. Không kích hoạt threshold=10, publication hay views phục vụ công khai.

OPEN M4: cohort chính thức, tuổi nguồn hai biên, có cần age groups và cách diễn giải ineligible/source-imputed. OPEN M5: feature availability timing, confounding, design trước mọi inference/prediction; Phase 3B không giải quyết các vấn đề đó bằng model thống kê. OPEN M6: suppression/complementary suppression, structural zero và nhãn mô tả trên serving layer.

## 5. Extension requirements

Muốn thêm smoking/diabetes/hypertension/prior PTB phải có **Foundation contract/version và candidate mới**: bổ sung cả value/status/eligibility/lineage, kiểm availability/timing, fixtures và exact preservation, rồi nghiệm thu/pin snapshots mới. Không ALTER fact/candidate cũ hoặc lén đọc Silver từ mart. Phase 3B chỉ triển khai subset hợp lệ tuổi/học vấn.
