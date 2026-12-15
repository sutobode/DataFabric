# Silver đa nguồn: WHO, UNICEF, World Bank, NCHS Linked, PhysioNet TPEHG

> **Chủ sở hữu:** Member 2 · **Contract:** `docs/silver/contract.md` 0.3.0, mục 5.6–5.8
> **Code:** `transform/dbt/models/silver_multisource/`, `transform/dbt/macros/silver_common.sql`
> **Test:** `transform/dbt/tests/silver_multisource/`, test trong `models/silver_multisource/schema.yml`
> **Orchestration:** `orchestration/dags/silver_multisource.py` (tạo ở trạng thái tạm dừng)
> **Kết quả:** đo ngày 15/12/2026, **54/54 test đạt**

Từ 0.3.0, Silver không chỉ có NCHS Natality mà phủ mọi nguồn đã nạp vào Bronze. Năm bảng mới nằm trong namespace `silver`, dựng bằng một lệnh và mất khoảng 30 giây:

```bash
docker compose exec airflow dbt build -s silver_multisource --threads 1
```

Các bảng này nằm trong thư mục dbt riêng, để lệnh `dbt build -s silver` (NCHS, chạy từng năm) không dựng lại chúng 4 lần.

| Bảng | Nguồn Bronze | Grain | Số dòng |
|---|---|---|---:|
| `country_indicator` | `who_gho__*`, `unicef__nutrition_observations`, `worldbank__*` | nguồn × chỉ số × khu vực × `data_year` | 232.973 |
| `ref__country` | `worldbank__countries`, `who_gho__countries` | ISO3 (nước hoặc nhóm WDI) | 314 |
| `infant_outcome` | `nchs__linked_num_us`, `nchs__linked_num_territories` | một ca tử vong trẻ < 1 tuổi đã liên kết | 40.115 |
| `signal_record` | `physionet__tpehg_records` | một bản ghi EHG | 300 |
| `signal_sample` | `stream__tpehg_signal`, `physionet__tpehg_signals` | bản ghi × giây × tín hiệu | 63.444 |

## 1. `country_indicator`: chỉ số quốc gia

### Quy tắc biến đổi
- **Chỉ lấy `_source_version` mới nhất** của từng bảng Bronze (macro `latest_source_version`): WHO và UNICEF đang có hai version 2026-12-01 và 2026-12-03, mỗi version là một ảnh chụp đầy đủ. Gộp cả hai sẽ đếm mọi quan sát hai lần.
- **Dạng dài**, một cột giá trị `indicator_value` (DOUBLE), cùng `value_low`/`value_high` cho khoảng bất định. Các nguồn ghi số dưới dạng chuỗi (`"6.300000000"`, `''`) nên được ép kiểu; giá trị không ép được hoặc phần trăm nằm ngoài 0–100 thì `value_status = invalid` (thực tế có 0 dòng).
- **Mã chỉ số chung:** `ptb_rate_pct`, `ptb_births`, `lbw_prevalence_pct`; chỉ số WDI giữ mã nguồn dạng `sh_dyn_nmrt`.
- **Phân loại khu vực** (`area_type`): `country` / `region` / `income_group` / `world`, lấy từ `SpatialDimType` (WHO), `REPORTING_LVL` (UNICEF) và `region = 'Aggregates'` (WDI). Chỉ dòng `country` mới có `country_iso3`, là khoá nối giữa các nguồn.
- **Không đếm trùng LBW:** WHO `LBW_PREVALENCE` và UNICEF `NT_BW_LBW` là cùng bộ UNICEF-WHO Joint LBW Estimates 2023. UNICEF là nguồn chính (4 chữ số thập phân, có khoảng tin cậy); dòng WHO mang `is_primary_source = FALSE`. Trên 3.297 cặp nước-năm, hai nguồn lệch nhau tối đa 0,05 điểm %, trung bình 0,025 (do WHO làm tròn 1 chữ số).
- **WDI:** dòng không có `value` là năm không có số liệu, không phải quan sát, nên không đưa vào (167.016 trên 386.232 dòng).
- `estimate_type = 'modelled'` cho WHO và UNICEF (ước tính mô hình, không phải số đo), `source_series` cho WDI.

### Phủ dữ liệu (cấp quốc gia)

| Nguồn | Chỉ số | Số nước | Năm |
|---|---|---:|---|
| UNICEF | `lbw_prevalence_pct` (nguồn chính) | 157 | 2000–2020 |
| WHO | `lbw_prevalence_pct` (`is_primary_source = FALSE`) | 158 | 2000–2020 |
| WHO | `ptb_rate_pct`, `ptb_births` | 103 | 2010–2020 |
| World Bank | 22 chỉ số WDI | tối đa 214 | 1960–2025 |

### Ví dụ Việt Nam

| Chỉ số | 2000 | 2010 | 2020 | Nguồn |
|---|---:|---:|---:|---|
| LBW (%) | 9,91 (9,08–10,80) | 8,02 | 6,31 (5,37–7,40) | UNICEF |
| PTB (%) | — | 8,63 (5,60–13,13) | 8,59 (5,55–13,24) | WHO |
| Tử vong sơ sinh (‰) | 15,3 | 11,8 | 10,0 | World Bank `SH.DYN.NMRT` |

Khoảng bất định của PTB rất rộng (5,6–13,2 %), nên khi trình bày phải kèm khoảng, không chỉ đưa số điểm.

### Truy vấn mẫu
```sql
-- LBW và PTB quốc gia mới nhất, kèm nhóm thu nhập World Bank
SELECT c.country_iso3, r.country_name, r.wb_income_group, c.indicator_code,
       c.data_year, c.indicator_value, c.value_low, c.value_high, c.source_system
FROM lakehouse.silver.country_indicator AS c
LEFT JOIN lakehouse.silver.ref__country AS r ON c.country_iso3 = r.iso3
WHERE c.area_type = 'country' AND c.is_primary_source
  AND c.indicator_code IN ('lbw_prevalence_pct', 'ptb_rate_pct')
  AND c.data_year = 2020;
```

## 2. `infant_outcome`: tử vong trẻ dưới 1 tuổi (NCHS Linked)

### Quy tắc biến đổi
- Nguồn là file **numerator** (ca tử vong đã nối với giấy khai sinh), period 2023 và 2024, file US và lãnh thổ (chỉ PR, GU). **Không UNION với `birth_event`**: file denominator của Linked chính là các ca sinh Natality, nên mẫu số lấy từ `silver.birth_event`.
- Tên cột Linked khác Natality: `BRTHWGT` (không phải `DBWT`). File lãnh thổ có thêm 18 cột địa lý, nên model chỉ chọn các cột dùng chung, cộng thêm `OSTATE`.
- Khoá `record_key` theo phương án B (hash nội dung + `dup_ordinal`), giống `birth_event`.
- `BWTIMP = 1` (NCHS điền cân nặng): `birth_weight_status = 'imputed'`, `bw_method = 'unknown'`, cờ `bw_imputed`. Có 828 ca (2023) và 850 ca (2024) như vậy.
- `age_at_death_group`: `early_neonatal` (< 7 ngày), `late_neonatal` (7–27), `postneonatal` (28–364).
- `sample_weight` = `RECWT`, **chỉ dùng cho tỷ suất period**. `cohort_seqnum`/`cohort_death_year` là khoá cohort nội bộ của NCHS Linked; không dùng để liên kết với nguồn cá thể khác (điều khoản NCHS).

| Năm | File | Ca tử vong | Có trọng số | Sơ sinh (< 28 ngày) |
|---|---|---:|---:|---:|
| 2023 | US | 19.947 | 20.190 | 12.936 |
| 2023 | lãnh thổ | 170 | 170 | 121 |
| 2024 | US | 19.836 | **20.081** | 13.089 |
| 2024 | lãnh thổ | 162 | 162 | 101 |

### Kết quả: tỷ suất tử vong trẻ dưới 1 tuổi theo sinh non, US 2024

| Nhóm | Ca sinh (`birth_event`) | Ca tử vong có trọng số | Tỷ suất (‰) |
|---|---:|---:|---:|
| Sinh non (< 37 tuần) | 377.948 | 13.032 | **34,48** |
| Đủ tháng | 3.255.879 | 6.828 | **2,10** |
| Không rõ tuổi thai | 4.609 | 221 | 48,05 |
| **Tổng** | 3.638.436 | 20.081 | **5,52** (khớp User Guide) |

Trẻ sinh non chỉ chiếm 10,4 % số ca sinh nhưng chiếm 65 % số ca tử vong; tỷ suất tử vong cao gấp khoảng 16 lần trẻ đủ tháng. Đây là số mô tả hồi cứu, không phải quan hệ nhân quả.

```sql
WITH d AS (
    SELECT is_preterm, sum(sample_weight) AS deaths
    FROM lakehouse.silver.infant_outcome
    WHERE data_year = 2024 AND in_us_total GROUP BY is_preterm
), b AS (
    SELECT is_preterm, count(*) AS births
    FROM lakehouse.silver.birth_event
    WHERE data_year = 2024 AND in_us_total GROUP BY is_preterm
)
SELECT b.is_preterm, b.births, d.deaths, round(1000 * d.deaths / b.births, 2) AS imr_per_1000
FROM b LEFT JOIN d ON b.is_preterm IS NOT DISTINCT FROM d.is_preterm;
```

Lưu ý: tử số là ca **chết trong năm 2024** (period, có cả trẻ sinh 2023), mẫu số là ca **sinh năm 2024**. Đây đúng là định nghĩa tỷ suất period của NCHS.

## 3. `signal_record` và `signal_sample`: tín hiệu EHG (PhysioNet TPEHG)

- `signal_record`: 300 bản ghi, **38 sinh non** (tuổi thai lúc sinh < 37; bản ghi đúng 37,0 tuần là đủ tháng), 162 ghi sớm (< 26 tuần). Trường lâm sàng ghi `None` thì chuyển thành NULL với `_status = unknown` (ví dụ tuổi mẹ thiếu ở 47 bản ghi). `ga_method = unknown` vì nguồn không ghi phương pháp.
- `signal_sample`: giải mã JSON của Kafka, một dòng là một giây của một tín hiệu (20 mẫu ADC và giá trị mV = `(adc − adc_zero) / adc_gain`).
  - **Khử trùng phát lại:** mỗi lần replayer khởi động lại sẽ phát lại cả bản ghi với `session` mới. Bronze có 4 session cho mỗi bản ghi (21.148 message), Silver giữ bản nhận đầu tiên của mỗi (bản ghi, giây), còn 5.287 giây × 12 tín hiệu. Số lần nhận được ghi ở `n_deliveries`.
  - `in_filter_transient`: 180 giây đầu và cuối của các kênh đã lọc cần bỏ, theo khuyến cáo PhysioNet (9.720 dòng).
  - Ba bản ghi đã stream (`tpehg1007`, `tpehg1137`, `tpehg546`) đều đủ số giây (`is_stream_complete`).
- **Giới hạn:** đây là mẫu nghiên cứu có chọn lọc ở Slovenia (1997–2005). Tỷ lệ 38/300 không phải tỷ lệ sinh non của quần thể.

## 4. Kiểm thử

| Test | Kiểm tra |
|---|---|
| `unique_combination` (2 test) | Khoá grain của `country_indicator` duy nhất; mỗi (chỉ số, khu vực, năm) chỉ có một nguồn chính |
| `assert_country_indicator_reconciles_with_bronze` | Số dòng Silver = Bronze (version mới nhất, WDI bỏ năm trống); mốc Việt Nam 2020: UNICEF LBW 6,3112 %, WHO PTB 8,59 % |
| `assert_infant_outcome_reconciles_with_bronze` | Số dòng theo năm và file = Bronze; tổng trọng số 2024 US = 20.081 |
| `assert_signal_record_matches_source` | 300 bản ghi, 38 sinh non, bản ghi đã stream đủ số giây |
| `unique_combination` trên `signal_sample`, `relationships` sang `signal_record` | Mỗi (bản ghi, giây, tín hiệu) xuất hiện một lần |
| `not_null`, `unique`, `accepted_values` | Khoá, trạng thái, miền giá trị |

## 5. Chưa làm
- Bảng chuẩn INTERGROWTH-21st cho SGA: chưa có nguồn Bronze (team-guide B1).
- Đặc trưng tín hiệu (file `.fvl`, `tpehgdb.smr`) mới nằm ở raw, chưa nạp Bronze.
- Silver cho file denominator của Linked: không cần, vì trùng Natality.
- Quality gate kiểu G00 (DQ Bronze phải đạt) cho các nguồn này: hiện mới đối soát số dòng.
