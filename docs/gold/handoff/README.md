# Gold handoff — Members 4, 5 và 6

## Trạng thái chung

Member 3 đã hoàn tất kiểm chứng kỹ thuật Gold Foundation và các sản phẩm Phase 3A–3D. Các bảng dưới đây là **validated candidates, chưa được publish chính thức**. Tên `gold_test_*` là namespace candidate; không coi chúng là serving tables hoặc kết quả đã được business approval.

| Thành viên | Sản phẩm nên dùng | Catalog / schema / table | Grain và coverage |
|---|---|---|---|
| **M4 — EDA** | PTB/LBW rate | `lakehouse.gold_test_marts_2021_2024_01.mart_ptb_lbw_rate` | Năm × cohort × total/education stratum; 2021–2024, 132 rows |
| **M4 — EDA** | Birth trend | `lakehouse.gold_test_marts_2021_2024_01.mart_birth_trend` | Năm × cohort × tháng; 2021–2024, 144 rows |
| **M4 — EDA** | Maternal descriptive | `lakehouse.gold_test_maternal_2021_2024_01.mart_maternal_risk` | Năm × cohort × factor × total/value-status stratum; tuổi mẹ và học vấn; 2021–2024, 792 rows |
| **M4/M6 — EDA/quality views** | DQ observations | `lakehouse.gold_test_dq_2021_2024_01.mart_data_quality` | Metric × năm × scope × run/stage; 2021–2024, 1.364 observations |
| **M5 — Statistical modelling** | Statistical analysis product | `lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis` | Một birth record × năm × record key; 2021–2024, 14.681.046 rows |

`lakehouse` là catalog Trino; tên sau catalog là schema và table. Product DQ có cả Gold analytical completeness và lịch sử Silver pipeline đã chọn lọc, không phải monitor realtime. Product M5 là dữ liệu cấp birth record và **không prediction/ML-ready**.

## Báo cáo, contracts và hướng dẫn

- Marts PTB/LBW và trend: [contract Phase 3A](../phase3a-contract.md), [kết quả Phase 3A](../phase3a-results.md).
- Maternal descriptive: [contract Phase 3B](../phase3b-contract.md), [kết quả Phase 3B](../phase3b-results.md).
- DQ observations: [contract Phase 3C](../phase3c-contract.md), [kết quả Phase 3C](../phase3c-results.md).
- Statistical product: [handoff Member 5](../phase3d-member5-handoff.md), [kết quả Phase 3D](../phase3d-results.md).
- Visualization: [consumer guide Member 6](../member6-consumer-guide.md).
- Hướng dẫn truy vấn Trino hiện có: [runbook truy cập dữ liệu](../../runbook/data-access.md).

## Truy cập: repository khác với dữ liệu

1. **Repository access** cho phép clone mã nguồn và tài liệu. Git không chứa Iceberg tables, Docker volumes hay Gold candidate data.
2. **Data access** cần một Trino/Iceberg catalog đang chứa các schema trên và quyền kết nối tới host đó. Tài liệu hiện có chỉ xác nhận Trino `127.0.0.1:8080` trên **chính máy đang chạy Docker**; cổng bind localhost, không phải endpoint dùng chung. Không có URL máy chủ, credentials hay quyền truy cập nhóm nào được xác nhận trong handoff.
3. Snapshot được ghi nhận trong hướng dẫn cài đặt là `datafabric-snapshot-20261204T033805Z.tar`; Gold candidates được kiểm chứng ngày 09/12/2026. **Không có tài liệu xác nhận snapshot này chứa Gold candidates.** Clone repo hoặc nhập snapshot đó không tự làm các bảng Gold xuất hiện.
4. Trước khi truy vấn, Members 4–6 cần nhận hướng dẫn truy cập được chủ dữ liệu xác nhận: kết nối tới máy chứa candidate hoặc quy trình chia sẻ snapshot Gold đã được phê duyệt. Không tự mở cổng Docker, giả định có thể kết nối máy của người khác, hay tự xuất/chuyển dữ liệu cá thể.

Khi đã được cấp truy cập hợp lệ, các ví dụ trong guide thành viên là câu lệnh `SELECT` chỉ đọc qua Trino; dùng đúng catalog/schema/table và `publication_id` trong từng contract. Không dùng kết quả để public-serve: các products đang có `is_safe_for_public_serving=FALSE`, suppression chưa được quyết định và approvals nghiệp vụ còn mở.

## Phân biệt validation và approval

- **Technical validation đạt** nghĩa là schema, lineage, reconciliation và các test nêu trong results đã đạt trên candidate tương ứng; không có nghĩa business approval hay publication đã diễn ra.
- Các cohort Phase 3A–3C mang tính exploratory; cohort chính thức, diễn giải một số nhóm missing/ineligible và chính sách suppression còn **OPEN**.
- Không cộng các cohort chồng lấn, rates hoặc strata sai grain. Không diễn giải mô tả/association thành quan hệ nhân quả hay nguy cơ lâm sàng.
- Phase 4–5 đang được thực hiện riêng; handoff này chỉ mô tả products Phase 3 hiện có, không thay đổi hay xác nhận trạng thái Phase 4–5.
