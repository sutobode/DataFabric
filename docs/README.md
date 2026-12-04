# Mục lục tài liệu — DataFabric Lakehouse

Toàn bộ tài liệu viết bằng tiếng Việt, cập nhật 04/12/2026. Tìm theo việc bạn cần làm.

## Tôi mới vào nhóm
| Thứ tự | Tài liệu | Nội dung |
|---|---|---|
| 1 | [`../README.md`](../README.md) | Tổng quan, bắt đầu nhanh (2 lệnh) |
| 2 | [`handoff.md`](handoff.md) | **Bắt đầu từ đây:** hiện trạng, Bronze có gì, 10 bẫy dữ liệu, cách làm Silver/Gold |
| 3 | [`compliance.md`](compliance.md) | Điều khoản dữ liệu, **bắt buộc đọc trước khi dùng dữ liệu** |
| 3b | [`team-guide.md`](team-guide.md) | **Hướng dẫn theo vai trò**: Silver, Gold, Model, Visualization theo domain |
| 4 | [`runbook/teamwork.md`](runbook/teamwork.md) | Làm việc nhóm: mỗi người một bản, quy trình Git, đồng bộ dữ liệu, khôi phục bảng |
| 5 | [`../CLAUDE.md`](../CLAUDE.md) | Quy ước bắt buộc: stack, version, đặt tên, code style |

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
| [`runbook/data-access.md`](runbook/data-access.md) | Xem/truy vấn: Trino CLI, DBeaver, Python, Spark Connect, file gốc |
| [`../transform/README.md`](../transform/README.md) | Viết ELT Silver/Gold bằng dbt (có sẵn) hoặc PySpark |
| [`definitions.md`](definitions.md) | Định nghĩa PTB, LBW, SGA, tử vong sơ sinh |
| [`bronze-catalog.md`](bronze-catalog.md) | **Danh mục Bronze sinh tự động**: 18 bảng, số dòng, partition, kỳ nạp, mô tả từng cột (xem được trên GitHub, không cần bật stack) |
| [`sources/`](sources/) | Từng nguồn: từ điển cột, bảng mã, số dòng đối chiếu, bẫy, **gợi ý ánh xạ Silver** |

Tài liệu nguồn: [`nchs_natality.md`](sources/nchs_natality.md) · [`nchs_linked.md`](sources/nchs_linked.md) · [`who_gho.md`](sources/who_gho.md) · [`unicef.md`](sources/unicef.md) · [`worldbank.md`](sources/worldbank.md) · [`physionet_tpehg.md`](sources/physionet_tpehg.md) · [`stream_tpehg_signal.md`](sources/stream_tpehg_signal.md). Mẫu cho nguồn mới: [`_template.md`](sources/_template.md).

## Kiến trúc và quyết định
| Tài liệu | Nội dung |
|---|---|
| [`architecture.md`](architecture.md) | Sơ đồ hệ thống đã dựng: thành phần, triển khai, luồng nạp, streaming, tầng dữ liệu, RAM |
| [`adr/`](adr/) | Quyết định kiến trúc 0001–0010 (lý do chọn từng thành phần) |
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

## Lịch sử và trạng thái
| Tài liệu | Nội dung |
|---|---|
| [`../PROGRESS.md`](../PROGRESS.md) | Trạng thái hiện tại, việc chờ quyết định (cập nhật mỗi phiên) |
| [`../TASKS.md`](../TASKS.md) | Kế hoạch M0–M8 (đã xong), Sau MVP, Backlog |
| [`implementation-analysis.md`](implementation-analysis.md) | Phân tích trước triển khai (03/12/2026), **lịch sử**. Hiện trạng xem `architecture.md` |
| [`verification-report.md`](verification-report.md) | Kiểm chứng nguồn và version (02/12/2026), **lịch sử** |
