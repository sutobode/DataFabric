# Member 6 — Aggregate data consumer guide (unpublished)

Không triển khai dashboard trong pha này. Chỉ dùng các **aggregate candidates đã validated**, không đọc `stat_birth_analysis`, Foundation microdata, Silver/quarantine hoặc dữ liệu simulation để làm UI population metrics.

Đây là quy ước data-consumer contract, không thay thế cơ chế cấp quyền/publish chưa được triển khai.

| Product | Table trong catalog `lakehouse` | Grain / lưu ý |
|---|---|---|
| PTB/LBW | `gold_test_marts_2021_2024_01.mart_ptb_lbw_rate` | Năm × cohort × total/education category; không cộng total với strata |
| Monthly trend | `gold_test_marts_2021_2024_01.mart_birth_trend` | Năm/tháng × cohort; roll-up bằng summed numerators/denominators |
| Maternal descriptive | `gold_test_maternal_2021_2024_01.mart_maternal_risk` | Năm × cohort × factor × value/status; không cộng factors hoặc coi association là prediction |
| Data quality | `gold_test_dq_2021_2024_01.mart_data_quality` | Chọn metric family/layer, metric_id, scope, year và run; không trộn Silver history với Gold recomputation |

Publication ID của mỗi table là tên namespace tương ứng. Snapshot IDs/evidence và kết quả ở `phase3a-results.md`, `phase3b-results.md`, `phase3c-results.md`; pin IDs hoặc immutable candidate name đã chọn và record chúng trong cấu hình consumer. Không query tên “latest” tự suy diễn.

**Tất cả hiện có `is_safe_for_public_serving=FALSE`**, suppression threshold/state NULL, approvals OPEN. Một public-serving query phải yêu cầu TRUE và hiện sẽ không có rows. Không biến NULL suppression thành FALSE/0, không tự chọn ngưỡng rồi public dashboard. Candidate có counts nhỏ, chỉ dùng nội bộ tới khi M4/M6 duyệt chính sách.

Ví dụ nội bộ đọc yearly total của đúng một exploratory cohort:

```sql
SELECT data_year, n_births, n_preterm, n_known_ga, n_missing_ga,
    ptb_pct, n_lbw, n_known_bw, n_missing_bw, lbw_pct,
    cohort_approval_status, suppression_policy_status, is_safe_for_public_serving
FROM lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate
WHERE publication_id = 'gold_test_marts_2021_2024_01'
    AND cohort_id = 'us_all_exploratory_v1' AND stratum_type = 'all'
ORDER BY data_year;
```

Phân biệt: denominator=0 → NULL rate; zero event/positive denominator → rate 0; `is_structural_zero` là không có births trong cell, không phải đã suppression. Ineligible education groups là missing-exposure groups, không valid education levels.

DQ cần hiện unit, numerator/denominator và time basis: `data_year` là năm dữ liệu, `measured_at` là thời điểm tính profile/run. Không gọi batch snapshot là realtime, không SUM giữa runs/variables/flags hoặc overlapping cohorts. Flag count không phải số records cần xóa; status `pass` upstream không chứng nhận toàn release.

Trước public serving: M4 duyệt cohort/KPI/display semantics; M4/M6 duyệt suppression/complementary suppression/structural zero; owner kích hoạt publication/retention/permissions riêng. Không cần hoặc được phép dùng product cá thể M5 để tính lại KPI khác contract trong dashboard.
