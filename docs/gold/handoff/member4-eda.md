# Member 4 - EDA và business review cho Gold Release R2

## Điểm bắt đầu

M4 dùng `manifest.json` trong package để chọn đúng file, grain và snapshot. Không bắt đầu từ facts cấp record. Các nhóm phân tích chính:

| Câu hỏi | File ưu tiên | Trạng thái |
|---|---|---|
| PTB/LBW theo năm và education | `dashboard-review/natality_core__mart_ptb_lbw_rate.csv` | Review nội bộ |
| Xu hướng sinh/PTB/LBW theo tháng | `dashboard-review/natality_core__mart_birth_trend.csv` | Review nội bộ |
| VLBW/ELBW theo năm/tháng | `dashboard-review/natality_extension__mart_birth_weight_outcome.csv` | Review nội bộ |
| BMI và mức tăng cân tuyệt đối | `dashboard-review/natality_anthropometry__mart_maternal_anthropometry_outcome.csv` | Review nội bộ; không phải guideline adherence |
| Yếu tố mẹ, trẻ và cross-tab | Ba file natality tương ứng trong `restricted-small-cell-review/` | Có small-cell rows |
| Chỉ số quốc gia WHO/UNICEF/WDI | `dashboard-review/country_health__*.csv` | Giữ source series và unit riêng |
| Tử vong sơ sinh | `dashboard-review/infant_mortality__mart_infant_death_trend.csv` | Descriptive numerator/trend |
| Tỷ suất tử vong sơ sinh | `methodology-review/infant_mortality__mart_infant_mortality_rate.csv` | Chưa duyệt occurrence/residence scope |
| TPEHG | Bốn summary CSV | Coverage exploratory rất hạn chế |

## Các quyết định M4 còn OPEN

1. Chọn cohort/estimand chính thức và quy tắc dùng resident, singleton hoặc population scope.
2. Chốt denominator outcome-known, missingness, source-imputed handling, roll-up và rounding cho từng KPI.
3. Duyệt semantics của source recodes, đặc biệt BMI và weight gain; weight gain hiện là mức tuyệt đối từ mã nguồn, không phải mức đạt khuyến nghị.
4. Duyệt cách so sánh source-series quốc gia. WHO, UNICEF và WDI không tự động tương đương chỉ vì cùng chủ đề.
5. Duyệt methodology infant mortality trước mọi diễn giải rate. Local codebooks xác nhận công thức US period total có trọng số nhưng chưa giải quyết occurrence-versus-residence denominator scope.
6. Phối hợp M6 về primary/complementary suppression, structural zero và nhãn hiển thị.

## Cảnh báo theo domain

- Natality 2021-2024 dùng các cohort exploratory chồng lấn. Không cộng cohort hoặc total với strata. Dùng `n_known_ga` cho PTB và `n_known_bw` cho LBW khi contract quy định như vậy.
- `UCODR130` trong dimension infant cause là raw code, chưa có label mapping cục bộ. Không tự gán tên nguyên nhân.
- World Bank WDI có 219.216/219.216 observations với `unit IS NULL`; WHO GHO và UNICEF không thiếu unit. Dùng metadata indicator/source và không tự suy đơn vị WDI.
- Overlap WHO-UNICEF LBW là so sánh nguồn có điều kiện, không phải bằng chứng hai series thay thế nhau.
- TPEHG chỉ có 3/300 recordings được stream, tương ứng 1.268.880/127.870.812 expected sample points (0,9923%). Không diễn giải summary như coverage toàn bộ cohort hoặc hiệu năng dự đoán.
- Small-cell rows trong package chưa bị suppress. File nằm trong `dashboard-review/` cũng chưa được phép public.

## Truy vấn snapshot-pinned mẫu

Khi dùng live catalog thay vì CSV, luôn ghim snapshot theo release manifest:

```sql
SELECT data_year,
       cohort_id,
       n_births,
       n_preterm,
       n_known_ga,
       ptb_pct,
       n_lbw,
       n_known_bw,
       lbw_pct
FROM lakehouse.gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate
FOR VERSION AS OF 6650065257414936580
WHERE stratum_type = 'all'
ORDER BY cohort_id, data_year;
```

Roll-up đúng:

```sql
SELECT cohort_id,
       100.0 * SUM(n_preterm) / NULLIF(SUM(n_known_ga), 0) AS ptb_pct,
       100.0 * SUM(n_lbw) / NULLIF(SUM(n_known_bw), 0) AS lbw_pct
FROM lakehouse.gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate
FOR VERSION AS OF 6650065257414936580
WHERE stratum_type = 'all'
GROUP BY cohort_id;
```

Các kết luận M4 phải ghi rõ product ID, snapshot, filters, numerator/denominator, unit và gate còn mở; không gọi candidate này là official/publication dataset.
