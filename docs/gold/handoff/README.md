# Gold Release R2 - bàn giao nội bộ M4, M5 và M6

## Trạng thái và nguồn sự thật

Release logic `gold_release_030_r2` gồm đúng 30 sản phẩm Gold đã technical-validated trên Silver 0.3.0. Release vẫn là `PREPARED_UNPUBLISHED`; mọi approval M2-M6 còn `OPEN`, `publication_activated=false`, `public_serving_eligible=false` và `external_upload_authorized=false`.

Gói bàn giao bất biến nằm ngoài repo tại:

```text
C:\DataFabricPackages\gold_release_030_r2_handoff_02
```

Thứ tự nguồn sự thật:

1. `manifest.json`: inventory 26 CSV đã export, snapshot, grain, privacy class, schema, row count, size và SHA-256.
2. `release-manifest.json`: registry đầy đủ 30 sản phẩm, lineage/evidence và approval gates.
3. `column-dictionary.json`: schema theo từng CSV.
4. `SHA256SUMS`: checksum của 26 CSV và ba manifest/dictionary.
5. `backups/gold-releases/gold_release_030_r2/package-validation.json`: kết quả validation độc lập.

Không sửa hoặc thêm file vào package đã hoàn tất. Muốn thay đổi phải tạo package ID mới và chạy lại export/validation; tool từ chối ghi đè package hiện có.

## Nội dung package

| Thư mục | Files | Mục đích | Quyền sử dụng hiện tại |
|---|---:|---|---|
| `dashboard-review/` | 9 | Aggregate không có small-cell row theo checks hiện tại | Chỉ review dashboard nội bộ; chưa public-safe |
| `restricted-small-cell-review/` | 9 | Aggregate có small cells hoặc TPEHG aggregate cần hạn chế | Review nội bộ có kiểm soát; không public |
| `methodology-review/` | 1 | Infant mortality rate còn câu hỏi denominator scope | Chỉ review phương pháp |
| `reference/` | 7 | Dimensions/code metadata | Chỉ tham chiếu nội bộ |

Tổng package: 26 CSV, 331.723 rows, 204.255.591 bytes. Trong đó có 22 sản phẩm được export trực tiếp và bốn aggregate TPEHG được dẫn xuất có giới hạn, không chứa `record_id`.

Package chủ động không chứa `fact_birth_outcome`, `stat_birth_analysis`, `fact_infant_death`, TPEHG recording/sample/profile/coverage/window rows, hoặc bất kỳ bảng `int_*` nào. Export thống kê M5 vẫn `PENDING_AUTHORIZATION_NOT_EXPORTED`.

## Handoff theo vai trò

| Vai trò | Tài liệu | Điểm bắt buộc |
|---|---|---|
| M4 - EDA/business | [member4-eda.md](member4-eda.md) | Chốt cohort, estimand, denominator, units, missingness và diễn giải |
| M5 - statistics/ML | [member5-statistics.md](member5-statistics.md) | Microdata không nằm trong package; chốt access, index time, leakage và temporal split |
| M6 - visualization | [member6-visualization.md](member6-visualization.md) | Dùng đúng folder; suppression và public serving chưa được duyệt |

Báo cáo kỹ thuật và giới hạn release: [Phase 6G consolidated release R2](../phase6g-consolidated-release-r2.md).

## Quy tắc chung

- Technical validation không phải business approval, quyền truy cập, publication hay public-serving authorization.
- Không cộng cohort chồng lấn, total với strata, hoặc nhiều factor/cause/profile breakdown. Roll-up hợp lệ phải cộng numerator/denominator rồi tính lại rate, không lấy trung bình percentage/rate.
- NULL outcome không phải outcome âm tính. `is_structural_zero` không phải suppression flag.
- Small-cell check đếm row có ít nhất một cột count từ 1 đến 9; nó không thay thế complementary suppression hoặc review disclosure.
- Không đưa package lên Git, cloud/SaaS hoặc kênh chia sẻ ngoài phạm vi được duyệt. Điều khoản NCHS cấm tái định danh và liên kết với dữ liệu định danh.
