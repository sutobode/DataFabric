# Bàn giao Silver → Gold (Member 2 → Member 3)

> Đọc kèm: `docs/silver/contract.md` (hợp đồng dữ liệu, bản nháp 0.2.1), `docs/silver/birth_event.md`, `docs/silver/maternal_factor.md`, `docs/team-guide.md` B2.
> Trạng thái: Silver NCHS Natality **2021–2024** dựng và kiểm trên dữ liệu thật ngày 07/12/2026. Năm **2025 là locked test**, chưa dựng (contract mục 1.3).

## 1. Bảng Gold được đọc

| Bảng | Grain | Khoá | Dùng cho |
|---|---|---|---|
| `silver.birth_event` | 1 dòng = 1 bản ghi khai sinh (ca sinh sống); partition `data_year` | `record_key` | `fact_birth_outcome`, mart PTB/LBW |
| `silver.maternal_factor` | 1–1 với `birth_event`; partition `data_year` | `record_key` | dimension / mart yếu tố nguy cơ của mẹ |
| `silver.ref__nchs_code` | 1 dòng = 1 mã của 1 biến | (`variable`, `code`, `valid_from_year`) | nhãn cho dimension (mục 4) |
| `silver.dq_metrics` | run × năm × file × biến × chỉ số (chỉ ghi thêm) | (`run_id`, `stage`, `source_file_kind`, `data_year`, `variable`, `metric`, `rule_id`) | mart chất lượng dữ liệu cho Member 6 |

**Không đọc** (không thuộc giao diện, contract mục 1.1, 5.4, 9):
- `stg_nchs_natality`, `stg_nchs_natality__hashed`: bảng nội bộ, có thể đổi mà không báo trước.
- `quarantine__birth_event`: dữ liệu cá thể, chỉ dùng nội bộ. Gold dùng số đếm trong `dq_metrics`.
- `sim__*`: dữ liệu **giả lập** để kiểm thử quality gate, không bao giờ vào KPI.

## 2. Quy tắc bắt buộc khi dùng

1. **Nối bảng** bằng `record_key` **và** `data_year` (để Trino chỉ đọc partition cần), luôn có `WHERE data_year = …` ở cả hai bảng.
2. **Mẫu số:**
   - PTB: `count(is_preterm)` (bỏ ca không rõ tuổi thai); LBW: `count(is_lbw)`.
   - Yếu tố của mẹ: chỉ lấy dòng có `<biến>_status IN ('valid', 'imputed')`. Hai trạng thái phải tách khỏi mẫu số là `not_reported` (khu vực không thu thập mục đó) và `unknown`. Ví dụ hôn nhân: 11 % ca sinh thuộc khu vực không thu thập; tính chúng vào mẫu số làm tỷ lệ chưa kết hôn thấp đi khoảng 4,5 điểm % (`dq_metrics`, contract 0.1.4).
3. **Cohort** (Silver chỉ gắn cờ, không lọc):

   | Cần | Điều kiện |
   |---|---|
   | Số "United States" của CDC (khớp số tham chiếu) | `in_us_total` |
   | Theo nơi cư trú (bỏ cư dân nước ngoài) | `in_us_total AND in_cohort_resident` |
   | Đơn thai (SGA theo INTERGROWTH-21st) | `is_singleton` |
   | Lãnh thổ (PR, GU, VI, AS, MP) | `geo_scope = 'TERRITORY'`, chi tiết ở `territory_code`. **Không cộng** vào số US |
4. **Không tự giải mã lại Bronze**, không đọc vượt tầng. Thiếu cột thì yêu cầu Member 2 bổ sung (thêm cột là thay đổi `minor` của contract).
5. **Mart công bố** (`gold.mart_*`): lưu cả tử số và mẫu số; ẩn ô < 10 bằng macro có sẵn `{{ suppress_small_cell('n_preterm') }}` kèm cờ `n_preterm_suppressed` (team-guide B2).
6. **`dq_metrics`:**
   - Chỉ lấy lần đo mới nhất mỗi năm: `max_by(run_id, measured_at)` theo `data_year`.
   - **Lọc `source_system = 'nchs_natality'`.** Bảng còn có các dòng của bộ giả lập (`sim_nchs_2021`), dùng để báo cáo recall/precision của gate, không phải số liệu dân số.
   - `metric_value` là phần trăm với `*_rate`, đơn vị gốc với `mean`, số đếm với `*_count`.
7. **Không đặt** biến `table_prefix` hay `nchs_source_prefix` khi build Gold: hai biến này chỉ dùng cho integration test (macro `generate_alias_name` thêm tiền tố vào **mọi** model).

## 3. Giới hạn tài nguyên (đo trên Trino 1 GB heap, 512 MB/query)

- Chạy dbt với **`--threads 1`**. Hai model NCHS chạy song song đã làm Trino hết heap và tự khởi động lại.
- Bảng Gold mức cá thể (`fact_birth_outcome`): dựng **từng năm một**, dùng lại hai macro trong `transform/dbt/macros/nchs.sql`:
  ```sql
  {{ config(
      materialized='incremental',
      incremental_strategy='append',
      properties={'partitioning': "ARRAY['data_year']"},
      pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
  ) }}
  SELECT ... FROM {{ ref('birth_event') }} WHERE data_year IN ({{ var('data_years') | join(', ') }})
  ```
- Join `birth_event` × `maternal_factor` trong **một năm** chạy được (khoảng 25 giây cho truy vấn tổng hợp ở mục 5). Chưa thử join nhiều năm cùng lúc.
- **Cách nhanh, không cần dựng lại:** nạp gói Silver có sẵn (`datafabric-silver-<utc>.tar`, khoảng 2,3 GB, phát cùng snapshot Bronze qua kênh nội bộ). Bản hiện hành là `datafabric-silver-20261215T094743Z.tar` (contract 0.3.0, 11 bảng gồm cả bảng đa nguồn); đã nạp gói 07/12 thì chạy lại với `--replace`. Mất khoảng 2–3 phút, kết quả giống hệt bảng gốc (đã đối chiếu kiểu cột, số dòng, tổng kiểm từng năm). Hướng dẫn chi tiết nằm trong `README.md` của gói.
  ```bash
  docker compose run --rm --no-deps -v "<thư mục chứa gói>:/package" --entrypoint python airflow \
    -m transform.jobs.silver_package import /package/<tên gói>.tar      # thêm --replace để ghi đè
  ```
  Người giữ Silver tạo gói bằng lệnh `... silver_package export /package` (xem docstring `transform/jobs/silver_package.py`). Gói chứa dữ liệu cá thể NCHS: chỉ chia sẻ trong nhóm.
- Hoặc tự dựng: mỗi thành viên có lakehouse riêng, dựng Silver mất khoảng 8–10 phút/năm.
  ```bash
  git pull
  docker compose exec airflow dbt seed -s ref__nchs_code ref__kpi_reference
  for y in 2021 2022 2023 2024; do
    docker compose exec airflow dbt build -s silver --threads 1 --vars "{data_years: [$y]}"
  done
  ```

## 4. Nhãn cho dimension: cột Silver → `ref__nchs_code.variable`

Mọi mã đã đối chiếu với NCHS User Guide 2021 (`verified_against = 'UG2021'`). Nối theo `r.variable = '<variable>' AND r.code = <cột Silver> AND data_year BETWEEN r.valid_from_year AND r.valid_to_year`.

| Bảng | Cột Silver | `variable` | Ghi chú |
|---|---|---|---|
| `birth_event` | `residence_status` | `restatus` | 4 = cư dân nước ngoài |
| `birth_event` | `birth_place_recode` | `bfacil3` | 1 bệnh viện, 2 ngoài bệnh viện |
| `birth_event` | `plurality` (INTEGER, ép sang VARCHAR khi nối) | `dplural` | 4 = từ bốn thai |
| `birth_event` | `birth_order_in_set` (INTEGER) | `setorder_r` | 5 = thứ 5–16 |
| `birth_event` | `infant_sex` | `sex` | |
| `maternal_factor` | `mother_age_group9` | `mager9` | |
| `maternal_factor` | `mother_race6` | `mrace6` | |
| `maternal_factor` | `mother_hispanic` | `mhisp_r` | 0 = không Hispanic |
| `maternal_factor` | `mother_race_hispanic` | `mracehisp` | Nhóm chủng tộc/Hispanic dùng phổ biến nhất trong báo cáo CDC |
| `maternal_factor` | `mother_education` | `meduc` | |
| `maternal_factor` | `payment_source` | `pay_rec` | |
| `maternal_factor` | `bmi_recode6` (0.3.0) | `bmi_r` | 1 thiếu cân … 6 béo phì độ III |
| `maternal_factor` | `weight_gain_recode5` (0.3.0) | `wtgain_rec` | Tăng cân tuyệt đối, không phải phân loại theo khuyến nghị |
| cột BOOLEAN (`RF_*`, `wic`…) | — | `_yn_item` | Silver đã đổi sang TRUE/FALSE; nhãn trạng thái nằm ở `*_status` |

Các cột đã là nhãn sẵn, không cần nối: `gestational_age_category`, `birth_weight_category`, `delivery_method`, `marital_status`, `geo_scope`.

## 5. Truy vấn mẫu (đã chạy thử trên dữ liệu thật 2021)

PTB theo học vấn mẹ, file US, mẫu số chuẩn, có nhãn:

```sql
SELECT
    b.data_year,
    m.mother_education,
    r.label_en AS mother_education_label,
    count(*) AS n_births,
    count_if(b.is_preterm) AS n_preterm,
    count(b.is_preterm) AS n_births_known_ga,
    round(100.0 * count_if(b.is_preterm) / count(b.is_preterm), 2) AS ptb_pct
FROM lakehouse.silver.birth_event AS b
INNER JOIN lakehouse.silver.maternal_factor AS m
    ON b.record_key = m.record_key AND b.data_year = m.data_year
LEFT JOIN lakehouse.silver.ref__nchs_code AS r
    ON r.variable = 'meduc' AND r.code = m.mother_education
    AND b.data_year BETWEEN r.valid_from_year AND r.valid_to_year
WHERE
    b.data_year = 2021 AND m.data_year = 2021
    AND b.in_us_total
    AND m.mother_education_status IN ('valid', 'imputed')
GROUP BY b.data_year, m.mother_education, r.label_en
ORDER BY m.mother_education;
```

Kết quả để tự kiểm: PTB 12,47 % (lớp 9–12 chưa tốt nghiệp) so với 8,69 % (cử nhân); 8 nhóm, tổng 3.607.726 ca có học vấn hợp lệ.

## 6. Lên lịch Gold

DAG Gold đặt `schedule` theo Asset do `silver_birth_event` phát khi mọi gate đạt:

```python
schedule=[
    Asset("iceberg://lakehouse/silver/birth_event"),
    Asset("iceberg://lakehouse/silver/maternal_factor"),
    Asset("iceberg://lakehouse/silver/dq_metrics"),
]
```

DAG `silver_birth_event` đang tạo ở trạng thái **tạm dừng** cho đến khi contract được duyệt; trước đó dựng Silver bằng lệnh ở mục 3.

## 7. Giới hạn cần biết

| Giới hạn | Ảnh hưởng tới Gold |
|---|---|
| Contract còn là bản nháp (0.3.0) | Tên cột có thể đổi đến khi lên 1.0.0; mọi thay đổi `major` cần ADR và báo trước |
| `record_key` dùng phương án B (hash nội dung, chờ R1 của Member 1) | Ổn định với cùng `_source_version`; nếu NCHS phát hành lại một năm thì khoá năm đó đổi. Không dùng `record_key` làm khoá lâu dài ngoài lakehouse |
| G08 (cặp tuổi thai–cân nặng bất hợp lý) chưa cài, chờ D5 | `quality_flags` chưa có `ga_bw_implausible` |
| Gate fail chỉ báo lỗi, không chặn ghi | Gold chỉ nên chạy theo Asset (Asset không được phát khi gate fail) |
| 2025 chưa dựng | Không đưa 2025 vào Gold cho đến khi Member 5 dùng làm locked test |
| NCHS không có địa lý ở file US | Không có dimension bang/hạt cho US |

## 8. Thay đổi ở 0.3.0 (15/12/2026): Gold cần biết

1. **Sửa lỗi `not_reported` còn giá trị** (Member 3 phát hiện ở `docs/gold/silver-compatibility.md`). Từ 0.3.0, khi `*_status = 'not_reported'` thì cột giá trị là NULL, cho mọi biến có cờ `F_*` của `maternal_factor` và `delivery_method` của `birth_event`. Theo `silver-compatibility.md`, Gold Foundation xác định nhóm eligible bằng `_status`, nên các mart dựa trên `_status` không đổi. Mart nào đếm hoặc nhóm theo cột giá trị mà không lọc `_status` thì cần kiểm lại (mình chưa rà từng mart của Phase 3E–3I). Test `assert_missing_value_is_null` chặn lỗi này tái diễn.
2. **Snapshot Silver mới:** 2021–2024 đã dựng lại, nên ID snapshot ghim trong `silver-compatibility.md` không còn là snapshot hiện hành (vẫn đọc được bằng time travel trong 60 ngày). Dòng mới mang `silver_contract_version = '0.3.0'`. Gold đã hoàn tất review/gate Phase 6B cho namespace cô lập `silver_030`; xem `docs/gold/phase6b-silver-030-compatibility.md`. Chưa dựng hoặc publish candidate mới.
3. **Cột mới cho Phase 3G:** `bmi_recode6` (BMI_R) và `weight_gain_recode5` (WTGAIN_REC), kèm `_status` và nhãn trong `ref__nchs_code` (đối chiếu UG2021). `BMI`/`BMI_R` dùng cờ `F_M_HT` đúng như User Guide ghi.
4. **Bảng đa nguồn mới** (`docs/silver/multisource.md`, contract 5.6–5.8):

| Bảng | Grain | Dùng cho |
|---|---|---|
| `silver.country_indicator` | nguồn × chỉ số × khu vực × `data_year` (WHO, UNICEF, World Bank) | mart so sánh quốc tế, Việt Nam; lọc `area_type = 'country'` và `is_primary_source` |
| `silver.ref__country` | ISO3 | dimension nước: vùng WHO, vùng và nhóm thu nhập World Bank |
| `silver.infant_outcome` | ca tử vong trẻ < 1 tuổi (NCHS Linked, period 2023–2024) | tỷ suất tử vong theo PTB/LBW: tử số `sum(sample_weight)`, mẫu số từ `birth_event` |
| `silver.signal_record`, `silver.signal_sample` | bản ghi TPEHG; bản ghi × giây × tín hiệu | Member 5 (mô hình tín hiệu); không dùng cho tỷ lệ quần thể |

## 9. Việc Member 3 cần làm trên PR #1

- [ ] Review và approve PR #1 (team-guide yêu cầu ít nhất 1 người review).
- [ ] Xác nhận contract mục 4–5 (grain, khoá, cột) và mục 10 (giao diện).
- [ ] Chốt **D2** (US và lãnh thổ chung một bảng, phân biệt bằng `geo_scope`) và **D7** (một bảng mã chung `ref__nchs_code`).
- [ ] Báo Member 2 nếu Gold cần thêm cột hoặc nhãn chưa có.
