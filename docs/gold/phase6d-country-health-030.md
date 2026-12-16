# Phase 6D — Gold đa nguồn sức khỏe quốc gia trên Silver 0.3.0

**Trạng thái:** `COMPLETED_EXPLORATORY_NOT_PUBLISHED` · 16/12/2026  
**Candidate được chấp nhận:** `lakehouse.gold_test_country_health_030_06`  
**Runner:** `transform/jobs/gold_country_health.py` · dbt tag `country_health`

## 1. Nguồn, grain và mô hình

Đầu vào được ghim vào hợp đồng 0.3.0:

| Quan hệ | Snapshot | Số dòng |
|---|---:|---:|
| `lakehouse.silver_030.country_indicator` | `724860652191518143` | 232.973 |
| `lakehouse.silver_030.ref__country` | `3199521288385298021` | 314 |

SHA-256 gói Silver: `994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850`.
Fact giữ đúng grain Silver: một quan sát theo source-series × khu vực nguồn × năm; `indicator_key` là duy nhất. Toàn bộ 232.973 quan sát và các trường giá trị/trạng thái/đơn vị/nguồn được giữ lại, không gộp các nguồn.

| Bảng candidate | Grain / vai trò | Dòng | Snapshot |
|---|---|---:|---:|
| `dim_country_area` | ISO3 dùng chung cho quốc gia; vùng/nhóm/world giữ khóa riêng theo nguồn, loại vùng và mã nguồn | 503 | `4686650191838272985` |
| `dim_health_indicator` | Một source-series (`source_system`, `source_indicator_code`) | 26 | `8226054482397951503` |
| `fact_country_indicator` | Quan sát nguồn × vùng nguồn × năm | 232.973 | `1751994436743934841` |
| `mart_country_health_trend` | Quan sát primary-source trong phạm vi phân tích; thay đổi chỉ tính giữa hai năm liên tiếp hợp lệ | 90.587 | `7619147672260826432` |
| `mart_country_indicator_coverage` | Source-series × loại vùng × mã loại vùng; đếm quan sát và overlap được tài liệu hóa | 86 | `5250814249065480695` |

Tên `dim_country_area` được dùng thay `dim_country` vì bảng cần biểu diễn cả aggregate do nguồn công bố; không coi vùng, nhóm thu nhập hay world là quốc gia. Candidate 06 ghi lineage đầy đủ và member provenance cho `lakehouse.silver_030.*`.

## 2. Phủ nguồn và đối chiếu

Silver chứa 26 source-series từ WHO (3), UNICEF (1) và World Bank WDI (22), với 232.973 quan sát; tất cả có `value_status='valid'` (0 unknown/invalid). Đây không có nghĩa mọi country-year đều có dữ liệu: năm thiếu là không có quan sát, không được biến thành số 0. `ref__country` có 314 dòng; kiểm tra ISO3 quốc gia quan sát được không ánh xạ sang reference bằng 0.

13 series được đưa vào phạm vi trend theo phân loại/domain trong `dim_health_indicator`: PTB/LBW, sức khỏe mẹ, sức khỏe sinh sản và sống còn trẻ em. 13 series còn lại vẫn nằm trong fact và coverage dưới `context_indicator`. Phủ tiêu biểu: UNICEF LBW 157 quốc gia-năm theo từng nước trong 2000–2020; WHO LBW 158 trong 2000–2020; WHO PTB rate/count 103 trong 2010–2020; WDI từng chỉ số có phủ khác nhau (tối đa 217 quốc gia, năm tùy series).

Chỉ so sánh WHO `LBW_PREVALENCE` với UNICEF `NT_BW_LBW`: hợp đồng Silver mô tả cùng UNICEF-WHO Joint LBW Estimates; cả hai là ước tính modelled theo ISO3-năm, `percent`. Overlap có 3.297 country-years: 1 giá trị bằng nhau, 3.296 khác nhau; MAE `0,02547` điểm phần trăm, cực đại `0,05` điểm phần trăm (WHO làm tròn). Cả hai nguồn và provenance vẫn được giữ; không áp dụng priority ngoài `is_primary_source` từ Silver. Không gộp các series chỉ vì tên/chủ đề giống nhau.

Giới hạn: WDI `unit` đang NULL trong Silver; không tự suy diễn đơn vị từ mã/tên. Dữ liệu không có các chiều dân số/giới tính đủ để chuẩn hóa tùy ý. Không cộng/average rate giữa quốc gia, không tự tính regional roll-up và không nối dữ liệu tổng hợp quốc gia với Natality cá thể.

## 3. Acceptance và preservation

`dbt build --select tag:country_health --threads 1`: 5 model, 51/51 test đạt. Acceptance read-only: source-to-fact khác biệt 0; fact rows = distinct keys = 232.973; khóa dimension thiếu/trùng, quan hệ dimension sai và country member-provenance sai đều 0; trend khớp tập kỳ vọng 90.587 dòng (hai chiều EXCEPT đều 0); coverage roll-up sai 0. Candidate build + acceptance mất 99,215 giây.

Preservation trước/sau: **104/104 Silver/Gold heads không đổi**; hai head Silver vẫn đúng snapshot đã ghim. Candidate không tạo publication, chưa được duyệt public serving (`is_safe_for_public_serving=false`).

Candidate `...030_05` và các lần thử 01–04 được giữ nguyên trong `backups/phase6d-country-health-030-*`. 01 dừng pre-DDL; 02–04 build dở; 05 đủ bảng nhưng acceptance ban đầu gặp lỗi kiểm tra kết quả Trino. Validation-only 01 giữ lại lỗi so sánh list/tuple từ driver; sau khi sửa, validation-only 02 chấp nhận 05. Rà lineage sau đó phát hiện `member_source` của 05 còn tên namespace Silver cũ; không sửa/ghi đè candidate này. Đã sửa model và acceptance gate, sau đó tạo mới và xác nhận candidate 06.

Evidence chấp nhận cuối: `backups/phase6d-country-health-030-06/acceptance.json`, `inputs.json`, `dbt-build.stdout.log`, `dbt-build.stderr.log`. Các lần validation-only: `backups/phase6d-country-health-030-validation-01/` và `...validation-02/`. Candidate 05 chưa bị xóa hay thay đổi.

## 4. Ví dụ OLAP cho M4/M6

```sql
-- So sánh các quốc gia theo WHO PTB rate trong một năm; không tính lại regional rate.
SELECT c.country_iso3, c.area_name, f.data_year, f.indicator_value, f.unit
FROM lakehouse.gold_test_country_health_030_06.fact_country_indicator AS f
JOIN lakehouse.gold_test_country_health_030_06.dim_country_area AS c
  ON f.country_area_key = c.country_area_key
WHERE f.source_system = 'who_gho'
  AND f.source_indicator_code = 'PRETERMBIRTH_RATE'
  AND f.area_type = 'country' AND f.data_year = 2020
ORDER BY f.indicator_value DESC;

-- Trend Việt Nam; delta chỉ có nghĩa khi mart đánh dấu năm liền trước hợp lệ.
SELECT data_year, indicator_value, change_from_previous_year, value_low, value_high, unit
FROM lakehouse.gold_test_country_health_030_06.mart_country_health_trend
WHERE country_iso3 = 'VNM' AND source_system = 'who_gho'
  AND source_indicator_code = 'PRETERMBIRTH_RATE' AND area_type = 'country'
ORDER BY data_year;

-- Aggregate do chính nguồn cung cấp; giữ riêng source_area_type và không cộng country rows.
SELECT source_system, source_area_type, area_code, area_name, data_year, indicator_value, unit
FROM lakehouse.gold_test_country_health_030_06.fact_country_indicator
WHERE source_indicator_code = 'LBW_PREVALENCE' AND area_type IN ('region', 'world')
  AND source_system = 'who_gho'
ORDER BY source_area_type, area_code, data_year;

-- Coverage quan sát được và overlap WHO–UNICEF đã xác nhận.
SELECT source_system, source_indicator_code, area_type, source_area_type,
       n_observations, n_valid, n_unknown, n_invalid,
       n_comparable_country_years, n_equal_values, n_different_values,
       mean_absolute_difference, max_absolute_difference
FROM lakehouse.gold_test_country_health_030_06.mart_country_indicator_coverage
WHERE source_indicator_code IN ('LBW_PREVALENCE', 'NT_BW_LBW');
```

## 5. Bàn giao và bước kế tiếp

- **M4:** rà soát định nghĩa từng chỉ số, đơn vị WDI còn thiếu, phạm vi 13 indicator và quy tắc so sánh LBW; không diễn giải tương quan là nhân quả.
- **M6:** có thể dùng candidate chưa publish cho prototype dashboard sau khi nhận quyết định truy cập/serving và suppression phù hợp; chưa có phê duyệt công bố.
- Tiếp theo: M4 xác nhận nghiệp vụ và cách hiển thị khoảng bất định; M6 chốt đối tượng, privacy/suppression và serving gate. Sau đó mới xem xét sản phẩm đã duyệt—không dùng candidate exploratory làm nguồn công khai mặc định.
