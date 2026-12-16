# Member 6 - visualization cho Gold Release R2

## Quy tắc chọn dữ liệu

M6 bắt đầu từ package `C:\DataFabricPackages\gold_release_030_r2_handoff_02`, không từ record-level tables. Folder là access/review classification, không phải publication approval.

| Folder | Có thể làm | Không được làm |
|---|---|---|
| `dashboard-review/` | Prototype dashboard nội bộ, giữ watermark unpublished | Public serving hoặc external download |
| `restricted-small-cell-review/` | Review có kiểm soát để thiết kế suppression | Đưa thẳng lên dashboard dùng chung |
| `methodology-review/` | Review công thức/chú thích với M4 | Trình bày rate như KPI đã duyệt |
| `reference/` | Label/filter metadata nội bộ | Suy diễn label không có trong source |

## Table-to-chart map

| CSV | Chart phù hợp | Filters/annotations bắt buộc |
|---|---|---|
| `natality_core__mart_ptb_lbw_rate.csv` | KPI + yearly line | Cohort, stratum, numerator, known denominator, missing count |
| `natality_core__mart_birth_trend.csv` | Monthly line | Năm, cohort, structural-zero note |
| `natality_extension__mart_birth_weight_outcome.csv` | Year/month line cho LBW/VLBW/ELBW | Threshold labels và nesting note |
| `natality_anthropometry__mart_maternal_anthropometry_outcome.csv` | Dot/bar descriptive | BMI/source weight-gain category; không ghi guideline adherence |
| `country_health__mart_country_health_trend.csv` | Country/source series line | Source system, indicator, unit, area type |
| `country_health__mart_country_indicator_coverage.csv` | Coverage matrix/bar | Source series và area type |
| `infant_mortality__mart_infant_death_trend.csv` | Yearly count/weighted estimate | Scope và measure type |
| `infant_mortality__mart_infant_mortality_rate.csv` | Methodology-only table | Per 1.000 births; occurrence/residence warning |
| `tpehg_overall_coverage_summary.csv` | Coverage callout | 3/300 recordings, 0,9923% points; không phải model result |

Các file restricted có thể dùng để thiết kế chart nhưng phải chờ suppression artifact mới. Không lấy raw file restricted rồi ẩn bằng frontend; suppression phải được áp dụng và kiểm chứng ở serving dataset/export.

## Privacy và suppression

- `suppression_approved=false` cho mọi export. `dashboard-review` chỉ có nghĩa checks hiện tại không phát hiện row có tracked count 1-9; không chứng minh disclosure-safe.
- Các accepted products restricted có 1.188 rows nơi ít nhất một tracked count nằm trong 1-9. Đây là row count, không phải tổng số small cells.
- Primary suppression `<10`, complementary suppression, totals, differencing, filters và download behavior vẫn cần M4/M6 duyệt.
- Structural zero, missing denominator và suppressed value là ba trạng thái khác nhau; không hiển thị cùng một ký hiệu.
- Không expose record keys, hashes, record IDs, microdata hoặc raw signal. Bốn TPEHG summaries đã được kiểm không chứa `record_id`.

## Semantic rules

- Hiển thị numerator, denominator và missing count cùng rate khi có thể.
- Roll-up bằng `SUM(numerator) / SUM(denominator)`; không `AVG(rate)`.
- Không cộng cohort chồng lấn, total với strata, factor breakdown với nhau, source series khác đơn vị, hoặc cause/profile categories khi grain không cho phép.
- Giữ source attribution cho WHO, UNICEF, World Bank, NCHS và PhysioNet. WDI unit đang NULL ở toàn bộ 219.216 observations, vì vậy không tự thêm unit vào chart.
- `UCODR130` là raw code, chưa có label; TPEHG coverage rất partial; infant mortality rate chỉ methodology review.

## Gate trước serving

1. M4 ký duyệt cohort, KPI, denominator, units, labels và methodology.
2. M4/M6 ký duyệt primary/complementary suppression và kiểm thử differencing/filter/download.
3. Tạo serving artifact mới từ snapshot-pinned inputs; không sửa package handoff.
4. Kiểm row counts, schema, checksum, chart filters và totals độc lập.
5. Cập nhật manifest approval thật với người/ngày/phạm vi; không suy approval từ technical PASS.
6. Chỉ sau authorization mới kích hoạt publication/access; hiện `public_serving_approved=false`.

Superset hoặc dashboard cũ không tự động được chuyển sang R2. Mọi dataset/chart phải trỏ đúng product/snapshot R2 hoặc serving artifact được duyệt, không dùng namespace legacy chỉ vì tên chart giống nhau.
