# Phase 3C — Kết quả Data Quality & Observability Mart

## Trạng thái và catalog

**Đã nghiệm thu kỹ thuật, chưa publish:** `lakehouse.gold_test_dq_2021_2024_01.mart_data_quality`, **1.364 rows / 93 metric IDs**. Metric contract: **`dq_exploratory_0.1.0`**, xem [phase3c-contract.md](phase3c-contract.md).

| Family/layer | Catalog | Số observations | Grain chính |
|---|---:|---:|---|
| Gold analytical completeness | **62 IDs** | **992** | Năm × whole-foundation/ba exploratory scopes × metric, trong một measurement run |
| Silver upstream pipeline | **31 IDs** | **372** | Run × năm × US/territories file × metric/stage/subject/rule |

Gold catalog gồm row count, 8 known/missing metrics cho GA/BW/PTB/LBW, 42 status rates (6 variables × đủ 7 states), 3 education eligibility/retained-value metrics, any-flag và 7 observed flag distributions. Mỗi năm có 248 Gold observations. Silver: 2021 **186 rows/3 runs**, 2022–2024 **62 rows/1 run mỗi năm**; không chọn latest, không cộng giữa runs.

Raw Silver DQ có 2.030 rows: 2.010 production + 20 simulation. Chỉ chọn 372 observations có semantics đã kiểm; **1.638 production ngoài catalog và 20 simulation bị loại có chủ đích**, không biến thành zero/pass. Không phải 372/2.030 là tỷ lệ chất lượng dữ liệu.

## Kết quả 2021–2024 — whole Foundation (US + territories)

Các phần trăm làm tròn ở báo cáo, bảng lưu numerator/denominator/value riêng. Không so trực tiếp bảng này với scope US hoặc Silver file US.

| Năm | Birth records | GA known % | GA missing | BW known % | BW missing | Education eligible % |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 3.693.386 | **99,9140** | 3.176 | **99,9059** | 3.476 | **98,3077** |
| 2022 | 3.699.040 | **99,9230** | 2.847 | **99,9154** | 3.129 | **98,1159** |
| 2023 | 3.627.522 | **99,9224** | 2.815 | **99,9166** | 3.024 | **97,9702** |
| 2024 | 3.661.098 | **99,8732** | 4.644 | **99,9149** | 3.115 | **97,8541** |

| Năm | Education ineligible | Ineligible còn raw value | Mother age source-imputed | Records có ≥1 flag | Any-flag % |
|---|---:|---:|---:|---:|---:|
| 2021 | 62.504 | 5.240 | 504 | 306.978 | 8,3116 |
| 2022 | 69.693 | 7.802 | 538 | 329.862 | 8,9175 |
| 2023 | 73.632 | 8.473 | 620 | 342.149 | 9,4320 |
| 2024 | 78.563 | 8.883 | 709 | 363.821 | 9,9375 |

Ineligible retained values không được tính là education eligible. Source-imputed không đồng nghĩa lỗi và không phải Gold tự impute. Any-flag tỷ lệ tăng không tự động được diễn giải là dữ liệu “kém đi”; catalog flag có nhiều ý nghĩa khác nhau.

### Flag distributions (record-presence, không cộng giữa flags)

| Flag thực có trong snapshot | 2021 | 2022 | 2023 | 2024 |
|---|---:|---:|---:|---:|
| `exact_duplicate_row` | 10 | 20 | 18 | 39 |
| `lmp_gestation_imputed` | 52.647 | 50.863 | 53.826 | 58.955 |
| `marital_status_imputed` | 3.082 | 3.341 | 3.380 | 3.840 |
| `mother_age_imputed` | 504 | 538 | 620 | 709 |
| `mother_race_imputed` | 256.421 | 281.488 | 291.576 | 306.728 |
| `plurality_imputed` | 310 | 283 | 229 | 1.705 |
| `sex_imputed` | 132 | 118 | 95 | 95 |

Một record có thể nhiều flags. Flag lặp trong cùng array chỉ đếm một lần. `exact_duplicate_row` không chứng minh trùng người/ca cần xóa; không deduplicate Foundation. Race/LMP flags không làm các value columns tương ứng tự có trong Gold. Flag không quan sát được không đồng nghĩa gate đã chạy và pass; không tuyên bố G08/G12 hoặc mọi quality gate đã được phủ.

## Semantics Silver và đối chiếu

Đã kiểm grain toàn bảng (không duplicate), coverage/run timestamps, schema và SQL producer `dq_metrics.sql` cùng contract §5.5. Curated subset giữ row count sau cleaning và 5 state rates cho GA/BW/sex/plurality/mother age/education. Denominator status rates khớp source subject population theo run/file; công thức value sai số tối đa **5,55e-17**. Giữ nguyên native values/status/threshold/version/timestamp, không tính lại để “sửa” history.

Trong output thật: Gold **992 info observations**; Silver **300 info + 72 pass**. 72 native pass không phải 72 dbt tests hay bằng chứng toàn pipeline đạt. Silver chỉ có năm missing/imputed states, thiếu valid/not_in_layout rates; không suy ra các states thiếu bằng phép trừ.

Không có mapping từ Silver run sang birth/maternal input snapshot tại lúc đo. Vì vậy Silver rows có Foundation publication/version NULL; chỉ pin chính **DQ table snapshot**. Gold rows gắn đúng validated Foundation publication. Không nối ngầm theo năm để tính “improvement” giữa hai layer hoặc AVG percentages khác population.

## Lineage và preservation

| Input | Snapshot ID |
|---|---:|
| Foundation fact | **804635036927490179** |
| Foundation month dimension (bundle validation) | **5382557955535977871** |
| Foundation education dimension (bundle validation) | **5602034750738763806** |
| Silver `dq_metrics` | **7233051387058410841** |

Snapshot DQ phải truyền explicit vào runner, live ref phải khớp trước/sau run; không tự dùng snapshot mới chưa chọn. Source schema fingerprints/row coverage được lưu trong evidence. Output snapshot: **8869597602217907275**.

Foundation bundle và Silver DQ không đổi sau job. Các marts cũ cũng giữ snapshots: Phase 3A annual **9065534424054956328**, trend **1577082761990391575**; Phase 3B maternal **3066056493354283186**. Không rebuild hoặc thay đổi bất kỳ input/candidate cũ nào.

Gold measured_at là thời điểm measurement run thực, Silver giữ thời điểm đo upstream 07/12/2026. Đây không phải ngày sinh, ngày dữ liệu cập nhật ngoài nguồn hay độ trễ realtime.

## Tests và acceptance

- **28/28 dbt schema tests** và physical schema đạt trên dữ liệu thật; PK bao gồm run/stage/scope, không collapse lịch sử.
- Exact bidirectional reconciliation từng năm/scope với pinned Foundation cho mọi Gold metric; status partition đủ 7 states, known+missing = population, denominator và unit đúng.
- **EXCEPT ALL** đối soát toàn bộ curated Silver output (giữ multiplicity, numerator/denominator/value/status/time/lineage), không chỉ so số dòng.
- Fixture **1.424 rows**: 928 Gold + 496 Silver observations; 28 tests và acceptance đạt. Hai historical runs/năm, simulation/before-cleaning excluded; duplicate grain và denominator lỗi bị chặn trước build.
- Fixture kiểm zero denominator → NULL/no_data, zero numerator/positive denominator → 0, bảy status states, eligibility/retained value, duplicate flag không nhân count, multi-label flags, native warnings được giữ.
- Sai Foundation publication/snapshot hoặc Silver DQ snapshot bị chặn; ghi lại bảng hiện hữu bị từ chối và snapshot không đổi.
- Unit evidence/required-fields tests **5/5**, Ruff lint/format và default dbt parse đạt; whitespace check đạt. SQLFluff chưa được chạy (host thiếu module từ các pha trước), không báo SQL lint pass.

## Performance và safety

Một năm một write query, bốn writes FINISHED: 2021 **434 rows**, các năm sau **310 rows/năm**. Aggregation chỉ đọc các cột cần, group nhỏ; không JOIN dữ liệu cá thể giữa layers, chỉ UNION observations sau aggregation.

- Preflight: **38,143 s**; build + schema tests: **87,702 s**; full acceptance: **107,722 s**.
- Write query elapsed **4,58–35,87 s**, tổng **54,61 s**.
- Peak user query memory tối đa **50.040.984 B ≈ 47,7 MiB**, dưới 512 MB; không tăng RAM.
- Tổng physical input của bốn writes **45.565.833 B ≈ 43,5 MiB**, chưa tính preflight/acceptance.
- Một lượt đo, cache không reset; thời gian không phải benchmark thống kê hoặc realtime SLA.

Toàn **1.364 rows** public-serving ineligible; suppression threshold/state NULL, policy OPEN_M4_M6. Không kích hoạt alert thresholds, serving views hoặc publication. Status `no_data` là thông tin denominator=0, không threshold cảnh báo mới.

## Code, evidence và Phase 3D

Thêm `mart_data_quality.sql`, `dq_schema.yml`, các macros `gold_mart_dq*.sql`. Reuse runner `gold_marts.py --mart-set dq`, create-only/year-bounded materialization, Foundation evidence gate và ba exploratory cohorts. Không sửa các contract Gold hiện hành; Phase 3C có contract riêng.

Evidence host dưới `C:\Users\Asus\AppData\Local\Temp\opencode\gold_dq_2021_2024_01\`: `inputs.json` validated/not published, catalog/flags, 4 input snapshots/schema, counts theo layer/year, actual working code, dbt artifacts và query stats. Fixtures ở `gold_dq_fixture_01\`. Lưu bền vững trước khi publication.

Lệnh mẫu (namespace/evidence directory **mới**, path evidence Foundation có trong mount):

```powershell
docker compose run --rm --no-deps -v 'C:\DataFabricPackages\gold-evidence:/evidence' --entrypoint python airflow -m transform.jobs.gold_marts --mode foundation --mart-set dq --schema gold_test_dq_new --evidence-dir /evidence/dq_new --foundation-evidence /evidence/foundation-validated/inputs.json --silver-dq-snapshot 7233051387058410841 --code-commit <git-head-40-ky-tu>
```

**Sẵn sàng Phase 3D cho dashboard/quan sát nội bộ** có bộ lọc family, metric, scope, year và run. Còn thiếu: upstream run→input snapshots, đầy đủ gate/metric coverage, freshness/latency/cadence/alert policies và suppression/public-serving approval. Không tạo hospital/location/date grain mới, không gọi snapshot mart là realtime monitoring và không coi absent metrics là pass.
