# Member 5 - statistics và ML cho Gold Release R2

## Access và product identity

`stat_birth_analysis` không nằm trong package aggregate CSV. Data owner `Nguyễn Quốc Hùng` đã cấp scoped approval riêng cho Member 5, mục đích phân tích thống kê học thuật nội bộ, đúng release/product/snapshot dưới đây. Approval sidecar tham chiếu SHA-256 của immutable R2 manifest; frozen manifest không bị sửa và không sản phẩm nào khác được duyệt.

```text
lakehouse.gold_test_stat_2021_2024_030_01.stat_birth_analysis
snapshot 6944030615284677996
14.681.046 birth records
contract birth_analysis_0.1.0
```

Package đã export và validation PASS tại:

```text
C:\DataFabricPackages\gold_release_030_r2_statistics
```

| File | Rows | Size bytes |
|---|---:|---:|
| `stat_birth_analysis_2021.parquet` | 3.693.386 | 272.676.864 |
| `stat_birth_analysis_2022.parquet` | 3.699.040 | 273.425.015 |
| `stat_birth_analysis_2023.parquet` | 3.627.522 | 268.103.239 |
| `stat_birth_analysis_2024.parquet` | 3.661.098 | 270.727.210 |
| **Tổng** | **14.681.046** | **1.084.932.328** |

Bốn file dùng Parquet Zstandard, giữ nguyên 36 cột/source types, NULL, statuses và lineage từ snapshot. `manifest.json` ghi schema/count/size/SHA-256; `SHA256SUMS` phủ bốn Parquet, README và manifest. Independent validation và no-overwrite retry đều PASS.

Authorization hiện là **local-only**. Google Drive restricted distribution, external upload, public link, publication và public serving đều `NOT_APPROVED`; không tải package lên Drive cho tới khi có approval bổ sung rõ ràng. Release manifest vẫn `PREPARED_UNPUBLISHED`, product policy trong frozen manifest vẫn `PENDING_AUTHORIZATION` vì approval scoped được lưu sidecar, không mutation manifest.

Package cũng không chứa `fact_birth_outcome`, `fact_infant_death`, TPEHG record/sample rows hoặc các partial tables. Không dùng aggregate CSV để tái tạo microdata, không xuất record-level data vào Git, shared dashboard hoặc kênh công khai.

## Read-only access mẫu

Chỉ kiểm coverage bằng aggregate query trước khi xin extract có giới hạn:

```sql
SELECT data_year,
       COUNT(*) AS n_records,
       COUNT(is_preterm) AS n_ptb_observed,
       COUNT_IF(is_preterm IS NULL) AS n_ptb_missing,
       COUNT(is_lbw) AS n_lbw_observed,
       COUNT_IF(is_lbw IS NULL) AS n_lbw_missing
FROM lakehouse.gold_test_stat_2021_2024_030_01.stat_birth_analysis
FOR VERSION AS OF 6944030615284677996
GROUP BY data_year
ORDER BY data_year;
```

Grain là birth record, không phải unique mother/patient. Không có mother identifier để điều chỉnh clustering hay liên kết và không được thử tái định danh.

## Gate bắt buộc trước modelling

1. Chốt population, estimand, outcome, prediction index time và horizon.
2. Lập feature allowlist dựa trên thời điểm sẵn có, không dùng `SELECT *` rồi bỏ target.
3. Chốt policy cho NULL outcomes, eligibility, source-imputed values và quality flags.
4. Chốt temporal partition trước preprocessing; mọi encoder/imputer/scaler/selection chỉ fit trên development partition.
5. Ghi snapshot, contract, code version, random seed và cohort counts cho từng run.
6. Đánh giá calibration, discrimination, subgroup performance và uncertainty; không chuyển association thành causal/clinical claim.

## Leakage và temporal compatibility

- `data_year` là năm birth record, không phải feature timestamp. Snapshot pinning hỗ trợ reproducibility nhưng không chứng minh point-in-time availability.
- Không dùng gestational age, birth weight, outcome masks/status/methods, outcome còn lại hoặc field chỉ biết sau sinh làm predictor nếu index time trước sinh.
- Không có feature timestamps, index date hoặc horizon đã xác nhận; `prediction_ready` vẫn FALSE và split policy vẫn OPEN M5.
- Split 2021-2022 development, 2023 validation, 2024 evaluation đã được dùng trong phân tích hồi cứu hiện có nhưng chưa phải approval cho clinical prediction. Năm 2024 đã được EDA sử dụng nên không phải blind holdout.
- Không refit preprocessing hoặc threshold trên validation/evaluation. Nếu đổi split hay estimand, tạo run mới; không ghi đè kết quả cũ.

## Quan hệ với kết quả hiện có

Phân tích hồi cứu `logit_age_education_v1` chỉ dùng tuổi mẹ và học vấn, được mô tả tại `notebooks/ml/README.md`. Kết quả này không thay đổi trạng thái release: `prediction_ready=FALSE`, `split_policy_status=OPEN_M5`, public serving FALSE. Không xem AUC/OR hiện có là phê duyệt mô hình hoặc khuyến nghị lâm sàng.

Schema chi tiết và cảnh báo cũ vẫn có tại [Phase 3D handoff](../phase3d-member5-handoff.md). Mọi export record-level mới, recipient mới hoặc quyền phân phối mới cần authorization riêng; package hiện tại không cấp quyền cho sản phẩm hay người nhận khác.
