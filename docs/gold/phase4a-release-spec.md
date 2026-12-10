# Phase 4A — Gold release manifest v1.0.0

Logical release groups **8 tables / 5 immutable candidate namespaces**. Không tạo bảng mới, serving view, pointer hoặc phê duyệt business. `PREPARED_UNPUBLISHED` không đồng nghĩa đã được phép publish.

## Manifest và integrity

Actual manifest nằm trong Git-ignored `backups/gold-releases/gold_release_2021_2024_r1/manifest.json`. Spec/registry version nằm trong `transform/jobs/gold_release.py`; không commit evidence JSON lớn hoặc dữ liệu nguồn.

| Field | Ý nghĩa / gate |
|---|---|
| `manifest_version`, `release_id`, `status` | `1.0.0`, ID unique; status PREPARED_UNPUBLISHED hoặc INCOMPLETE nếu thiếu evidence |
| `prepared_at` | Thời điểm chuẩn bị thực UTC, không phải data/event date |
| `publication_activated`, `public_serving_eligible`, `prediction_ready` | Luôn FALSE trong Phase 4A |
| `approvals` | M2/M3/M4/M5/M6 đều OPEN; tool không nhận approval mutation |
| `products[]` | Đủ đúng 8 IDs/relations đã khai báo; không tự đưa fixture hoặc table khác vào release |
| Product identity | Catalog, namespace, table, publication_id, exact snapshot_id, expected_rows |
| `schema`, `schema_sha256` | Canonical sorted name/type list, normalize VARCHAR length; SHA-256 canonical JSON. Không giả physical NOT NULL từ dbt tests |
| `contracts` | Foundation Gold contract 0.1.0; các KPI/factor/DQ/stat contract version riêng, không nhầm với Silver row version 0.1.4 |
| `foundation_dependency` | Downstream giữ cùng Foundation publication, version và ba output snapshots |
| `external_inputs` | Snapshot/schema fingerprints của input bundle đã ghi trong evidence; không tự suy ra lineage thiếu |
| Evidence references | Primary acceptance, completed build, run_results, dbt manifest, snapshot attestation; tất cả phải nằm trong ledger checksum |
| Code identity | Recorded commit + actual captured source hashes/content verification + so sánh captured code với commit; preparation ghi HEAD và Git porcelain thực |
| `artifacts`, `inventory` | Source→destination mapping, size, SHA-256, copy verification; inventory gốc của các Gold captures |
| `contains_microdata`, `audience` | Statistical product chỉ M5_INTERNAL; không được reclassify thành public-serving |
| `incomplete_reasons`, `limitations` | Thiếu evidence → incomplete, không thay thế bằng snapshot vừa tìm hoặc dựng lại evidence |

Manifest dùng expected SHA-256 truyền độc lập khi validate. Sidecar `.sha256` tiện lưu hash nhưng **không phải chữ ký/approval**; nếu thay cả manifest và hash thì cần trust/approval quy trình riêng. Artifact copy luôn exclusive, không overwrite; report mỗi lần validation cũng phải tên mới.

## Snapshot evidence và code provenance

- Foundation/statistical có snapshot IDs được ghi trong JSON capture sau acceptance.
- Các marts 3A–3C chưa ghi output snapshot vào inputs JSON; dùng **snapshot attestations đã có trong docs kết quả**, retain nguyên file và checksum, rồi đối chiếu live head/availability. `snapshot_evidence_kind` nêu rõ loại này, không gọi là machine-captured-at-validation-time.
- Captured code có SHA-256 riêng. Nếu read_text khi capture normalize CRLF, checker chỉ chấp nhận LF/CRLF representation thật sự khớp recorded hash; không dùng source hiện tại để lấp nội dung thiếu.
- Toàn worktree Git status lúc các build cũ không được ghi: giữ `NOT_RECORDED`. So sánh captured files với recorded Git commit chứng minh content khác/absent ở commit, không suy ra staging state hoặc toàn cây lúc đó sạch.
- Current preparation HEAD/dirty status và hash code runner/test đang chạy được ghi riêng. Không trộn code hiện tại với code đã build từng candidate. Đây không phải archive toàn runtime/container environment.

## Product/dependency map

```text
Silver birth + maternal + ref-code snapshots (recorded input bundle)
   ├─ Foundation dim_birth_month
   ├─ Foundation dim_mother_education
   └─ Foundation fact_birth_outcome (FK tới hai dimensions)
          ├─ mart_ptb_lbw_rate
          ├─ mart_birth_trend
          ├─ mart_maternal_risk
          ├─ stat_birth_analysis  [microdata / descriptive, NOT prediction-ready]
          └─ mart_data_quality: Gold completeness family
Silver dq_metrics snapshot
          └─ mart_data_quality: upstream historical run/file family
```

Foundation internal model/source dependencies được giữ trong retained dbt manifest; `external_inputs` là validation input bundle, không tuyên bố mọi dimension SELECT mọi source column.

**Không có edge từ một Silver DQ run tới Foundation snapshot.** DQ rows `source_layer=silver` giữ Foundation publication/version NULL; `source_snapshot_id` của chúng trỏ DQ table snapshot. Source status `pass` không trở thành release approval.

## Approval matrix (hiện tại)

| Role | Trách nhiệm cần quyết định | Trạng thái |
|---|---|---|
| M2 | Source contracts, semantics/lineage, retention phối hợp; run-to-input mapping nếu cần | OPEN |
| M3 | Release/schema/dependency governance, preservation, review manifest và technical evidence | Technical validation PASS; release governance approval OPEN |
| M4 | Official cohort/KPI/estimand, missingness và interpretation | OPEN |
| M5 | Statistical use, prediction index time/availability, split và leakage policy | OPEN; prediction_ready FALSE |
| M6 (+M4) | Suppression/complementary suppression, safe serving, dashboard semantics/access | OPEN; public serving FALSE |

Không ghi tên người/date/signature phê duyệt khi chưa có thật. Technical acceptance không phải authorization. Phase 4B có thể tách approval theo product/audience; M5 prediction approval không tự động là điều kiện cho mọi dashboard aggregate, nhưng thống kê cá thể không được đưa vào public layer.
