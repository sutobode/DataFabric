# Mục lục tài liệu — DataFabric Lakehouse

Toàn bộ tài liệu viết bằng tiếng Việt, cập nhật 16/12/2026. Tìm theo việc bạn cần làm.

> **Người bàn giao** (gửi repo + dữ liệu cho thành viên): `handoff.md` mục 0, có tin nhắn mẫu.

## Tôi mới vào nhóm: đọc theo thứ tự
Đây là lộ trình duy nhất (giống `team-guide.md`).

| Bước | Tài liệu | Để làm gì |
|---|---|---|
| 1 | `../README.md` | Tổng quan, sơ đồ kiến trúc, địa chỉ truy cập |
| 2 | `runbook/local-setup.md` mục 3A, 4 | **Cài đặt** từ repo + file snapshot nhận từ nhóm, kiểm tra cài thành công |
| 3 | `architecture.md` mục 1–6 | **Lakehouse hoạt động ra sao**: các thành phần, dữ liệu được nạp vào Bronze thế nào (batch, streaming), các tầng |
| 4 | `compliance.md` | Điều khoản dữ liệu, **bắt buộc trước khi dùng dữ liệu** |
| 5 | `team-guide.md` | **Chuẩn làm việc** (đặt tên, công cụ, nối tầng, kiểm thử, Git) và hướng dẫn **theo vai trò**: Silver, Gold, Model, Visualization |
| 6 | `handoff.md` mục 3–5, `bronze-catalog.md`, `sources/<nguồn>.md` | **Hiểu dữ liệu Bronze**: có gì, bẫy dữ liệu, từ điển cột, gợi ý ánh xạ Silver |
| 7 | `../transform/README.md`, `runbook/data-access.md` | **Dùng công cụ**: dbt / PySpark để xây Silver/Gold; Trino, DBeaver, Python, Spark để khai thác |

Tra cứu khi cần: `../CLAUDE.md` (quy ước bắt buộc), `adr/` (lý do các quyết định), `runbook/operations.md` (vận hành, lỗi thường gặp), `runbook/teamwork.md` (đồng bộ, khôi phục bảng), `definitions.md`.

## Dựng và chạy lakehouse
| Tài liệu | Nội dung |
|---|---|
| [`runbook/local-setup.md`](runbook/local-setup.md) | Dựng từ đầu: sinh `.env`, `docker compose up -d`, Bronze tự nạp |
| [`runbook/snapshot.md`](runbook/snapshot.md) | Xuất/nhập snapshot: có Bronze sau khoảng 10 phút, không phải nạp lại |
| [`runbook/operations.md`](runbook/operations.md) | Lịch DAG, nạp lại hoặc thêm năm NCHS, thêm nguồn, bảo trì Iceberg, streaming, lỗi thường gặp |
| [`runbook/resources.md`](runbook/resources.md) | RAM, CPU, đĩa đo thực tế; dọn dẹp an toàn |

## Khai thác dữ liệu
| Tài liệu | Nội dung |
|---|---|
| [`runbook/data-access.md`](runbook/data-access.md) | **Dùng dữ liệu Bronze**: Trino CLI, DBeaver, Python, Spark Connect, file gốc, quy ước khi truy vấn, ví dụ PTB/LBW đã chạy thử |
| [`../transform/README.md`](../transform/README.md) | Viết ELT Silver/Gold bằng dbt (có sẵn) hoặc PySpark |
| [`definitions.md`](definitions.md) | Định nghĩa PTB, LBW, SGA, tử vong sơ sinh |
| [`analytics/`](analytics/) | **Phân tích M4 trên Gold**: báo cáo, KPI catalog, quyết định D-01..D-11, bản ghi phê duyệt nghiệp vụ, đặc tả hiển thị cho M6 |
| [`../notebooks/ml/README.md`](../notebooks/ml/README.md) | **Model, 14/12/2026**: tuổi mẹ và học vấn với sinh non / nhẹ cân trên export `stat_birth_analysis` 2021–2024; OR, ROC-AUC, calibration; candidate vẫn unpublished |
| [`viz/`](viz/) | **Dashboard M6 (Superset)**: tầng serving `viz_*`, 7 dashboard theo persona (Gold R2, gồm kết quả thống kê M5), kiểm chứng hiển thị, cách chạy lại |
| [`gold/phase6b-silver-030-compatibility.md`](gold/phase6b-silver-030-compatibility.md) | **Gold Phase 6B**: cấu hình snapshot-pinned cho `silver_030`, compatibility gates, kết quả compile read-only và phạm vi Phase 6C |
| [`gold/phase6c1-foundation-030.md`](gold/phase6c1-foundation-030.md) | **Gold Phase 6C.1**: Foundation 0.3.0 create-only, exact acceptance, so sánh legacy và preservation heads |
| [`gold/phase6c2-core-marts-030.md`](gold/phase6c2-core-marts-030.md) | **Gold Phase 6C.2**: five core marts 0.3.0, exact acceptance, legacy differences và preservation heads |
| [`gold/phase6c3-extension-marts-030.md`](gold/phase6c3-extension-marts-030.md) | **Gold Phase 6C.3**: Phase 3E/3F/3H/3I trên Silver 0.3.0, exact acceptance, suppression profiling và preservation heads |
| [`gold/phase6d-country-health-030.md`](gold/phase6d-country-health-030.md) | **Gold Phase 6D**: warehouse WHO/UNICEF/WDI trên Silver 0.3.0, provenance, source reconciliation, OLAP mẫu và handoff M4/M6 |
| [`gold/phase6e-infant-mortality-030.md`](gold/phase6e-infant-mortality-030.md) | **Gold Phase 6E**: NCHS Linked period death warehouse/marts, denominator-compatible US rates, exact acceptance và preservation |
| [`gold/phase6f-tpehg-signal-030.md`](gold/phase6f-tpehg-signal-030.md) | **Gold Phase 6F**: TPEHG recordings/sample warehouse, stream coverage, replay lineage, window summaries, acceptance và M4/M6 handoff |
| [`gold/phase6g-consolidated-release-r2.md`](gold/phase6g-consolidated-release-r2.md) | **Gold Phase 6G**: release R2 hợp nhất 30 products, package nội bộ snapshot-pinned, privacy exclusions, validation và giới hạn publication |
| [`gold/handoff/README.md`](gold/handoff/README.md) | **Bàn giao Gold R2 cho M4/M5/M6**: package inventory, hướng dẫn theo vai trò, access/suppression/methodology gates |
| [`gold/phase6e-infant-mortality-olap.md`](gold/phase6e-infant-mortality-olap.md) | Truy vấn OLAP mẫu cho counts, weighted estimates, mortality rates và profiles Phase 6E |
| [`gold/phase6e-infant-mortality-m4-m6-handoff.md`](gold/phase6e-infant-mortality-m4-m6-handoff.md) | Điểm OPEN về methodology, cause labels, suppression và serving cho M4/M6 |
| [`gold/phase3g-results.md`](gold/phase3g-results.md) | **Gold Phase 3G**: mart mô tả BMI/absolute weight gain theo source recodes, exact reconciliation, limitations và M4/M6 handoff |
| [`bronze-catalog.md`](bronze-catalog.md) | **Danh mục Bronze sinh tự động**: 18 bảng, số dòng, partition, kỳ nạp, mô tả từng cột (xem được trên GitHub, không cần bật stack) |
| [`sources/`](sources/) | Từng nguồn: từ điển cột, bảng mã, số dòng đối chiếu, bẫy, **gợi ý ánh xạ Silver** |

Tài liệu nguồn: [`nchs_natality.md`](sources/nchs_natality.md) · [`nchs_linked.md`](sources/nchs_linked.md) · [`who_gho.md`](sources/who_gho.md) · [`unicef.md`](sources/unicef.md) · [`worldbank.md`](sources/worldbank.md) · [`physionet_tpehg.md`](sources/physionet_tpehg.md) · [`stream_tpehg_signal.md`](sources/stream_tpehg_signal.md). Mẫu cho nguồn mới: [`_template.md`](sources/_template.md).

## Kiến trúc và quyết định
| Tài liệu | Nội dung |
|---|---|
| [`architecture.md`](architecture.md) | Sơ đồ hệ thống đã dựng: thành phần, triển khai, luồng nạp, streaming, tầng dữ liệu, RAM |
| [`adr/`](adr/) | Quyết định kiến trúc 0001–0011 (lý do chọn từng thành phần) |
| [`data-sources.md`](data-sources.md) | Danh mục nguồn: lõi (đã nạp), tuỳ chọn, mở rộng (cần đăng ký) |

| ADR | Chủ đề |
|---|---|
| [0001](adr/0001-mvp-stack.md) | Stack MVP |
| [0002](adr/0002-object-storage-seaweedfs.md) | Lưu trữ SeaweedFS (thay MinIO) |
| [0003](adr/0003-catalog-polaris.md) | Catalog Polaris (Iceberg REST) |
| [0004](adr/0004-spark-connect.md) | Spark Connect |
| [0005](adr/0005-bronze-conventions.md) | Quy ước Bronze |
| [0006](adr/0006-streaming-kafka-spark.md) | Streaming Kafka → Spark |
| [0007](adr/0007-minimal-ram-educational-mvp.md) | RAM tối thiểu (MVP giáo dục) |
| [0008](adr/0008-bi-notebook-post-mvp.md) | Superset/Jupyter chuyển Sau MVP |
| [0009](adr/0009-ready-to-use-handoff.md) | Dùng ngay: tự nạp Bronze, dbt có sẵn |
| [0010](adr/0010-lakehouse-snapshot.md) | Snapshot chia sẻ trong nhóm; bảo trì giữ 60 ngày |
| [0011](adr/0011-commit-local-env.md) | Commit `.env` của stack local (secret chỉ dùng nội bộ); phải thay trước khi mở cổng ra mạng |

## Lịch sử và trạng thái
| Tài liệu | Nội dung |
|---|---|
| [`../PROGRESS.md`](../PROGRESS.md) | Trạng thái hiện tại, việc chờ quyết định (cập nhật mỗi phiên) |
| [`../TASKS.md`](../TASKS.md) | Kế hoạch M0–M8 (đã xong), Sau MVP, Backlog |
| [`implementation-analysis.md`](implementation-analysis.md) | Phân tích trước triển khai (03/12/2026), **lịch sử**. Hiện trạng xem `architecture.md` |
| [`verification-report.md`](verification-report.md) | Kiểm chứng nguồn và version (02/12/2026), **lịch sử** |
