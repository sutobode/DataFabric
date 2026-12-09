# Phase 4A — Read-only validation và evidence retention

## Quy trình

`transform/jobs/gold_release.py` chạy Python stdlib trên host, dùng local Trino HTTP API với **SELECT only**. Không cần bật Airflow scheduler, rebuild hoặc tải snapshot dữ liệu.

1. `prepare`: inventory các `gold_*/inputs.json` trong thư mục evidence; chỉ chọn 5 primary acceptance captures và 2 completed-build captures được liên kết.
2. Copy nguyên inputs, step console logs, available run_results/dbt manifests, contracts/snapshot attestations và preparation code vào release folder **mới** dưới Git-ignored `backups/`.
3. So SHA-256 source trước copy, destination và source sau copy; ghi mapping/size/hash. Không move/delete/overwrite originals; không copy TAR/Parquet/.env. Missing evidence được ghi INCOMPLETE, không tái tạo.
4. Freeze manifest + checksum. `validate` phải nhận expected hash; kiểm lại toàn bộ retained artifacts, embedded code hashes, successful build + exact acceptance markers, test completeness và cross-product dependencies.
5. Kiểm live từng table: head đúng snapshot, snapshot metadata tồn tại, schema name/type fingerprint đúng, `$files` count đúng và không có delete files, time-travel đọc sample được; kiểm row-level publication/contract/serving/prediction guards rồi đọc lại head.
6. Ghi report mới, không sửa manifest hoặc bảng. Missing/drift/expired snapshot hoặc bất kỳ guard thất bại → INCOMPLETE và exit nonzero. Approvals OPEN không làm technical evidence thành fail, nhưng authorization luôn FALSE.

Metadata row counts không phải quét 14 triệu rows lần nữa. Time-travel sample không chứng minh mọi data file đều còn nguyên: report ghi `full_data_file_integrity=NOT_CHECKED`. Các input Silver snapshots được đối chiếu với retained provenance; live availability probes Phase 4A nhắm **8 Gold outputs**, không chứng nhận lại toàn raw/upstream lakehouse.

## Lệnh PowerShell

Từ repo root. `prepare` từ chối thư mục release đã tồn tại; không sửa r1 sau khi freeze:

```powershell
python -m transform.jobs.gold_release prepare --evidence-root 'C:\Users\Asus\AppData\Local\Temp\opencode' --output-root 'C:\Users\Asus\Desktop\DataFabric\backups\gold-releases' --release-id gold_release_2021_2024_r1
```

Actual validation đã chạy:

```powershell
python -m transform.jobs.gold_release validate --manifest 'backups/gold-releases/gold_release_2021_2024_r1/manifest.json' --expected-sha256 72ceeb5b36eacc43fc0152772561fa18f1d812502c28c97f27fe01c870f2f599 --report 'backups/gold-releases/gold_release_2021_2024_r1/validation-01.json'
```

Khi kiểm lại, dùng report filename mới (`validation-02.json`...), không overwrite report cũ. Thiếu/corrupt evidence cần tìm bản gốc đúng; không sửa hash để che sai lệch hoặc dùng current source thay historical implementation.

## Actual results

Release **`gold_release_2021_2024_r1`**: **8/8 products PASS**, manifest `PREPARED_UNPUBLISHED`, `publication_authorized=false`, `public_serving_authorized=false`, `prediction_authorized=false`.

| Namespace | Table | Snapshot | Metadata rows |
|---|---|---:|---:|
| `gold_test_history_2021_2024_01` | `dim_birth_month` | 5382557955535977871 | 48 |
| cùng namespace Foundation | `dim_mother_education` | 5602034750738763806 | 72 |
| cùng namespace Foundation | `fact_birth_outcome` | 804635036927490179 | 14.681.046 |
| `gold_test_marts_2021_2024_01` | `mart_ptb_lbw_rate` | 9065534424054956328 | 132 |
| cùng namespace Phase 3A | `mart_birth_trend` | 1577082761990391575 | 144 |
| `gold_test_maternal_2021_2024_01` | `mart_maternal_risk` | 3066056493354283186 | 792 |
| `gold_test_dq_2021_2024_01` | `mart_data_quality` | 8869597602217907275 | 1.364 |
| `gold_test_stat_2021_2024_01` | `stat_birth_analysis` | 816210909517844841 | 14.681.046 |

Mọi schema fingerprint live khớp accepted build schemas; không delete files, time-travel sample và guards đều PASS. Không cộng row counts của các grain khác nhau thành “release population”. Retained schema-test evidence: Foundation 48, core 56, maternal 31, DQ 28, statistical 37; đây là kết quả cũ đã xác minh artifact, **không phải chạy lại data builds/tests**.

### Retention thực tế

- Inventory **26 captures**; retain required evidence từ **7 directories**.
- **107 artifacts**, **53.157.131 bytes (~50,7 MiB)** được copy và kiểm checksum; không overwrite/delete bất kỳ source nào.
- Durable location: `C:\Users\Asus\Desktop\DataFabric\backups\gold-releases\gold_release_2021_2024_r1\` (đã kiểm `.gitignore` rule `backups/`). Đây là bản lưu bền hơn Temp, vẫn nằm cùng máy/ổ đĩa — **không phải disaster-recovery backup độc lập**.
- `artifacts` trong manifest ghi source→destination, size và SHA; `inventory.json` giữ trạng thái các captures kể cả captures lỗi không được chọn.
- Primary: `gold_history_2021_2024_validation_02`, `gold_marts_2021_2024_01`, `gold_maternal_2021_2024_01`, `gold_dq_2021_2024_01`, `gold_stat_2021_2024_validation_02`.
- Linked completed-build histories: `gold_history_2021_2024_01`, `gold_stat_2021_2024_01`. Hai manifests cũ còn failure acceptance trước đây, được giữ như **build-only history**; chỉ primary validation sau đó là chứng cứ nghiệm thu.

Recorded implementations của cả 5 nhóm đều **khác recorded base commit** (verified content comparison). Historical toàn-worktree/staging status không có; giữ NOT_RECORDED. Preparation HEAD `54dbce429948aa58a69c91c9d18b640b8d70c8ca`, dirty=True lúc prepare; actual code hashes và Git porcelain tại thời điểm đó nằm trong manifest. Không coi commit SHA đơn lẻ là toàn bộ code đã chạy.

### Tool tests

**7/7 focused unit tests** đạt: thiếu/altered manifest và evidence, exclusive copy, partial build, publication/dependency version mismatch, snapshot mismatch/drift/expiry/unavailable data probe, OPEN approval semantics, public-microdata inclusion, source-hash tampering và từ chối SQL write. Ruff lint/format và whitespace checks đạt.

## Giới hạn và Phase 4B blockers

- Evidence checksum không giữ Iceberg snapshots/data files. Cần retention/backup/restore policy và thử rollback riêng, không tự expire/remove orphan/drop ở Phase 4A.
- Snapshot attestations 3A–3C là tài liệu sau acceptance; chưa có machine snapshot receipt ngay tại bước acceptance. Tương lai bổ sung receipts trong runner, không sửa evidence lịch sử.
- Captured code/dbt manifests không phải full container/runtime dependency archive; global historical Git dirty status không được ghi. Chính sách yêu cầu reproducible rebuild mạnh hơn cần evidence/runtime freeze bổ sung thực, không suy đoán.
- Các business/serving/prediction approvals vẫn OPEN. Phase 4B phải có approval records và serving outputs phù hợp trước activation; hiện chưa có publisher/rollback executable.
