# Phase 6A - Safe, Isolated Silver 0.3.0 Import

**Trạng thái:** `COMPLETED_ISOLATED` ngày 15/12/2026. Import create-only vào `silver_030`; không publication hoặc đổi cấu hình Gold.

## Preflight

- Nhánh `gold/data-warehouse`, HEAD `dd11afa2b2c30245d5cadcb864a7f2d872659e0c` khớp `origin/dev` tại preflight.
- Package: `datafabric-silver-20261215T094743Z.tar` (2.318.489.600 bytes), SHA-256 `994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850` từ checksum đã xác minh.
- Ổ C còn 116.396.716.032 bytes; volume dữ liệu hiện hữu khoảng 4,72 GB. `silver_030` chưa tồn tại.
- Các Silver head: `birth_event=8288343443242429313`, `dq_metrics=7233051387058410841`, `maternal_factor=4595227908151560540`, `quarantine__birth_event=4599862034872801442`, `ref__kpi_reference=1587165297797176249`, `ref__nchs_code=6200340540887172668`.
- Tám Gold head được chấp nhận giữ nguyên: `dim_birth_month=5382557955535977871`, `dim_mother_education=5602034750738763806`, `fact_birth_outcome=804635036927490179`, `mart_ptb_lbw_rate=9065534424054956328`, `mart_birth_trend=1577082761990391575`, `mart_maternal_risk=3066056493354283186`, `mart_data_quality=8869597602217907275`, `stat_birth_analysis=816210909517844841`.
- Time travel đọc được bốn input Silver được Gold pin: `birth_event=8288343443242429313`, `maternal_factor=4595227908151560540`, `ref__nchs_code=6200340540887172668`, `dq_metrics=7233051387058410841`.

## Backup Và Blocker

Nguyên nhân: project Docker hiện tại được tạo ngày 07/12 nhưng chưa từng tạo container Kafka; `datafabric_kafka-data` chỉ được Compose tạo rỗng tại lần export lỗi ngày 15/12. Cấu hình không sai: broker và snapshot cùng tham chiếu named volume `kafka-data`, broker mount đúng `/var/lib/kafka/data`. Đây là broker chưa khởi tạo trong service state chọn lọc, không có volume/container lịch sử trong project hiện tại để bị mất hoặc mount nhầm.

Đã chạy đúng init Compose: Kafka healthy, `kafka-init` exit 0, topic `physionet.tpehg.signal` có 3 partition/replication 1; không chạy producer. Sau đó cold snapshot theo runbook thành công:

- Archive: `backups/datafabric-snapshot-20261215T121718Z.tar`, 4.742.973.440 bytes.
- SHA-256: `7dbbf8a23ecb039e62634c00780257e94c0efdf353eb62cd56b87ff27673c26a`, kiểm lại `OK`.
- Thành phần thực tế: `.env`, `SNAPSHOT_INFO`, `pg-data` (79.208 KiB), `seaweedfs-data` (4.531.616 KiB), `kafka-data` (100 KiB).
- Restore theo `docs/runbook/snapshot.md` mục 2, chỉ vào ba volume mới/rỗng với secret `.env` khớp. **Chưa restore-test backup này.**

## Import Và Validation

Importer đã được siết create-only: `DROP TABLE IF EXISTS ... PURGE` chỉ chạy khi chủ động dùng `--replace`. Phase 6A không dùng cờ này; target được xác nhận chưa tồn tại ngay trước import.

| Bảng `silver_030` | Dòng | Snapshot |
|---|---:|---:|
| `birth_event` | 14.681.046 | 9115536262653787839 |
| `maternal_factor` | 14.681.046 | 4795441758377343740 |
| `quarantine__birth_event` | 87 | 6243795763350572784 |
| `dq_metrics` | 3.410 | 5515455704722143908 |
| `ref__nchs_code` | 120 | 4587950446424666102 |
| `ref__kpi_reference` | 12 | 7056478535393089461 |
| `country_indicator` | 232.973 | 724860652191518143 |
| `ref__country` | 314 | 3199521288385298021 |
| `infant_outcome` | 40.115 | 4894865713247272759 |
| `signal_record` | 300 | 2330340160857076772 |
| `signal_sample` | 63.444 | 2064890195327157217 |

- 11/11 schema (tên, kiểu, nullable, số cột) khớp chính xác manifest; counts từng năm/bảng khớp. `birth_event`, `maternal_factor`, quarantine và các bảng đa nguồn mang contract `0.3.0`; `dq_metrics` giữ đúng lịch sử 0.1.3/0.1.4/0.1.5/0.3.0. Hai bảng reference NCHS không có cột contract theo manifest.
- PTB US smoke test 2021-2024: `10,48%`, `10,38%`, `10,40%`, `10,40%`.
- `bmi_recode6` và `weight_gain_recode5` cùng status hiện diện; status valid/not_reported/unknown, 0 bất nhất known-null hoặc missing-non-null.

## Preservation

Sau import, 6 original Silver heads và 8 frozen release r1 heads khớp preflight. Sáu validated extension heads cũng giữ nguyên: Phase 3E `1578346349723808674`/`4572185368583926010`, 3F `3583986306410369391`, 3H `2969293511706460305`/`3880686487869438654`, 3I `3458737697412989114`. Bốn historical Silver snapshots được Gold pin vẫn đọc được. Frozen release/exports không sửa; 5 dịch vụ ban đầu chạy lại, Kafka dừng. SQL và schema validator lưu tại `backups/phase6a-silver-030-import/`.
