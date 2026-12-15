# PROGRESS — trạng thái làm việc (bàn giao giữa các phiên Claude)

> **Phiên Claude mới: đọc file này trước tiên**, rồi `CLAUDE.md`, rồi `TASKS.md`. Mục lục tài liệu: `docs/README.md`.
> Cập nhật file này **mỗi khi** xong một bước, đổi kế hoạch, hoặc trước khi kết thúc phiên.
> Cập nhật lần cuối: 15/12/2026.

## 1. Mục tiêu và phạm vi (chủ dự án chốt)
- **Chỉ làm:** dựng lakehouse MVP (Docker Compose, 100% OSS, RAM tối thiểu) + **nạp các nguồn lõi vào Bronze**, mỗi nguồn có tài liệu `docs/sources/<source>.md` đầy đủ cho nhóm Silver.
- **Không làm:** Silver/Gold/dashboard/ML (nhóm khác). M6 Superset/JupyterLab **đã bỏ khỏi MVP** (ADR 0008).
- NCHS Natality: **chỉ 2020–2025** (không cần 2016–2019).
- Commit: chỉ khi chạy được. Message tiếng Anh, **không có Co-Authored-By hay ghi công AI**. `.env` **được commit** (ADR 0011, chủ dự án quyết định 04/12/2026). Không commit `u.xml`, dữ liệu tải về, file NBER `.dct` (GPL).
- Không xoá bucket/bảng/snapshot/volume khi chưa được xác nhận (`down -v` cấm).
- Trả lời người dùng bằng tiếng Việt.

## 2. Tiến độ theo milestone
**MVP hoàn tất 03/12/2026; bàn giao dùng ngay (M8) 04/12/2026.** Mọi hạng mục trong `TASKS.md` đều [x]. Đã push lên `origin/master` (GitHub `sutobode/DataFabric`).

| Milestone | Trạng thái |
|---|---|
| M0–M3: repo, compose, SeaweedFS, PostgreSQL, Polaris, Spark Connect, Trino, Airflow, khung ingestion, UNICEF | ✅ |
| M4 Bronze: NCHS Natality 2020–2025, NCHS Linked 2024PE2023CO, WHO, UNICEF, World Bank, TPEHG, lịch nạp | ✅ Số dòng khớp tài liệu nguồn, DQ đạt. Ngoại lệ có tài liệu: lãnh thổ 2021 23.458 dòng (guide 23.448) |
| M5 Streaming: Kafka, signal-replayer, Kafka → `bronze.stream__tpehg_signal` | ✅ 5.287 message, exactly-once |
| M6 Superset/Jupyter | ⛔ chuyển Sau MVP (ADR 0008) |
| M7 bảo trì Iceberg, e2e, runbook + tài liệu bàn giao | ✅ |
| M8 bàn giao dùng ngay (ADR 0009): `gen_env.py`, DAG unpaused khi tạo, `bronze_bootstrap`, dbt-trino, `transform/` mount sẵn, Polaris drop-with-purge | ✅ Kiểm bằng clone sạch + volume trống. Unit 61, e2e 38 pass |

## 3. Trạng thái stack hiện tại
- Mọi service `healthy`. `signal-replayer` đã phát xong và đang chờ. Phát lại bằng `docker compose restart signal-replayer`: tạo session mới, Silver khử trùng theo session.
- **Mọi DAG đang bật** (kể cả `unicef_bronze`, bật 04/12):
  - `bronze_bootstrap`: `@once`. Trên máy này đã chạy và báo "none", vì Bronze đã đủ.
  - `nchs_natality_bronze`, `nchs_linked_bronze`: chạy thủ công hoặc do bootstrap trigger.
  - `who_gho_bronze`, `worldbank_bronze`, `unicef_bronze`: `@monthly`.
  - `nchs_natality_release_check`: `@quarterly`.
  - `physionet_tpehg_bronze`: `@once`.
  - `stream_tpehg_signal_bronze`: 15 phút.
  - `iceberg_maintenance`: Chủ nhật, chỉ báo cáo.
- Variable `iceberg_maintenance_apply_deletes=true` (chủ dự án duyệt 04/12, đặt bằng `airflow-init`). Chỉ xoá snapshot/orphan > 60 ngày, giữ 5. Lần chạy 04/12 không xoá gì vì chưa có gì cũ.
- Snapshot chia sẻ: `backups/datafabric-snapshot-20261204T033805Z.tar` (3,6 GB, chứa `.env`, không commit). Xem `docs/runbook/snapshot.md`.
- `silver`, `gold` đang trống. Bảng thử của e2e và dbt đã được xoá sau khi chạy.

## 4. Việc tiếp theo
- **14/12/2026 — Model:** liên hệ hồi cứu tuổi mẹ và học vấn với sinh non và nhẹ cân đã fit trên bốn Parquet `stat_birth_analysis` 2021–2024. Số đo và quy ước: `notebooks/ml/README.md`. CSV tổng hợp: `notebooks/ml/results/`. Candidate Iceberg vẫn unpublished, `prediction_ready=FALSE`, `split_policy_status=OPEN_M5`, `is_safe_for_public_serving=false`. Chưa commit. Bronze, Silver, Gold, KPI M4 và dashboard M6 không đổi.
- Bàn giao: chủ dự án gửi repo + snapshot cho thành viên (`docs/handoff.md` mục 0). Nhóm làm theo cách A (mỗi người một bản). **Không phân công**: các thành viên tự tổ chức theo `docs/team-guide.md`.
- Giai đoạn sau (nhóm khác): Silver/Gold/Model/Visualization. Superset (ADR 0008) do người làm Visualization tự dựng khi cần; các hạng mục Sau MVP khác (`CLAUDE.md` mục 2.2) chỉ làm khi được yêu cầu.

## 5. Quyết định và bẫy cần nhớ
- **RAM** (ADR 0007/0008): tổng `mem_limit` ≈ 10 GB. SeaweedFS 1g + `GOMEMLIMIT` (512m bị OOM khi Spark ghi NCHS). Spark 3g, 1 container `local[4]`. Airflow 2g: upload stream giới hạn `max_in_memory_upload_chunks=3`.
- **Image tự build: chỉ 2** (`datafabric/spark:4.1.4-py311`, `datafabric/airflow:3.4.0`). Image airflow dùng chung cho airflow, init, test, replayer; có `confluent-kafka 2.16.2`, `wfdb 5.16.0`.
- **SeaweedFS:** chạy cục bộ; "S3" chỉ là giao thức, **không có cloud** (người dùng nhấn mạnh). Mỗi service một key: Airflow không đọc được `warehouse`; replayer chỉ đọc `raw-files`.
- **Bảo trì Iceberg:** `remove_orphan_files` phải truyền `location` dạng `s3a://`, vì Hadoop chỉ có driver s3a, còn Iceberg ghi đường dẫn `s3://`.
- **Streaming:** Spark Connect + `trigger(availableNow=True)`, Airflow gọi 15 phút/lần (ADR 0007 thay phần `spark-submit` của ADR 0006). Checkpoint `s3a://spark-checkpoints/stream__tpehg_signal/`: không xoá.
- **NCHS Linked:** guide 24PE23CO có lỗi layout (FHISPX 159, cột `u*` 1330–1345 lấy từ guide 17PE16CO, ADDENDUM địa lý lãnh thổ, `UNDOC_1643`). Đã kiểm trên từng vị trí của cả 8 file thật. Chi tiết ở `docs/sources/nchs_linked.md` mục 7.
- **Kiểm chứng:** UNICEF `NT_BW_LBW` đã đối chiếu toàn bộ 6.573 dòng với API độc lập (khớp 100%). VN 2020 LBW = 6,3112.
- **Lệnh:** chạy test bằng container (`docker compose --profile test run --rm tests`), vì Python trên host thiếu boto3/numpy. Lint: `python -m ruff check . && python -m ruff format --check .`.
- **Windows Git Bash:** lệnh `docker ... exec` có đường dẫn `/opt/...` cần `MSYS_NO_PATHCONV=1`.
- **Thử "máy mới" an toàn:** copy repo ra thư mục khác, sinh `.env` rồi đặt `COMPOSE_PROJECT_NAME=dftest` (volume tách riêng). Trước đó `docker compose down` stack chính (network `lakehouse-net` dùng chung tên). Dọn dẹp: `docker compose -p dftest down -v`, chỉ xoá volume `dftest_*`.
- **Bootstrap không trigger DAG có lịch:** WHO, World Bank, UNICEF tự chạy kỳ gần nhất khi được bật lần đầu. Trigger thêm sẽ thành 2 version cùng lúc (đã gặp khi thử).
- **Polaris:** catalog cần `polaris.config.drop-with-purge.enabled=true`, nếu không `DROP TABLE` của Trino/dbt bị 403.

## 6. Lịch sử phiên
| Ngày | Việc chính |
|---|---|
| 15/12/2026 | M2 dọn Silver (chủ dự án đồng ý): expire toàn bộ snapshot cũ của 19 bảng `silver.*` (giữ snapshot hiện hành; dữ liệu và `dq_metrics` đối chiếu không đổi), file Iceberg 23,82 → 4,22 GB; `weed shell volume.vacuum` đưa volume SeaweedFS 16,7 → 7,3 GB. Gói Silver mới `datafabric-silver-20261215T094743Z.tar` (2,32 GB, 11 bảng, import thử khớp kiểu cột + tổng kiểm), gói 07/12 đã xoá. |
| 15/12/2026 | M2 Silver 0.3.0 (nhánh `silver/multisource-and-fixes`): sửa lỗi `not_reported` còn giá trị ở các biến có cờ `F_*` (M3 phát hiện) + test `assert_missing_value_is_null`; thêm `bmi_recode6`, `weight_gain_recode5` (BMI_R, WTGAIN_REC cho Phase 3G); dựng lại 2021–2024 (134/134 test mỗi năm, PTB/LBW không đổi), `silver_sim` 34/34. Thêm Silver đa nguồn `country_indicator`, `ref__country` (WHO/UNICEF/WB), `infant_outcome` (NCHS Linked), `signal_record`, `signal_sample` (TPEHG): 54/54 test, DAG `silver_multisource` (tạm dừng), `docs/silver/multisource.md`. Snapshot Silver đổi: Gold cần review lại gate snapshot. Trino 1 GB hết heap khi chạy nhiều năm liền nhau: khởi động lại Trino giữa các năm. |
| 15/12/2026 | Export Gold extensions M4/M6 hoàn tất tại `C:\DataFabricPackages\gold-extension-handoff\`: 4 snapshot-pinned CSV Phase 3E/3F/3H/3I, tổng 3.965 rows / 1.951.819 bytes; manifest ghi schema/count/size/SHA-256, README hợp nhất 22 factors + 4 cross-tabs + VLBW/ELBW. Bốn acceptance artifacts được lưu bền vững trong `evidence/` với checksum riêng. Không export partial/microdata, không sửa handoff manifest cũ hay frozen release. |
| 15/12/2026 | M3 Phase 3I: candidate `gold_test_outcomes_2021_2024_01.mart_birth_weight_outcome` thêm annual/monthly VLBW `<1500g` và ELBW `<1000g`; 156 rows, snapshot 3458737697412989114. Exact source/threshold/NULL/nesting/roll-up reconciliation, 25/25 dbt tests, Phase 3A mismatch 0, overwrite refusal và 8 release heads giữ nguyên. Chưa publish; M4 approval và M6 suppression vẫn OPEN; handoff `docs/gold/phase3i-outcomes-handoff.md`. |
| 15/12/2026 | M3 Phase 3H: candidate `gold_test_crosstab_2021_2024_01` thêm 4 cross-tab record-level age6 x smoking/diabetes/prior PTB và infant sex x plurality; partial 18.264 rows snapshot 2969293511706460305, mart 1.372 rows snapshot 3880686487869438654. Exact 64-bucket reconciliation, 96/96 validation tests, KPI mismatch 0, overwrite refusal và 8 release heads giữ nguyên. Chưa publish; 409 rows cần primary suppression, handoff `docs/gold/phase3h-cross-tab-handoff.md`. |
| 14/12/2026 | Model: `logit_age_education_v1` trên export `stat_birth_analysis` 2021–2024 (contract `birth_analysis_0.1.0`, 14.681.046 dòng, SHA-256 khớp). Cohort `in_us_total`, tuổi và học vấn eligible; fit 2021–2022, chấm 2023 và 2024 không refit. Sinh non năm xây 7.210.365 ca / 749.244 (10,39%), OR tuổi đã điều chỉnh 1,029 (1,028–1,029), ROC-AUC 0,559 trên cả ba khoảng. Nhẹ cân 7.209.422 / 614.460 (8,52%), OR tuổi 1,016 (1,015–1,016), AUC 0,558. Bỏ 210 ca tuổi source-imputed trong năm xây không đổi OR tuổi ở ba chữ số thập phân. Code `notebooks/ml/`, unit `tests/unit/test_ml_member5.py` 20/20, bảng ở `notebooks/ml/results/` (ô đếm dưới 10 để trống). Candidate vẫn `prediction_ready=FALSE`, serving FALSE. Chưa commit. Bronze/Silver/Gold không đổi. |
| 14/12/2026 | M3 Phase 3G BMI/weight gain: dừng trước build. Bronze có source recodes `BMI_R`/`WTGAIN_REC` 2016-2025 nhưng Silver snapshot/contract, reference labels và Foundation chưa expose; raw BMI 565-569 mức, weight gain 99 mức, `not_reported` còn raw values. Cần M4 duyệt recode/semantics và M2 tạo Silver candidate mới; handoff `docs/gold/phase3g-bmi-weight-gain-handoff.md`. Không DDL/snapshot. |
| 14/12/2026 | M3 Phase 3F: candidate `gold_test_infant_2021_2024_01.mart_infant_factor_outcome` thêm breakdown infant sex/plurality; 96 rows, snapshot 3583986306410369391. 39/39 dbt tests, exact source acceptance, KPI reconciliation 0 mismatch, overwrite refusal và 8 release heads giữ nguyên. Chưa publish; handoff `docs/gold/phase3f-infant-handoff.md`. |
| 14/12/2026 | M3 Phase 3E: candidate `gold_test_phase3e_2021_2024_02` thêm 20 maternal factors đơn biến cho M4/M6; partial 32.576 rows snapshot 1578346349723808674, mart 2.341 rows snapshot 4572185368583926010. 66/66 dbt tests, 64-bucket source acceptance, KPI reconciliation 0 mismatch, overwrite refusal và 8 release heads giữ nguyên. Chưa publish/prediction-ready; docs `phase3e-*`. |
| 13/12/2026 | M6 storytelling: `docs/viz/m6-storytelling.md` (bối cảnh, cung kịch, checklist 7 bước B12, kịch bản 7 phút, Q&A) dựa trên bài giảng `data_pdf/` (chưa Git-ignore, không commit). Dashboard: tiêu đề nêu kết luận, RR dạng điểm trên thang log, retry khi Superset trả 429. |
| 13/12/2026 | M6 (Kiên): serving `transform/viz/m6_serving.py` (7 bảng `viz_*`, D-04/D-06..D-09, checks S-01..S-08 PASS trên gói export thật, khớp M4) → `transform/viz/load_trino.py` → Iceberg `lakehouse.gold_viz_2021_2024_r1` → **Superset 6.1.0** (`infra/compose/bi.yml`, profile `bi`, cổng 127.0.0.1:8090, mem 1g) + `infra/config/superset/provision.py` (4 dashboard, 22 chart, insight đọc từ Trino; chạy lại idempotent). Trên máy này stack chỉ bật trino + phụ thuộc (không Airflow, Bronze trống); gói export ở `data/gold-agg/` (chỉ aggregates). Đã chụp kiểm tra 4 dashboard. Unit 13 (M6) + 10 (M4) đạt. Tài liệu `docs/viz/m6-report.md`. Chưa commit. |
| 10/12/2026 | M4: KPI/EDA trên 4 mart của `gold_release_2021_2024_r1` — 84/84 kiểm tra PASS (contract, phạm vi release, đối chiếu CDC/NCHS ±0,02 điểm % và control count). Chốt D-01..D-11 và bản ghi phê duyệt nghiệp vụ M4 (`docs/analytics/`); module `transform/analytics/m4_gold.py` + 10 unit tests; notebook `notebooks/analytics/`. Public serving, suppression (M6) và approval M2/M3/M5 vẫn OPEN. |
| 09/12/2026 | M3 Phase 5: 3 OLAP cases / 7 SQL variants, 1 warm-up + 3 repeats, 28 query executions và 2 demos hoàn tất; counts/NULLs/grain equivalent, snapshot heads không đổi. Observed median client ratio Foundation/mart ~2,58–4,81×, không significance/SLA claim. Results ở Git-ignored `backups/gold-benchmarks/phase5_run_02`; docs `phase5-*`; 9 unit tests đạt. Phase 4A frozen và Phase 4B deferred, không DDL/DML/publication. |
| 09/12/2026 | M3 Phase 4A: release `gold_release_2021_2024_r1` PREPARED_UNPUBLISHED, read-only validation 8/8 products PASS. Copy/checksum 107 evidence artifacts (~50,7 MiB) từ 7 captures tới Git-ignored `backups/gold-releases/`; source originals/candidates không đổi. M2–M6 approvals OPEN; không publisher/pointer/serving activation. Spec/retention và Phase 4B design ở `docs/gold/phase4*.md`. |
| 09/12/2026 | M3 Phase 3D: `gold_test_stat_2021_2024_01.stat_birth_analysis` validated, chưa publish: 14.681.046 records, 36 columns; 37 schema tests và exact source reconciliation đạt. 64 bounded writes, peak ~187,7 MiB; xử lý lỗi SELECT acceptance toàn bảng bằng kiểm theo năm và retry chỉ đọc. Handoff M5 (prediction/splits OPEN) và guide M6 ở `docs/gold/phase3d-*`, `member6-consumer-guide.md`; source/marts cũ không đổi. |
| 09/12/2026 | M3 Phase 3C: `gold_test_dq_2021_2024_01.mart_data_quality` đã validated, chưa publish: 1.364 observations / 93 metric IDs (992 Gold completeness + 372 Silver DQ history). 28 schema tests + exact reconciliation đạt; 4 input snapshots và marts cũ không đổi. Serving FALSE, suppression policy OPEN. Evidence/catalog/giới hạn: `docs/gold/phase3c-results.md`; không phải realtime monitor hoặc chứng nhận toàn pipeline đạt DQ. |
| 04/12/2026 | README viết lại: tóm tắt dự án, sơ đồ kiến trúc theo lớp + sơ đồ luồng medallion (ảnh PNG từ `docs/diagrams/*.mmd`, vì GitHub thu nhỏ Mermaid rộng), bảng stack có `mem_limit`, số dòng Bronze, cổng SeaweedFS; đã soát sơ đồ với code (Spark chỉ đọc `staging` cho NCHS, API/TPEHG gửi dòng qua Spark Connect) |
| 04/12/2026 | `data-access.md` mục 8: ví dụ PTB/LBW theo năm (NCHS) và LBW Việt Nam (WHO, kỳ mới nhất) đã chạy thử, khớp số kiểm chứng; tin nhắn mẫu trỏ tới `data-access.md` |
| 04/12/2026 | Bỏ nội dung phân công trong tài liệu (chủ dự án: không phân công) |
| 04/12/2026 | Hoàn thiện tài liệu bàn giao: `handoff.md` mục 0 (gửi gì, tin nhắn mẫu cho thành viên); `local-setup.md`, README, `snapshot.md` khớp với `.env` đã commit (bỏ bước tạo/lấy `.env`, sửa thông báo lỗi, mục 8 theo lộ trình 7 bước); bỏ gợi ý `host.docker.internal` |
| 04/12/2026 | Thử lại bản clone sạch từ GitHub + snapshot (project `dftest`, đã xoá): 14 service OK, `21829290`, dbt debug OK, e2e 38/38, unit 63/63, 4 UI trả về 200/302. Commit `.env` theo quyết định chủ dự án (ADR 0011), bước lấy `.env` từ snapshot thành tuỳ chọn |
| 04/12/2026 | Một lộ trình đọc duy nhất 7 bước cho thành viên mới (README, `docs/README.md`, `handoff.md` mục 2, `team-guide.md`): cài đặt → kiến trúc → điều khoản → chuẩn làm việc/vai trò → dữ liệu Bronze → công cụ |
| 04/12/2026 | `team-guide.md` viết lại theo kiến trúc (CLAUDE.md/ADR: đặt tên, Iceberg v2, dbt/Spark Connect/Airflow 3, Asset bronze→silver→gold, `restricted_*`, cột bắt buộc `birth_event`, BI = Superset theo ADR 0008, thư mục `notebooks/ml|viz`); bảo trì Iceberg phủ `silver`/`gold`; macro dbt `suppress_small_cell` + biến `small_cell_threshold`; `.sqlfluff` + hook sqlfluff 4.6.0 và nbstripout 0.9.2; unit 63 + e2e 38 đạt |
| 04/12/2026 | `docs/bronze-catalog.md` sinh tự động từ metadata (`ingestion/bronze_catalog.py`, 18 bảng, 1.821 cột, 0 thiếu mô tả; unit 63); README: sơ đồ Mermaid + bảng truy cập (đã mở thử 4 UI bằng trình duyệt); ghi nhận lần chạy lỗi cũ của `iceberg_maintenance` (lỗi khi phát triển, đã sửa) vào `operations.md` |
| 04/12/2026 | `docs/team-guide.md`: hướng dẫn cả nhóm theo vai trò (Silver, Gold, Model, Visualization theo domain), hợp đồng giữa các tầng, quy ước Git/thư mục, số kiểm chứng PTB/LBW; thử tải NCHS đầy đủ vào silver bằng Trino (21,8 triệu dòng, 77 giây; đã xoá bảng thử) |
| 04/12/2026 | Hướng dẫn cài đặt đầy đủ (`local-setup.md` viết lại: chuẩn bị máy, 2 cách, lệnh theo terminal, checklist 4 bước, xử lý sự cố); lấy `.env` từ snapshot bằng tar trong Docker (tar của Git trên Windows lỗi với `C:`); import chỉ so secret, chấp nhận CRLF và đổi cổng; kiểm bằng import thật trên PowerShell + checklist (e2e 38/38) |
| 04/12/2026 | Hoàn thiện tài liệu: `docs/README.md` (mục lục), `docs/runbook/teamwork.md` (làm việc nhóm, Git, khôi phục bảng: đã thử rollback trên Trino), viết lại `architecture.md` theo hệ thống thực tế, `compliance.md` mục 5 (snapshot), đánh dấu tài liệu lịch sử |
| 04/12/2026 | Snapshot xuất/nhập (ADR 0010, e2e 38/38 trên bản khôi phục); bảo trì xoá thật, giữ 60 ngày; xoá image toolbox |
| 04/12/2026 | Push GitHub; M8 bàn giao dùng ngay (ADR 0009): sinh `.env`, tự nạp Bronze, dbt, `transform/`, purge; kiểm bằng stack sạch; unit 61, e2e 38 |
| 03/12/2026 | NCHS 2025 + layout; WHO, World Bank, TPEHG; release check; NCHS Linked; Kafka; bỏ M6; backfill NCHS 2020–2024 (ngoại lệ 2021 lãnh thổ); bật streaming; bảo trì; e2e 34 pass; tài liệu bàn giao. **MVP xong** |
