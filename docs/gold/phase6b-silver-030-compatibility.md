# Phase 6B - Tương thích Gold với Silver 0.3.0

**Trạng thái:** `COMPATIBLE_FOR_NEW_CANDIDATE` ngày 15/12/2026. Gold đã có cấu hình đọc `silver_030` theo snapshot cố định; chưa materialize candidate, chưa sửa frozen release và chưa publication.

## Phạm vi

Phase 6B chỉ mở một đường vào có kiểm soát cho artifact Phase 6A. Mặc định vẫn là namespace legacy `silver`; người chạy phải chọn rõ `--silver-namespace silver_030` để dùng 0.3.0. Hai giá trị hợp lệ duy nhất là `silver` và `silver_030`.

Artifact 0.3.0 được chấp nhận đúng theo bằng chứng [Phase 6A](../silver/phase6a-import-evidence.md):

| Input | Snapshot |
|---|---:|
| `silver_030.birth_event` | 9115536262653787839 |
| `silver_030.maternal_factor` | 4795441758377343740 |
| `silver_030.ref__nchs_code` | 4587950446424666102 |
| `silver_030.dq_metrics` | 5515455704722143908 |

Package SHA-256 bắt buộc là `994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850`. Foundation yêu cầu `birth_event` và `maternal_factor` cùng mang duy nhất row contract `0.3.0`; không chấp nhận trộn namespace, relation, snapshot hoặc contract.

## Cấu hình

Các runner truyền namespace đã kiểm sang dbt bằng biến `gold_silver_namespace`:

```text
gold_foundation.py --silver-namespace silver_030
gold_marts.py --silver-namespace silver_030
```

Với Foundation, phải truyền thêm package SHA-256 ở trên. DQ phải dùng snapshot `5515455704722143908`; extended/cross-tab phải dùng maternal snapshot `4795441758377343740` và immutable release manifest như trước. Evidence Foundation mới ghi đầy đủ `catalog`, `namespace`, relation fully qualified và các contract quan sát được; release validator vẫn đọc được evidence legacy không có các field mới.

Không dùng riêng `--vars gold_silver_namespace` để bỏ qua runner. Runner thực hiện schema/type checks, artifact profile gate, Foundation/direct-Silver consistency và create-only target checks trước build.

## Semantics 0.3.0

- Foundation dùng status để xác định eligibility như trước. Với 0.3.0, `not_reported`/`unknown` không còn giữ value ở các trường đã sửa; gate chấp nhận semantics này mà không thay đổi frozen Gold.
- DQ chấp nhận lịch sử row contract có thật trong snapshot 0.3.0 thay vì ép mọi dòng thành `0.3.0`.
- Extended/cross-tab đọc trực tiếp `maternal_factor` cùng namespace với Foundation và kiểm snapshot theo namespace.
- Lineage DQ ghi `lakehouse.silver_030.dq_metrics`; không ghi nhầm tên relation legacy.

## Xác minh không ghi dữ liệu

- dbt parse với `gold_silver_namespace=silver_030`: đạt.
- Compile Foundation 0.3.0: SQL dùng đúng ba relation `silver_030` và ba snapshot Foundation ở trên.
- Compile Foundation mặc định: SQL vẫn dùng `silver` cùng snapshots legacy `8288343443242429313`, `4595227908151560540`, `6200340540887172668`.
- Compile DQ/extended 0.3.0: dùng đúng `dq_metrics=5515455704722143908` và `maternal_factor=4795441758377343740`; không có direct read về `silver`.
- Focused unit tests: `30 passed`; bao gồm invalid namespace, thiếu/sai artifact profile, mixed namespace/version, evidence legacy và release lineage compatibility. Unit suite khi loại test ML không thuộc Phase 6B đạt tổng cộng `139 passed`.
- Ruff check/format: đạt. Review độc lập không phát hiện finding.
- Lệnh collect toàn bộ `tests/unit` dừng ở `test_ml_member5.py` do image test không import được package `notebooks`; lỗi môi trường này nằm ngoài các file Phase 6B. Chạy lại với riêng file đó bị loại cho kết quả `139 passed`.

Compiled artifacts chỉ phục vụ bằng chứng read-only, nằm trong thư mục Git-ignored `backups/phase6a-silver-030-import/phase6b-*`.

## Giới hạn và Phase 6C

Phase 6B không chứng nhận candidate Gold mới vì chưa chạy DDL/DML hoặc acceptance trên dữ liệu thật. Frozen release r1, các validated extension heads và namespace `gold` không đổi.

Phase 6C cần dùng namespace `gold_test_*` mới, build từng profile bằng runner với `--threads 1`, chạy exact acceptance, lưu evidence mới và xác nhận lại frozen heads. Không resume candidate dở dang, không ghi đè candidate cũ, không publish khi các approval M2-M6 còn mở.
