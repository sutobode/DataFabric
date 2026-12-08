# Phase 2 — Gold Foundation: triển khai và kiểm chứng

**Cập nhật sau điều tra:** blocker version dưới đây là kết quả lịch sử. [Review tương thích](silver-compatibility.md) đã giải quyết G08 cho package/snapshots xác định. Candidate `gold_test_2021_compat_01` qua preflight, tạo dimensions 12/18 rows, nhưng fact vượt 512 MB/query; chưa được publish/acceptance toàn bộ.

## Phạm vi đã có

- `transform/dbt/models/gold/dimensions/{dim_birth_month,dim_mother_education}.sql`.
- `transform/dbt/models/gold/facts/fact_birth_outcome.sql`; schema cột/type/nullability tại `schema.yml`.
- `transform/dbt/macros/gold_foundation.sql`: validation parameters, read-only source pinning, preflight và materialization create-only.
- `gold_fixture.sql`: 10 bản ghi canonical giả, không parser/cleaning Silver; đủ bảy education statuses, ngưỡng outcome, US/territories, foreign resident, source-imputed và hai ca giống thuộc tính nhưng khác key.
- `gold_acceptance.sql`: exact key/multiplicity, row-count, FK, publication, eligibility/outcomes và bảo toàn toàn bộ trường source-to-target (NULL-safe).
- `transform/jobs/gold_foundation.py`: runner chỉ cho schema mới, mode fixture/silver, chỉ 2021; ghi log/manifest/schema fingerprint/snapshots/actual source code vào evidence. Không có publisher hoặc cleanup tự động.

CRC32 chỉ **chia toàn bộ tập khóa thành 16 phần** để giảm memory; so sánh thực dùng key và tất cả giá trị, không dùng checksum để kết luận equality. Lineage/source preservation dùng UNION ALL + GROUP BY với multiplicity thay hash join rộng để tránh vượt 512 MB/query. Giữ nguồn trong snapshot cố định, kiểm lại input schema/snapshots cuối run.

## Kết quả thực tế

| Kiểm tra | Kết quả |
|---|---|
| Fixture cuối: `lakehouse.gold_test_fixture_p2_04` | 3 models thành công, **48/48 dbt schema tests đạt** |
| Fixture row counts | Month = **1**, education = **8**, fact = **10** |
| Physical schema so với YAML | Đạt tên cột và types (normalize VARCHAR length) |
| Preflight + acceptance | Đạt exact keys/counts, 1:1, FK, mọi mapped values/statuses/lineage, publication ID/timestamp, outcome flags |
| Fault injection | Thiếu maternal key, duplicate maternal key, lineage lệch, label overlap: đều bị từ chối trước khi tạo schema |
| Sai publication | Acceptance từ chối đúng; không thay dữ liệu |
| Thử ghi lại dimension | Materialization từ chối, snapshot trước/sau giống nhau |
| Ineligible education nhưng có value | Fixture **1** ca; giữ code/status, eligibility FALSE, không gắn nhãn học vấn |
| Input thật 2021 | Exact key checks và expected count **3.693.386** đạt; preflight version **FAIL**, chưa build 3 models |
| Version thực 2021 | `birth_event`: **3.693.386** rows version **0.1.4**; `maternal_factor`: **3.693.386** rows version **0.1.4** |
| Shared `lakehouse.gold` | Không có bảng được tạo bởi Phase 2 |
| Host safety unit tests | **2/2 đạt**, bao gồm 9 namespace/SQL-fragment bị từ chối |
| Ruff lint/format Python, git diff whitespace | Đạt |
| dbt parse mặc định (Gold disabled) | Đạt; không buộc các lệnh dbt khác cung cấp Gold variables |
| SQLFluff | Chưa chạy được: host thiếu module; SQL/Jinja đã parse/build bằng dbt và chạy trên Trino ở fixture |

Không báo dữ liệu thật đã acceptance pass: preflight dừng ở phần lineage/version trước khi hoàn tất các checks còn lại. Mẫu đối chiếu có lineage hai bảng khớp nhau, nhưng khác version 0.2.1 đã khai báo; không kết luận mọi lineage khác đều đã được kiểm xong.

Lịch sử lỗi được giữ: fixture `_01` lỗi session property cũ, đã sửa sang cấu hình low-memory hiện có; fixture `_02`, `_03` thành công ở các mốc trước. Real `_01`, `_02` lỗi memory khi join lineage; đã đổi sang exact grouping, real `_03` tới được blocker version. Không xóa schema/bảng hoặc sửa Silver để làm tests pass.

Evidence hiện ở host:

```text
C:\Users\Asus\AppData\Local\Temp\opencode\gold_fixture_p2_04\
C:\Users\Asus\AppData\Local\Temp\opencode\gold_2021_p2_03\
```

Đây là **evidence phát triển tạm**, không đủ retention cho publication production. Không công bố microdata/log keys. Trước publish phải lưu evidence ở vị trí bền vững được duyệt.

## Chạy lại có kiểm soát (PowerShell)

Tạo/chọn thư mục evidence tồn tại trên host và schema/ID mới. Không tái dùng các tên ví dụ nếu đã chạy. Lệnh chỉ chạy one-shot Python, không bật Airflow scheduler:

```powershell
$commit = git rev-parse HEAD
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_foundation --mode fixture --schema gold_test_fixture_new --evidence-dir /evidence/fixture_new --code-commit $commit
```

Sau khi xử lý memory của fact, kiểm package/snapshots vẫn nằm trong review tương thích rồi mới chạy candidate Silver mới:

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_foundation --mode silver --schema gold_test_2021_new --evidence-dir /evidence/2021_new --package-sha256 <checksum-da-xac-minh> --code-commit $commit
```

Runner tự kiểm schema chưa tồn tại, parse trước, preflight read-only, build chỉ ba Gold models với một thread, 48 schema tests, exact acceptance và overwrite refusal. Models default disabled để không tác động các lệnh dbt thường ngày. Không dùng `dbt build +fact_birth_outcome`, full-refresh hoặc dbt seed toàn project. Nếu chạy dbt trực tiếp mà bỏ runner thì chưa được coi là candidate validated.

## OPEN / bước tiếp theo

1. **Đã giải quyết G08 cho artifact hiện tại:** xem [review](silver-compatibility.md). Row version 0.1.4 được giữ nguyên; không cần chờ M2 để thử build Foundation 2021. Blocker hiện tại là memory của fact CTAS.
2. **M2/M3:** xác nhận coherent snapshots/schema/key semantics và retention evidence; snapshot pinning không thay thế approval nghiệp vụ.
3. **M4:** duyệt cohort, missingness/eligibility; sửa thiết kế suppression structural-zero trước khi triển khai mart.
4. Sau khi tối ưu memory, build/accept 2021 trong schema mới. Chỉ sau đó đề xuất publisher và PTB/LBW mart; 2022–2024, ML và dashboard chưa triển khai.
