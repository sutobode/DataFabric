# Phase 4B — Publication/rollback design (chưa triển khai)

Phase 4A chỉ freeze manifest/evidence và read-only verification. Không có lệnh publish, serving views hoặc pointer updates trong tool hiện tại. Kế hoạch này cần ADR/review trước code thay đổi kiến trúc serving.

## 1. Hai ranh giới

- **Internal analytical release:** có thể nhóm Foundation, aggregates và statistical product nhưng cần quyền theo consumer. M5 dùng microdata theo contract; M6 aggregate-only.
- **Public-serving release:** chỉ whitelist aggregate outputs đã được M4/M6 duyệt. Không đưa Foundation fact hoặc `stat_birth_analysis` vào bất kỳ public view; không dùng cờ metadata FALSE hiện tại như thể TRUE.

Candidate hiện có immutable. Nếu policy thay đổi (suppression, cohorts, KPI), tạo **serving candidate/version mới** và test; không UPDATE flags, overwrite hoặc sửa source candidates đã nghiệm thu.

## 2. Preconditions trước activation

1. Frozen manifest/hash, đủ evidence, live snapshots/schema/lineage validation PASS ngay trước publish.
2. Explicit approval records có người/quyền, thời điểm và phạm vi product/contract; không suy từ test PASS hoặc commit message. M3 governance, M4 business và M6 serving/suppression; M2 source/lineage/retention. M5 approval riêng cho use case statistical/prediction, không dùng approval dashboard để cho phép ML.
3. Định nghĩa thresholds/complementary suppression/structural-zero handling thật đã duyệt, tested against differencing/inference qua totals; consumer không tự chọn threshold.
4. Registry tách audience/public eligibility. Statistical product vẫn prediction_ready FALSE cho đến khi M5 xác minh index time, availability, split/missingness và study design.
5. Snapshot/data-file retention cover release đang dùng và rollback window; storage/catalog backup và restore drill. Evidence archive cùng máy không đủ bảo đảm khôi phục dữ liệu.

## 3. Publication transaction boundary

- Stage toàn bộ immutable serving artifacts, đối soát scope/contract/lineage/guards, lưu approval/evidence.
- Một publisher được serialize; commit **một release pointer** sau khi mọi artifact pass. Không giả multi-table CTAS hoặc nhiều CREATE VIEW là transaction nguyên tử.
- Consumer resolve release ID một lần mỗi request/session và dùng cùng snapshot mapping suốt query set; không chọn MAX timestamp hoặc “latest” riêng từng table.
- Nếu views cần đổi: thiết kế atomic indirection qua release metadata/pointer thay vì lần lượt replace views có thể trộn phiên bản. Adapter/catalog semantics phải được integration-test trước activation.
- Silver DQ upstream history giữ riêng; không tạo run→Foundation snapshot relation chỉ vì nằm trong cùng logical release.

## 4. Rollback

Rollback chỉ được chọn **release cũ đã từng được duyệt**, còn đúng snapshot/data files và compatible schema. Validate lại rồi chuyển pointer một lần; không rollback bằng drop/import/overwrite candidate tables. Retain cả release lỗi và evidence để điều tra, dọn dữ liệu là quy trình riêng có phê duyệt.

Nếu restore Parquet tạo snapshot IDs mới, không sửa manifest cũ để giả giữ nguyên identity: tạo release mới, ghi lineage phục hồi và validate/approve lại. Nếu snapshot hoặc file không còn, rollback phải fail closed; checksum evidence không thay thế missing lakehouse data.

## 5. Tests trước Phase 4B

Partial serving build, source drift, expired snapshot/data file, failed approval/signature, concurrent publisher, reader pinning qua pointer switch, suppression failures, schema break và rollback retention. Chưa thực hiện bất kỳ activation/rollback nào trong Phase 4A.
