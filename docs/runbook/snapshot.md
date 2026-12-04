# Runbook — Snapshot lakehouse: chia sẻ Bronze đã nạp cho thành viên khác

Snapshot là một file `.tar` chứa toàn bộ trạng thái lakehouse của một máy:
- Dữ liệu Bronze: file gốc và bảng Iceberg trong SeaweedFS.
- Catalog Polaris và lịch sử Airflow (PostgreSQL).
- Kafka cùng checkpoint streaming.
- File `.env` của máy nguồn.

Thành viên nhận snapshot có ngay Bronze trong khoảng 10 phút, không phải nạp lại 6–7 giờ từ nguồn (ADR 0010). Mọi thứ chạy cục bộ bằng Docker, không dùng cloud.

> ⚠️ **Snapshot chứa dữ liệu cá thể NCHS** (và `.env`). Chỉ chia sẻ trong nhóm qua kênh nội bộ (ổ chung, USB). **Không** đưa lên GitHub hay nơi công khai. Dữ liệu NCHS vẫn theo điều khoản: cấm tái định danh, cấm liên kết dữ liệu (`docs/compliance.md`).

Snapshot mới nhất (04/12/2026): `backups/datafabric-snapshot-20261204T033805Z.tar`, 3,6 GB, kèm file `.sha256`. Thư mục `backups/` không được commit (`.gitignore`).

## 1. Xuất snapshot (máy đang có dữ liệu)
```bash
docker compose stop                                          # bắt buộc: dừng stack để file nhất quán
docker compose --profile snapshot run --rm snapshot-export   # ~10 phút, ghi vào ./backups/
docker compose up -d                                         # chạy lại
```
Kết quả: `backups/datafabric-snapshot-<UTC>.tar` và `.tar.sha256`. Nếu stack chưa dừng, lệnh xuất sẽ báo lỗi và không ghi gì.

## 2. Nhập snapshot (máy mới)
Thực hiện **trước** lần `docker compose up -d` đầu tiên. Hướng dẫn đầy đủ cho người mới, gồm chuẩn bị máy và kiểm tra: `local-setup.md` mục 3A.
```bash
git clone https://github.com/sutobode/DataFabric.git
cd DataFabric
mkdir backups        # chép file .tar và .tar.sha256 vào đây
# lấy .env đi kèm snapshot (tar chạy trong container: giống nhau trên Windows/macOS/Linux)
docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim tar -xf backups/datafabric-snapshot-20261204T033805Z.tar .env
docker compose --profile snapshot run --rm snapshot-import datafabric-snapshot-20261204T033805Z.tar   # ~7 phút
docker compose up -d                                         # lần đầu build 2 image ~10–15 phút
```
- Repo đã có `.env` khớp snapshot hiện hành (ADR 0011), nên lệnh lấy `.env` ở trên là tuỳ chọn. Xuất snapshot từ máy có `.env` khác thì commit `.env` mới cùng lúc.
- **Không** chạy `gen_env.py` khi dùng snapshot: `.env` phải khớp snapshot.
- Trong `.env` được đổi cổng (`*_HOST_PORT`), version image, `COMPOSE_PROJECT_NAME`. **Không** đổi mật khẩu, key, `KAFKA_CLUSTER_ID`, `POLARIS_*`: lệnh nhập so khớp đúng các giá trị này và từ chối nếu khác.
- Lệnh nhập kiểm tra checksum. Nó **từ chối ghi đè** nếu volume đã có dữ liệu, nên không thể vô tình xoá dữ liệu đang có.
- Nếu đã lỡ chạy `up` trước khi nhập, máy đã có volume (chứa dữ liệu rỗng hoặc dữ liệu cũ). `docker compose down -v` xoá dữ liệu **của chính máy đó**. Chắc chắn trên máy không có gì cần giữ, rồi làm lại từ bước lấy `.env`.
- Kiểm tra: `docker compose --profile test run --rm e2e`. Đã thử ngày 04/12/2026 trên một bản clone sạch: 38/38 test đạt.

## 3. Sau khi nhập
- Bronze, catalog, lịch sử DAG giống máy nguồn tại thời điểm xuất. DAG `bronze_bootstrap` thấy đủ dữ liệu nên không nạp lại.
- Các DAG có lịch (WHO, World Bank, UNICEF hằng tháng; streaming 15 phút) tiếp tục chạy như bình thường.
- Silver/Gold do từng người tạo trên máy mình. Muốn mọi người có cùng kết quả thì commit model dbt/job vào Git rồi chạy lại (`transform/README.md`).
