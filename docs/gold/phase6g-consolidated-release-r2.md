# Phase 6G - Gold 0.3.0 consolidated release R2

## Kết quả

Phase 6G đã chuẩn bị release logic `gold_release_030_r2` và gói bàn giao nội bộ bất biến `gold_release_030_r2_handoff_02`. Kết quả là **COMPLETE_INTERNAL_HANDOFF_UNPUBLISHED**, không phải publication hoặc public-serving approval.

| Hạng mục | Kết quả |
|---|---:|
| Products trong release registry | 30 |
| Direct accepted products được export | 22 |
| Derived bounded TPEHG aggregates | 4 |
| CSV trong package | 26 |
| Tổng rows | 331.723 |
| Tổng dung lượng CSV | 204.255.591 bytes (194,79 MiB) |
| Checksums được validation | 29 |
| Forbidden products export | 0 |
| Derived TPEHG files có `record_id` | 0 |
| Preservation mismatches | 0 |

Release manifest: `backups/gold-releases/gold_release_030_r2/manifest.json`. Validation report: `backups/gold-releases/gold_release_030_r2/package-validation.json`. Package ngoài repo: `C:\DataFabricPackages\gold_release_030_r2_handoff_02`.

## Phạm vi release

Registry hợp nhất các sản phẩm validated cuối cùng của Natality Foundation/core/extensions/anthropometry, country health, linked infant mortality và TPEHG. Mỗi product ghim namespace, exact Iceberg snapshot, expected row count, schema fingerprint, contract, upstream và evidence SHA-256.

Không chọn bảng partial `int_*`. Các product record/sample-level vẫn nằm trong registry để quản trị release nhưng bị loại khỏi package mặc định:

- `fact_birth_outcome`, `stat_birth_analysis`, `fact_infant_death`.
- `fact_signal_record`, `fact_signal_sample`.
- `mart_signal_record_profile`, `mart_signal_quality_coverage`, `mart_signal_window_summary`; chỉ xuất bốn bounded aggregates không có `record_id`.

Statistics export vẫn `PENDING_AUTHORIZATION_NOT_EXPORTED`. Không có publication pointer, serving view, DDL/DML, snapshot mutation hoặc external upload.

## Package classification

- `dashboard-review/`: chín files không có detected small-cell row theo tracked count columns. Tên folder không cấp public-serving approval.
- `restricted-small-cell-review/`: chín files có small cells hoặc TPEHG aggregates cần controlled review.
- `methodology-review/`: một infant mortality rate file còn câu hỏi occurrence/residence denominator scope.
- `reference/`: bảy dimensions/reference files.

Small-cell profiling ghi row nếu ít nhất một tracked count nằm trong 1-9. Tổng 1.188 rows trên sáu accepted aggregate products; suppression chưa được apply hoặc approve. Derived TPEHG files được phân loại restricted theo policy dù không dùng cùng `small_cell_rows` field.

## Validation thực tế

Các kiểm tra sau đã PASS:

1. Registry đúng 30 product IDs duy nhất, không có `int_*`; 22 direct exports đúng policy.
2. Exact head/snapshot availability, metadata row count, schema fingerprint và time-travel probe cho product khi prepare/export.
3. 26 CSV khớp manifest về path, header, row count, byte size và SHA-256.
4. `SHA256SUMS` bao phủ 26 CSV cùng `column-dictionary.json`, `release-manifest.json` và `manifest.json`.
5. Package không chứa statistical/microdata/raw-signal product hoặc TPEHG derived `record_id`.
6. Tổng package khớp manifest; statistical export vẫn pending; public serving FALSE.
7. Lần export thứ hai bị chặn ngay với `FileExistsError`, xác nhận no-overwrite guard.
8. Focused unit suite cho registry/privacy/read-only/no-overwrite/CLI đạt.

Failed package `C:\DataFabricPackages\gold_release_030_r2` được giữ nguyên làm evidence cho lỗi column mismatch ở lần đầu. Không sửa hoặc tái sử dụng failed attempt.

## Giới hạn cần giữ

- Mọi approval M2-M6 còn OPEN. Technical PASS không thay thế source/business/statistical/suppression/access approval.
- Infant mortality rates chỉ để methodology review; `UCODR130` vẫn là raw code không có label mapping cục bộ.
- WDI có 219.216/219.216 rows thiếu `unit`; WHO GHO và UNICEF không thiếu unit.
- TPEHG stream chỉ phủ 3/300 recordings và 0,9923% expected sample points.
- Snapshot availability được chứng minh tại thời điểm prepare; evidence không bảo đảm khôi phục tương lai nếu Iceberg metadata/data files bị expire.
- Package là nội bộ, chưa public-safe và chưa được phép upload ra ngoài.

## Handoff

Hướng dẫn bắt đầu tại [handoff README](handoff/README.md), sau đó dùng tài liệu riêng cho [M4](handoff/member4-eda.md), [M5](handoff/member5-statistics.md) và [M6](handoff/member6-visualization.md). Manifest trong package vẫn là inventory có thẩm quyền; các tài liệu này diễn giải cách dùng và gate, không thay thế manifest.
