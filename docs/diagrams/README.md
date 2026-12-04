# docs/diagrams/: mã nguồn sơ đồ

Ảnh trong `docs/images/` được xuất từ các file Mermaid ở đây. GitHub thu nhỏ sơ đồ Mermaid rộng tới mức khó đọc, nên README nhúng ảnh PNG; sửa sơ đồ thì sửa file `.mmd` rồi xuất lại ảnh.

| File | Ảnh | Dùng ở |
|---|---|---|
| `architecture.mmd` | `docs/images/architecture.png` | README "Thành phần", `docs/architecture.md` mục 1 |
| `data-flow.mmd` | `docs/images/data-flow.png` | README "Luồng dữ liệu và các tầng" |

Xuất lại ảnh (chạy từ thư mục gốc repo; image `minlag/mermaid-cli`, MIT):

| Terminal | Lệnh (thay `architecture` bằng tên sơ đồ) |
|---|---|
| PowerShell | `docker run --rm -u 0 -v "${PWD}/docs:/data" minlag/mermaid-cli -i /data/diagrams/architecture.mmd -o /data/images/architecture.png -s 2 -b white` |
| Git Bash | `MSYS_NO_PATHCONV=1 docker run --rm -u 0 -v "$(pwd -W)/docs:/data" minlag/mermaid-cli -i /data/diagrams/architecture.mmd -o /data/images/architecture.png -s 2 -b white` |
| Linux / macOS | `docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/docs:/data" minlag/mermaid-cli -i /data/diagrams/architecture.mmd -o /data/images/architecture.png -s 2 -b white` |
