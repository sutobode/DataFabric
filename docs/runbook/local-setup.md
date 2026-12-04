# Runbook — Cài đặt lakehouse trên máy cá nhân (từ con số 0)

Đối tượng đọc: thành viên mới, chưa cần biết gì về dự án. Làm xong tài liệu này, máy bạn có:
- lakehouse chạy đầy đủ;
- dữ liệu **Bronze** sẵn sàng để làm tiếp Silver, Gold, model, BI.

Mọi thứ chạy trong container Docker trên máy bạn, không dùng cloud. "S3" trong tài liệu chỉ là giao thức nội bộ của SeaweedFS.

Đã kiểm chứng ngày 04/12/2026 trên Windows 11 (Docker Desktop 29.6, Compose 5.1, x86_64): cả hai cách dưới đây đều dựng được từ một bản clone sạch, test e2e đạt 38/38 (cách 1 thử lại sau mọi thay đổi gần nhất: unit 63/63, e2e 38/38). macOS/Linux dùng cùng lệnh nhưng **chưa được thử**, nhất là máy chip ARM (Apple Silicon).

## 0. Chọn cách cài
| | **Cách 1: Nhập snapshot (khuyên dùng)** | **Cách 2: Nạp từ đầu** |
|---|---|---|
| Khi nào | Nhóm đã có file `datafabric-snapshot-*.tar`, nhận từ người giữ dữ liệu | Không có snapshot |
| Thời gian có Bronze | ≈ 25 phút (build image 10–15 phút + nhập 7 phút) | Stack chạy sau ≈ 15 phút; NCHS tự nạp thêm ≈ 6–7 giờ |
| Cần Internet | Docker Hub, PyPI (lần build đầu) | Thêm các nguồn dữ liệu (mục 1) |
| Làm theo | Mục 1 → 2 → **3A** → 4 | Mục 1 → 2 → **3B** → 4 |

## 1. Chuẩn bị máy

**Phần cứng:**
- RAM ≥ 16 GB. Docker Desktop mặc định cấp khoảng một nửa RAM máy; stack cần trần ≈ 10 GB, dùng thực tế ≈ 6–7,5 GB.
- Đĩa trống **≥ 40 GB** (image + build cache ≈ 32 GB, dữ liệu ≈ 4 GB, tạm ≈ 5 GB). Cách 1 cần thêm 3,6 GB cho file snapshot.
- CPU 4 nhân trở lên.

**Phần mềm:**
1. **Docker Desktop** (Windows/macOS) hoặc Docker Engine + Compose v2 (Linux).
   - Windows: bật WSL2 khi cài (mặc định).
   - Mở Docker Desktop và **để nó chạy** trong suốt quá trình.
   - Kiểm tra Settings → Resources → Memory ≥ 12 GB.
2. **Git.**
3. Không cần Python hay công cụ nào khác: mọi lệnh phụ đều chạy bằng Docker.

**Kiểm tra** (mở PowerShell, Terminal hoặc Git Bash):
```bash
docker version            # có cả phần "Server" (Docker đang chạy)
docker compose version    # v2 trở lên
git --version
```

**Mạng** (cách 2): máy cần ra được `ftp.cdc.gov`, `ghoapi.azureedge.net`, `sdmx.data.unicef.org`, `api.worldbank.org`, `physionet.org` (chuyển hướng sang `physionet-open.s3.amazonaws.com`).

## 2. Lấy code
```bash
git clone https://github.com/sutobode/DataFabric.git
cd DataFabric
```
**Mọi lệnh sau chạy trong thư mục `DataFabric`** (thư mục gốc repo).

## 3A. Cách 1: nhập snapshot
1. Tạo thư mục `backups` trong repo, chép **cả hai** file vào: `datafabric-snapshot-<ngày>.tar` và `.tar.sha256`.
2. *(Tuỳ chọn)* Repo đã có sẵn `.env` khớp snapshot hiện hành (ADR 0011), nên **bỏ qua bước này** nếu bạn dùng snapshot `datafabric-snapshot-20261204T033805Z.tar`. Chỉ cần khi nhận snapshot mới hơn mà chưa có `.env` tương ứng trong repo: lấy `.env` đi kèm snapshot. Thay `<file>` bằng tên file thật, ví dụ `datafabric-snapshot-20261204T033805Z.tar`:
   ```bash
   docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim tar -xf backups/<file> .env
   ```
3. Nhập dữ liệu (≈ 7 phút; lệnh kiểm checksum trước):
   ```bash
   docker compose --profile snapshot run --rm snapshot-import <file>
   ```
   Kết thúc bằng dòng `done. Start the stack: docker compose up -d`.
4. Dựng stack (lần đầu build 2 image, 10–15 phút):
   ```bash
   docker compose up -d
   ```

Lưu ý:
- **Không** chạy `gen_env.py` ở cách này: `.env` phải khớp snapshot (file trong repo hoặc file lấy từ snapshot).
- Đổi cổng (`*_HOST_PORT`) hoặc `COMPOSE_PROJECT_NAME` trong `.env` thì được. Mật khẩu và key thì **không** đổi được.
- Chi tiết, xuất snapshot mới: `snapshot.md`.

## 3B. Cách 2: nạp từ đầu
1. Tạo `.env` với secret ngẫu nhiên. File đã có thì lệnh không ghi đè. Chọn dòng theo terminal bạn dùng:

   | Terminal | Lệnh |
   |---|---|
   | PowerShell (Windows) / macOS | `docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim python infra/scripts/gen_env.py` |
   | Git Bash (Windows) | `MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/w" -w /w python:3.11-slim python infra/scripts/gen_env.py` |
   | Linux | `docker run --rm -u "$(id -u):$(id -g)" -v "${PWD}:/w" -w /w python:3.11-slim python infra/scripts/gen_env.py` |

   Repo đã có sẵn `.env` (ADR 0011), nên kết quả thường là dòng `/w/.env already exists - left unchanged`: dùng luôn file đó, không cần làm gì thêm. Bước này chỉ tạo file mới khi `.env` bị xoá.
2. Dựng stack và tự nạp Bronze:
   ```bash
   docker compose up -d
   ```
3. Sau `up`, mọi thứ tự chạy:

   | Thời điểm | Việc | Bởi |
   |---|---|---|
   | ≈ 3 phút sau khi build | Bucket, catalog `lakehouse`, namespace `bronze`/`silver`/`gold`, pool, topic Kafka | Các service `*-init` |
   | + 5–10 phút | WHO, World Bank, UNICEF, PhysioNet TPEHG; streaming tín hiệu | DAG có lịch tự chạy; `signal-replayer` |
   | + 6–7 giờ (chạy nền) | NCHS Natality 2020–2025 (từng năm) + NCHS Linked, chạy lần lượt | DAG `bronze_bootstrap` |

   - Theo dõi trên Airflow http://127.0.0.1:8088 (Grid view). Có thể tắt máy giữa chừng: lần `docker compose up -d` sau, Airflow chạy tiếp.
   - Nếu một lượt nạp lỗi (ví dụ mất mạng), chạy lại lệnh dưới. Nó chỉ nạp phần còn thiếu:
     ```bash
     docker compose exec airflow airflow dags trigger bronze_bootstrap
     ```

**Không sửa** mật khẩu/key trong `.env` sau khi đã `up`, vì chúng đã ghi vào dữ liệu.

## 4. Kiểm tra cài đặt thành công
**Bước 1: trạng thái service** (`docker compose ps -a`):
- 9 service `Up … (healthy)`: `seaweedfs`, `postgres`, `polaris`, `spark`, `trino`, `airflow`, `kafka`, `kafka-ui`, `signal-replayer`.
- 5 service `Exited (0)`: `storage-init`, `polaris-bootstrap`, `polaris-init`, `airflow-init`, `kafka-init`.
- Lần đầu có thể mất 2–3 phút mới `healthy` hết.

**Bước 2: dữ liệu Bronze** (cách 1: ngay; cách 2: sau khi NCHS nạp xong):
```bash
docker compose exec trino trino --execute "SELECT count(*) FROM lakehouse.bronze.nchs__natality_us"
```
Kết quả mong đợi: `"21829290"` (tổng 6 năm 2020–2025).

**Bước 3: kiểm thử đầy đủ** (≈ 2 phút):
```bash
docker compose --profile test run --rm e2e
```
Kết quả mong đợi: `38 passed`. Test đối chiếu số dòng mọi bảng Bronze với tài liệu nguồn, DQ, streaming, dbt, quyền Silver/Gold.

**Bước 4: công cụ làm tiếp có sẵn:**
```bash
docker compose exec airflow dbt debug      # "All checks passed!"
```

## 5. Địa chỉ truy cập
Mọi cổng chỉ mở cho chính máy bạn (`127.0.0.1`). MVP chưa có đăng nhập.

| Dịch vụ | Địa chỉ | Dùng để |
|---|---|---|
| Airflow | http://127.0.0.1:8088 | Lịch nạp, log, trigger DAG |
| Trino | `127.0.0.1:8080`, catalog `lakehouse`, user bất kỳ, không mật khẩu. Web UI: http://127.0.0.1:8080/ui/ (gõ username bất kỳ) | Truy vấn SQL (DBeaver, Python, công cụ BI). CLI: `docker compose exec trino trino` |
| Spark Connect / Spark UI | `sc://localhost:15002` · http://127.0.0.1:4040 | PySpark (`pyspark-client==4.1.4`) |
| kafka-ui | http://127.0.0.1:8089 | Xem message streaming |
| SeaweedFS | `docker compose exec seaweedfs weed shell` | Xem file gốc |
| Polaris (Iceberg REST) | http://127.0.0.1:8181 | Catalog (ít khi cần dùng trực tiếp) |

Hướng dẫn truy vấn chi tiết: `data-access.md`.

## 6. Dùng hằng ngày
```bash
docker compose up -d                           # bật (sau khi khởi động lại máy, mở Docker Desktop trước)
docker compose down                            # tắt, GIỮ dữ liệu
docker compose stop kafka-ui signal-replayer   # nhường ≈ 0,5 GB RAM khi máy chậm
docker stats --no-stream                       # xem RAM/CPU từng container
```
- **Cập nhật code mới:** `git pull` rồi `docker compose up -d --build`. `--build` chỉ build lại khi Dockerfile đổi; dữ liệu giữ nguyên.
- ⚠️ `docker compose down -v` và `docker volume prune` **xoá sạch dữ liệu**. Chỉ dùng khi chắc chắn, ví dụ để nhập snapshot mới (`snapshot.md`).
- Mỗi lần stack khởi động, `signal-replayer` phát lại tín hiệu demo với `session` mới. Đây là hành vi bình thường; Silver khử trùng theo `session`.

## 7. Xử lý sự cố khi cài
| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| `Cannot connect to the Docker daemon` / `error during connect` | Docker Desktop chưa chạy | Mở Docker Desktop, chờ "Engine running" |
| `required variable … is missing a value` | Đang đứng sai thư mục, hoặc `.env` bị xoá/sửa | `cd` về thư mục gốc repo; khôi phục `.env` của repo: `git checkout -- .env` |
| `Bind for 127.0.0.1:8080 failed: port is already allocated` | Cổng đã có chương trình khác dùng | Đổi cổng trong `.env` (`TRINO_HOST_PORT`, `AIRFLOW_HOST_PORT`, `KAFKA_UI_HOST_PORT`, `S3_HOST_PORT`, `POLARIS_HOST_PORT`, `SPARK_CONNECT_HOST_PORT`, `SPARK_UI_HOST_PORT`), rồi `docker compose up -d` |
| Build image lỗi mạng (`pip`, `apt`, `TLS`, `timeout`) | Mạng chập chờn hoặc proxy | Chạy lại `docker compose up -d`: các bước đã build được giữ trong cache |
| Một service không lên `healthy` | Thiếu RAM hoặc service phụ thuộc chưa sẵn sàng | `docker compose logs <service> --tail 50`; chạy lại `docker compose up -d`; kiểm tra RAM của Docker Desktop ≥ 12 GB |
| `*-init` `Exited (1)` | Service phụ thuộc chưa sẵn sàng | `docker compose logs <service>`, rồi `docker compose up -d`. Script khởi tạo chạy lại không gây lỗi |
| Container bị kill (`Exited (137)`) | Hết RAM | Tăng Memory trong Docker Desktop; `docker compose stop kafka-ui signal-replayer` |
| `no space left on device` | Hết đĩa | `docker builder prune` (xoá build cache, an toàn); xem `resources.md` mục 4 |
| Nhập snapshot: `checksum mismatch` | File chép bị lỗi hoặc thiếu | Chép lại file `.tar` |
| Nhập snapshot: `volume … is not empty` | Đã `up` trước khi nhập, nên đã có dữ liệu trên máy | Nếu trên máy chưa có gì cần giữ: `docker compose down -v`, rồi làm lại từ 3A.3 |
| Nhập snapshot: `.env secrets differ from the snapshot's` | `.env` không khớp snapshot (đã sửa mật khẩu/key, hoặc snapshot mới hơn repo) | `git checkout -- .env`; nếu vẫn lỗi, lấy `.env` từ snapshot (3A.2) |
| Bronze thiếu bảng hoặc năm sau 7 giờ (cách 2) | Một lượt nạp lỗi | Airflow → DAG đỏ → xem log; sửa nguyên nhân (thường là mạng), rồi trigger `bronze_bootstrap` |

Lỗi khi vận hành (nạp lại, DQ, streaming): `operations.md` mục 6.

## 8. Làm tiếp
Cài xong là bước 2 trong lộ trình 7 bước. Tiếp theo:
1. `docs/architecture.md` mục 1–6: lakehouse hoạt động ra sao.
2. `docs/compliance.md`: điều khoản dữ liệu.
3. **`docs/team-guide.md`**: chuẩn làm việc và hướng dẫn theo vai trò (Silver, Gold, Model, Visualization).
4. `docs/handoff.md` mục 3–5, `docs/bronze-catalog.md`, `docs/sources/*.md`: dữ liệu Bronze.
5. `transform/README.md`, `data-access.md`: công cụ.

Mục lục toàn bộ tài liệu: `docs/README.md`.
