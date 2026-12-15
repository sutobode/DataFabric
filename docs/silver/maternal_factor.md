# `silver.maternal_factor` — Đặc tả chuẩn hoá đặc điểm mẹ và yếu tố nguy cơ

> **Chủ sở hữu:** Member 2 (Data Quality & Canonical Transformation)
> **Contract áp dụng:** `docs/silver/contract.md` (mục 3.2, 5.3, 7.1, 7.3)
> **Code:** `transform/dbt/models/silver/maternal_factor.sql` · `transform/dbt/models/silver/schema.yml`
> **Kiểm thử đối xứng khoá:** `transform/dbt/tests/silver/assert_maternal_factor_matches_birth_event.sql`

---

## 1. Mục đích và quan hệ với `birth_event`

`silver.maternal_factor` lưu toàn bộ đặc điểm nhân khẩu học, thể trạng, hành vi hút thuốc, tiền sử sản khoa, chăm sóc tiền sản và bệnh lý nguy cơ của người mẹ từ nguồn CDC NCHS Natality.

- **Grain & Quan hệ:** quan hệ **1–1 tuyệt đối** với `silver.birth_event` theo `(data_year, record_key)` (cùng loại bỏ các bản ghi vi phạm gate `G03`). Test `assert_maternal_factor_matches_birth_event` kiểm chứng cả số dòng lẫn tổng kiểm `BITWISE_XOR` trên khoá băm mỗi năm.
- **Lý do tách bảng:** giữ `birth_event` gọn nhẹ cho các truy vấn tổng hợp kết cục sơ sinh xuyên nguồn (kể cả khảo sát quốc gia hoặc TPEHG sau này), trong khi các phân tích yếu tố nguy cơ của Member 3 (`mart_risk_factor`), Member 4 và mô hình hồi quy của Member 5 nối trực tiếp `birth_event` với `maternal_factor` theo `record_key` và `data_year`.

---

## 2. Ánh xạ cột và Cờ báo cáo khu vực (`F_*`)

Nguyên tắc cốt lõi của NCHS Natality là phân biệt rõ **"khu vực không thu thập mục thông tin trên giấy khai sinh"** (`F_* = '0'` → `*_status = 'not_reported'`) với **"có thu thập nhưng ca sinh đó không khai / không rõ"** (`*_status = 'unknown'`). Khi tính tỷ lệ lưu hành yếu tố nguy cơ, tầng Gold/Analytics chỉ đưa vào mẫu số những bản ghi có cột giá trị `IS NOT NULL` (tức trạng thái `valid` hoặc `imputed`).

| Nhóm | Cột giá trị Silver | Kiểu | Cột Bronze | Cờ báo cáo / Imputed | Quy tắc giải mã chính |
|---|---|---|---|---|---|
| **Tuổi mẹ** | `mother_age_years`, `mother_age_group9` | `INTEGER`, `VARCHAR` | `MAGER`, `MAGER9` | `MAGE_IMPFLG` (imputed) | `12–50` (`12` = ≤ 12 tuổi, `50` = ≥ 50 tuổi); nhóm `1`–`9` |
| **Chủng tộc & Hispanic** | `mother_race6`, `mother_hispanic`, `mother_race_hispanic` | `VARCHAR` | `MRACE6`, `MHISP_R`, `MRACEHISP` | `MRACEIMP` (imputed), `F_MHISP` | Giữ mã chuẩn đã trim (`ref__nchs_code`); `MHISP_R = '9'` và `MRACEHISP = '8'` → `NULL` (`unknown`) |
| **Hôn nhân** | `marital_status` | `VARCHAR` | `DMAR` | `F_MAR_P`, `MAR_IMP` | `'1'` → `'married'`, `'2'` → `'unmarried'`; trống + `F_MAR_P = '0'` → `not_reported`; trống còn lại → `unknown` |
| **Học vấn & Chi trả** | `mother_education`, `payment_source`, `wic` | `VARCHAR`, `VARCHAR`, `BOOLEAN` | `MEDUC`, `PAY_REC`, `WIC` | `F_MEDUC`, `F_PAY_REC`, `F_WIC` | `MEDUC` `1–8` (`9` → `NULL`); `PAY_REC` `1–4` (`9` → `NULL`); `WIC` `Y/N` (`U` → `NULL`) |
| **Tiền sử sinh** | `prior_live_births`, `live_birth_order`, `total_birth_order` | `INTEGER` | `PRIORLIVE`, `LBO_REC`, `TBO_REC` | — | `PRIORLIVE` `0–98` (`99` → `NULL`); `LBO_REC`/`TBO_REC` `1–8` (`8` = ≥ 8, `9` → `NULL`) |
| **Khám thai** | `prenatal_care_start_month`, `prenatal_visits` | `INTEGER` | `PRECARE`, `PREVIS` | `F_MPCB`, `F_TPCV` | `PRECARE` `0–10` (`0` = không khám thai, `99` → `NULL`); `PREVIS` `0–98` (`99` → `NULL`) |
| **Thể trạng mẹ** | `height_in`, `prepregnancy_weight_lb`, `weight_gain_lb`, `bmi` | `INTEGER` × 3, `DOUBLE` | `M_Ht_In`, `PWgt_R`, `WTGAIN`, `BMI` | `F_M_HT`, `F_PWGT`, `F_WTGAIN` | Giữ nguyên đơn vị gốc (`in`, `lb`); `BMI` `13.0–69.9` (`99.9` → `NULL`) |
| **Hút thuốc** | `cigarettes_prepregnancy`, `cigarettes_tri1`..`tri3`, `smoked_during_pregnancy` | `INTEGER` × 4, `BOOLEAN` | `CIG_0`..`CIG_3`, `CIG_REC` | `F_CIGS_0`..`3`, `F_TOBACO` | Số điếu/ngày `0–98` (`98` = ≥ 98, `99` → `NULL`); `CIG_REC` `Y/N` (`U` → `NULL`) |
| **Yếu tố nguy cơ sản khoa** | `prepregnancy_diabetes`, `gestational_diabetes`, `prepregnancy_hypertension`, `gestational_hypertension`, `eclampsia`, `prior_preterm_birth`, `infertility_treatment`, `fertility_drugs`, `assisted_reproduction`, `prior_cesarean` | `BOOLEAN` | `RF_PDIAB`, `RF_GDIAB`, `RF_PHYPE`, `RF_GHYPE`, `RF_EHYPE`, `RF_PPTERM`, `RF_INFTR`, `RF_FEDRG`, `RF_ARTEC`, `RF_CESAR` | `F_RF_PDIAB`, `F_RF_GDIAB`, `F_RF_PHYPER`, `F_RF_GHYPER`, `F_RF_ECLAMP`, `F_RF_PPB`, `f_RF_INFT`, `F_RF_INF_DRG`, `F_RF_INF_ART`, `F_RF_CESAR` | `'Y'` → `TRUE`, `'N'` → `FALSE`, `'U'` → `NULL` (`unknown`), `'X'` → `NULL` (`not_applicable`, khi `RF_INFTR = 'N'`) |

---

## 3. Phát hiện dữ liệu nổi bật trên lát cắt 2021 (US, `N = 3.669.928`)

1. **Bẫy `DMAR` + `F_MAR_P` (tình trạng hôn nhân):** trong 421.088 dòng có `DMAR` để trống năm 2021, có tới **420.015 dòng (`11,44 %` toàn nước Mỹ)** thuộc khu vực pháp lý không thu thập tình trạng hôn nhân (`F_MAR_P = '0'`), chỉ có **1.073 dòng (`0,03 %`)** thực sự là `unknown`. Nhờ tách riêng `not_reported`, tỷ lệ sinh con ngoài giá thú tính đúng trên khu vực có báo cáo là **40,11 %** thay vì con số sai lệch **35,51 %** nếu chia cho tổng số ca sinh.
2. **Cờ không áp dụng (`not_applicable`) ở điều trị vô sinh:** `fertility_drugs` và `assisted_reproduction` mang mã `'X'` ở **3.522.245 ca (`95,98 %`)** do người mẹ không điều trị vô sinh (`infertility_treatment = FALSE`), đồng thời có **62.779 ca (`1,71 %`)** thuộc bang không báo cáo (`not_reported`, cao hơn mức 5.594 ca của các biến `RF_*` khác).
3. **Tỷ lệ gán thay (imputation) của nguồn:** `mother_race6` được NCHS gán thay ở **6,97 %** số ca (`255.674` dòng), cao hơn nhiều so với `marital_status` (`0,07 %`) và `mother_age_years` (`0,01 %`). Member 5 có thể dùng cột `mother_race_status = 'imputed'` để kiểm tra độ nhạy (sensitivity analysis) của mô hình hồi quy.

---

## 4. Truy vấn mẫu nối `birth_event` và `maternal_factor`

```sql
-- Tỷ lệ sinh non (PTB) theo tiền sử sinh non của mẹ năm 2021 (chỉ khu vực có báo cáo và đã biết giá trị)
SELECT
    m.prior_preterm_birth,
    count(*) AS n_births,
    count_if(b.is_preterm) AS n_preterm,
    ROUND(100.0 * count_if(b.is_preterm) / count(*), 2) AS ptb_pct
FROM lakehouse.silver.birth_event AS b
INNER JOIN lakehouse.silver.maternal_factor AS m
    ON b.data_year = m.data_year AND b.record_key = m.record_key
WHERE
    b.data_year = 2021
    AND b.in_us_total
    AND b.is_preterm IS NOT NULL
    AND m.prior_preterm_birth IS NOT NULL
GROUP BY m.prior_preterm_birth
ORDER BY m.prior_preterm_birth DESC;
```

## 5. Thay đổi ở 0.3.0 (15/12/2026)

- **Sửa lỗi:** trước 0.3.0, các biến có cờ báo cáo `F_*` vẫn giữ giá trị NCHS khi `*_status = 'not_reported'` (năm 2021 khoảng 5.200–5.500 dòng mỗi biến; Member 3 phát hiện). Nay cột giá trị là NULL đúng như contract mục 3.2; test `assert_missing_value_is_null` kiểm mọi cặp `<cột>`/`<cột>_status`.
- `bmi` và `bmi_recode6` dùng cờ `F_M_HT` (User Guide 2021, vị trí 287: "Use reporting flag in field 282").
- **Cột mới:** `bmi_recode6` (`BMI_R`: 1 thiếu cân < 18,5 … 6 béo phì độ III ≥ 40) và `weight_gain_recode5` (`WTGAIN_REC`: 1 dưới 11 lb … 5 từ 41 đến 98 lb), mỗi cột có `_status`, nhãn trong `ref__nchs_code`. 2021: 3.613.664 ca có `bmi_recode6` hợp lệ, 5.638 ca `not_reported`.
