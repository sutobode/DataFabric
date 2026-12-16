# Công cụ xuất Gold candidates (read-only)

Tiện ích này đọc đúng Iceberg snapshots được chỉ định trong `tools/export_gold.py`, kiểm tra schema/counts rồi ghi CSV/Parquet cục bộ. **Không tự upload** và chỉ dành cho chia sẻ nội bộ có kiểm soát. Các bảng là validated candidates, chưa official publish/public-serving approved.

## Cài đặt trên Windows

Yêu cầu Python 3.11+ và truy cập Trino đã được chủ dữ liệu cho phép. Mở PowerShell:

```powershell
cd C:\Users\Asus\Desktop\DataFabric\docs\gold\handoff\export-tools
$venv = "C:\DataFabricPackages\gold-handoff-venv"
py -3.11 -m venv $venv
& "$venv\Scripts\python.exe" -m pip install -r .\requirements.txt
```

Dependencies đã pin: `trino==0.340.0` và `pyarrow==26.0.1`.

## Cấu hình Trino

Đặt các biến trong cùng cửa sổ PowerShell trước khi chạy:

```powershell
$env:TRINO_HOST = "127.0.0.1"
$env:TRINO_PORT = "8080"
$env:TRINO_USER = "analyst"
$env:TRINO_SCHEME = "http"
```

`127.0.0.1:8080` là endpoint local được ghi trong [runbook Trino](../../../runbook/data-access.md), không phải địa chỉ dùng chung. `TRINO_HOST` và `TRINO_USER` là bắt buộc; port mặc định `8080`, scheme mặc định `http`. Nếu môi trường của nhóm dùng endpoint khác, chỉ nhập endpoint được chủ dữ liệu cung cấp. Nếu có password, đặt qua biến môi trường `TRINO_PASSWORD` và bắt buộc dùng `TRINO_SCHEME=https`; password không được ghi vào log/manifest. Không commit credentials.

## Chạy

Chạy từ thư mục `export-tools`:

```powershell
$venv = "C:\DataFabricPackages\gold-handoff-venv"
& "$venv\Scripts\python.exe" .\tools\export_gold.py --dry-run
& "$venv\Scripts\python.exe" .\tools\export_gold.py --aggregates-only
& "$venv\Scripts\python.exe" .\tools\export_gold.py --statistics-only
& "$venv\Scripts\python.exe" .\tools\export_gold.py --all
& "$venv\Scripts\python.exe" .\tools\export_gold.py --extensions-only
& "$venv\Scripts\python.exe" .\tools\export_gold.py --finalize-extensions
```

`--dry-run` kiểm tra kết nối, exact snapshots, schema/cột và counts (bao gồm counts theo năm của statistical product), nhưng không ghi dữ liệu hoặc manifest. Mỗi chế độ export chỉ kiểm tra snapshot/counts của các bảng thuộc chế độ đó; `--all` kiểm tra cả năm tables. Count kiểm chứng statistical product là truy vấn aggregate theo năm, không tải records về máy.

`--extensions-only` chỉ xuất bốn aggregate marts Phase 3E/3F/3H/3I vào `C:\DataFabricPackages\gold-extension-handoff`; không đọc lại datasets cũ hoặc statistical microdata. `--finalize-extensions` kiểm integrity package rồi lưu bốn acceptance artifacts và README hợp nhất theo cơ chế no-overwrite.

Gold Release R2 dùng registry và privacy policy riêng. Chạy từ **thư mục gốc repo**; output root phải tồn tại và package ID mới không được tồn tại:

```powershell
python .\docs\gold\handoff\export-tools\tools\export_gold.py --r2-internal `
  --r2-release-manifest .\backups\gold-releases\gold_release_030_r2\manifest.json `
  --r2-output-root C:\DataFabricPackages
```

Chế độ này ủy quyền cho `transform.jobs.gold_release_r2`, không dùng registry legacy ở đầu file. Nó chỉ export internal aggregates/reference theo release R2; statistical microdata và signal record/sample rows vẫn bị loại. Package hiện hành đã hoàn tất nên chạy lại cùng output root sẽ bị no-overwrite guard chặn; chỉ chạy lệnh khi tạo package ID mới trong code theo quy trình release.

## Kết quả

Mặc định mọi đầu ra nằm ở `C:\DataFabricPackages\gold-handoff\`:

```text
aggregates\mart_ptb_lbw_rate.csv
aggregates\mart_birth_trend.csv
aggregates\mart_maternal_risk.csv
aggregates\mart_data_quality.csv
statistics\stat_birth_analysis_2021.parquet
statistics\stat_birth_analysis_2022.parquet
statistics\stat_birth_analysis_2023.parquet
statistics\stat_birth_analysis_2024.parquet
manifest.json
```

Manifest ghi trạng thái toàn lượt, table/snapshot, expected và observed counts, export time UTC, format, column names/Trino types, file size và SHA-256. Không ghi host/user/password. CSV giữ nguyên header/cột theo schema; SQL NULL được mã hóa `\N`, còn string bắt đầu bằng `\` được escape thêm một `\`. Dùng types trong manifest khi đọc CSV. Parquet giữ types/nulls qua PyArrow; field order/name được kiểm tra.

## Resume và kiểm tra integrity

Chạy lại đúng lệnh sau khi lỗi/ngắt. File đã có manifest `verified` sẽ được kiểm tra lại checksum/count rồi skip; file chưa có bản ghi verified hoặc mismatch sẽ **không bị ghi đè**. Mỗi file mới được ghi vào temp cùng thư mục, kiểm count/hash rồi rename; manifest chỉ báo `complete` khi mọi file của chế độ chạy đã verified. File temp dở dang không được coi là output thành công.

Kiểm tra manifest và một checksum trong PowerShell:

```powershell
Get-Content C:\DataFabricPackages\gold-handoff\manifest.json
Get-FileHash -Algorithm SHA256 C:\DataFabricPackages\gold-handoff\aggregates\mart_ptb_lbw_rate.csv
```

Đối chiếu `sha256`, `size_bytes`, `row_count` và `status` của file trong manifest. CSV có header nên số data rows là `expected_rows`; Parquet row count được ghi trong manifest và footer file.

## Chia sẻ theo vai trò

- **M4:** bốn CSV aggregate; dùng marts PTB/LBW, monthly trend, maternal descriptive và DQ theo phạm vi EDA được thống nhất.
- **M6:** aggregate CSV phù hợp dashboard **nội bộ**; chưa được public-serve. Các candidate hiện `is_safe_for_public_serving=FALSE`, suppression còn OPEN. Áp dụng [quy định compliance](../../../compliance.md), bao gồm ẩn ô NCHS dưới 10 khi công bố; không tự biến candidate thành release được duyệt.
- **M5:** bốn Parquet theo năm; statistical product chứa **birth-record-level public-use microdata**. Chỉ gửi tới folder riêng tư có access-control đã được duyệt và chỉ cho người được phép. Đây **không phải prediction/ML-ready**.

Google Drive chỉ là nơi lưu trữ riêng tư do nhóm tự quản lý; công cụ không kết nối/upload. Xác minh đúng người nhận, quyền tối thiểu cần thiết, chính sách lưu giữ và không bật link công khai trước khi tải file. Không đưa dữ liệu export vào Git, email công khai hoặc dashboard công khai. Technical validation không đồng nghĩa business approval hay publication.

## Kiểm thử tiện ích

```powershell
$venv = "C:\DataFabricPackages\gold-handoff-venv"
& "$venv\Scripts\python.exe" -m unittest discover -s .\tools -p "test_*.py" -v
```
