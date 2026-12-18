# M6 — Visualization & Storytelling trên Gold Release R2

Người thực hiện: Member 6. Đầu vào: gói `gold_release_030_r2_handoff_02` (26 CSV aggregate) theo
`docs/gold/handoff/member6-visualization.md`; quyết định hiển thị của M4: `docs/analytics/m4-decisions.md`
(D-01…D-16) và `m4-display-spec-m6.json`. Trạng thái: **chỉ dùng nội bộ**, `public_serving_approved = false`.
Kịch bản demo: `m6-storytelling.md` (khung lập luận) và `m6-presentation-script.md` (lời nói + thao tác).
Mạch kể: **từ hậu quả đến hành động** (tử vong sơ sinh → nguồn gốc → nhóm nguy cơ → thấy sớm được không → tin cậy → làm gì).

## 1. Phạm vi và nguyên tắc chọn dữ liệu
- Chỉ đọc file aggregate của gói; **không** đọc microdata `stat_birth_analysis` hay tín hiệu thô. Kết quả của M5 (`notebooks/ml/results/*.csv`, đã tổng hợp và che ô < 10) được đưa vào qua `m5_serving.py` (dashboard 6).
- File trong `restricted-small-cell-review/` chỉ là **đầu vào** của tầng serving; mọi che ô nhỏ (D-08) làm ở serving,
  không làm bằng frontend. Dashboard chỉ đọc bảng serving.
- `methodology-review/` (tỷ suất tử vong): dùng theo D-14 (tỷ suất **giai đoạn**, ‰, US_PERIOD), có chú thích phương pháp.
- Không dùng dashboard R1 cũ: dataset/chart trỏ schema R2 (`gold_viz_2021_2024_r2`).

## 2. Kiến trúc
```
gold_release_030_r2_handoff_02 (CSV, SHA256SUMS, manifest)
  → transform/viz/m6_serving.py   (kiểm gói + phạm vi M4, tính, che ô nhỏ, 21 nhóm kiểm tra S-xx)
  → backups/m6-serving-r2/*.csv + serving_manifest.json   (20 bảng, sha256, snapshot nguồn)
  → transform/viz/load_trino.py   → Iceberg v2 lakehouse.gold_viz_2021_2024_r2 (Trino)
  → Superset 6.1.0 (infra/config/superset/provision.py): 20 dataset, 7 dashboard, 47 biểu đồ
```
16 bảng serving: `viz_kpi_annual/monthly/trend_change`, `viz_birth_weight` (LBW/VLBW/ELBW), `viz_maternal_age/education/
education_code`, `viz_factor_comparison` (21 yếu tố, D-12/D-13), `viz_factor_ranking`, `viz_crosstab_age`,
`viz_infant_mortality`, `viz_infant_deaths`, `viz_country_trend` (90.587 dòng, 12 chuỗi), `viz_country_coverage`,
`viz_data_quality`, `viz_tpehg_coverage`.
4 bảng M5 (kết quả thống kê, `--m5-results notebooks/ml/results`): `viz_m5_year_trend` (tỷ lệ theo năm, đơn/đa thai), `viz_m5_effects` (OR của tuổi, học vấn, xu hướng), `viz_m5_age_shape` (tỷ lệ theo tuổi: quan sát, tuyến tính, bậc hai), `viz_m5_model_metrics` (AUC, AP, calibration).

Chạy lại (từ thư mục gốc, Docker chạy; Trino chỉ có heap 1 GB nên nạp theo lô nhỏ, bảng quốc gia mất ~25 phút):
```bash
python -m transform.viz.m6_serving --package <gold_release_030_r2_handoff_02> --out backups/m6-serving-r2
docker compose up -d trino
python -m transform.viz.load_trino --serving backups/m6-serving-r2          # --tables <t...> để nạp riêng
docker compose --profile bi up -d superset && docker compose --profile bi run --rm superset-init
SUPERSET_ADMIN_PASSWORD=... python infra/config/superset/smoke_charts.py     # mọi biểu đồ phải trả dữ liệu
```
Superset: http://127.0.0.1:8090 (user `admin`, mật khẩu `SUPERSET_ADMIN_PASSWORD` trong `.env`).

## 3. Persona → câu hỏi → dashboard
| Dashboard (slug) | Persona | Câu hỏi | Biểu đồ | Tương tác |
|---|---|---|---|---|
| 0 · Bắt đầu (`m6-0-start`) | Mọi người | Mở trang nào? Quy tắc đọc? | Bảng điều hướng, quy tắc hiển thị | liên kết tới 6 trang |
| 1 · Tổng quan (`m6-1-overview`) | Quản lý chương trình | PTB/LBW/VLBW/ELBW, theo năm/tháng | 5 ô KPI, 4 đường, 1 bảng KPI, 1 bảng thay đổi D-09, khối insight | tooltip, bảng tìm kiếm |
| 2 · Yếu tố (`m6-2-factors`) | Chuyên viên y tế công cộng | Nhóm nào nguy cơ cao hơn, gánh nặng ở đâu | 2 xếp hạng (top RR, top số ca vượt), cột tỷ lệ, chấm RR (log), RR theo năm, RR theo nhóm tuổi, bảng chi tiết | lọc **Năm**, **Yếu tố** (21 yếu tố) |
| 3 · Tử vong sơ sinh (`m6-3-infant`) | Quản lý chương trình | Mức, tuổi tử vong, ở trẻ sinh non/nhẹ cân | 3 ô KPI, 3 cột, 2 bảng, khối insight | — |
| 4 · Quốc tế (`m6-4-country`) | Chuyên viên y tế công cộng | Việt Nam/Mỹ so với thế giới | đường 3 vùng, bảng năm mới nhất + hạng, top 20 quốc gia, độ phủ | lọc **Chuỗi số liệu** (12 chuỗi) |
| 5 · Chất lượng (`m6-5-quality`) | Chuyên viên chất lượng dữ liệu | Thiếu/imputed, MNAR, TPEHG | 3 ô KPI, đường % thiếu, bảng MNAR, pivot độ đầy đủ, lịch sử Silver | — |
| 6 · Mô hình thống kê (`m6-6-model`) | Nhà phân tích thống kê | Tuổi, học vấn, đa thai liên quan thế nào đến sinh non/nhẹ cân; mô hình dự báo được đến đâu | 3 ô KPI, đường theo năm (đơn/đa thai), 2 đường tuổi (chữ U), cột AUC (trục 0–1), chấm OR học vấn (log), bảng OR, khối insight | — |

Luồng khám phá: Hub → dashboard theo vai trò → lọc → bảng chi tiết (số chính xác) → khối "Insight → Khuyến nghị".

### Thứ tự dashboard theo mạch kể
Khi trình bày, đi theo mạch **hậu quả → nguồn gốc → nhóm nguy cơ → thấy sớm → tin cậy**, không theo số thứ tự trang:
3 (tử vong sơ sinh) → 1 (tổng quan) → 2 (yếu tố) → 6 (mô hình thống kê: chữ U, đa thai, AUC) → 5 (chất lượng) → slide
hành động; dashboard 4 (quốc tế) là phụ lục bối cảnh. Mỗi dashboard vẫn đứng độc lập cho người dùng tự khám phá (trang 0 là
bảng điều hướng theo persona).

## 4. Visual encoding (bài giảng 7, 8, 11, 12, 17)
- **Proportional ink:** cột (tỷ lệ, số ca, ‰) luôn bắt đầu từ 0; RR là tỷ số nên vẽ bằng **chấm/đường trên thang log**, 1 = tham chiếu.
  Xếp hạng nhóm nguy cơ dùng "cao hơn tham chiếu (%)" = (RR−1)×100 để cột có gốc 0 hợp lệ.
- **Vị trí/độ dài** cho đại lượng; **màu** chỉ để phân loại và nhất quán (xanh PTB, cam LBW, lục VLBW, đỏ ELBW/Việt Nam, xám toàn cầu). Không biểu đồ tròn, không 3D.
- **Tiêu đề nêu kết luận**; mã hoá dư (nhãn + tooltip + bảng); top-N để tránh quá tải (15/12/20 nhóm).
- **Ba trạng thái "không có số" tách biệt:** `< 10` (che), `0 ca` (structural zero), trống (không có mẫu số); khối "Thiếu thông tin" không xếp hạng, không RR.

## 5. Kiểm thử độ chính xác hiển thị
Tầng serving (chạy mỗi lần build; mọi check phải đạt mới ghi `checks_passed`): **0 lỗi** trên gói thật.
| Nhóm | Nội dung |
|---|---|
| S-01 | PTB/LBW cohort chính 2021–2024 khớp CDC/NCHS ±0,02 điểm % (8/8) |
| S-02, S-08, S-09c | Σ 12 tháng = năm; Σ nhóm yếu tố = tổng cohort-năm (mọi yếu tố); Σ tháng VLBW/ELBW = năm |
| S-03…S-06 | không ô hiển thị nào còn count 1–9; structural zero hiện "0 ca"; ô che không lộ số; `is_safe_for_public_serving = FALSE` |
| S-07 | khối "Thiếu thông tin" không có RR/RD |
| S-09, S-09b | ELBW ≤ VLBW ≤ LBW; LBW năm = KPI năm |
| S-10 | nhãn học vấn = `dim_mother_education` |
| S-12 | Σ thành phần tử vong = tổng (RECWT); tỷ suất = 1.000 × tử số/ca sinh; chỉ US_PERIOD |
| S-13 | `viz_country_trend` = nguồn (90.587 dòng, giá trị không đổi); WHO và UNICEF LBW là hai chuỗi; WDI không tự gán đơn vị |
| S-14, S-15 | TPEHG 3/300 và 0,9923%; cross-tab che đúng |
| S-16, S-17 | M5: CI chứa tỷ lệ; **tỷ lệ theo năm của M5 khớp KPI của M4 ±0,01 điểm %** (tính độc lập từ microdata và từ mart) |
| S-18…S-21 | M5: ô < 10 không còn số; AUC trong (0,5; 0,7) (không phải công cụ dự báo); v2 ≥ v1; `is_safe_for_public_serving = FALSE` |

Đối chiếu độc lập với báo cáo M4 (khớp hoàn toàn): RR PTB sinh đơn 2024 sản giật 4,34, tiền sử sinh non 3,37, tiểu đường trước
thai kỳ 3,07, không khám thai 2,61; tử vong sơ sinh 5,60‰ (2023) và 5,52‰ (2024), sinh non gấp 16,4 lần, nhẹ cân gấp 21 lần,
52% trong tuần đầu; đa thai 3,1% ca sinh và 18,5% ca sinh non; Việt Nam PTB 8,59% (WHO 2020), LBW 6,31% (UNICEF 2020).

Unit test: `tests/unit/test_m6_serving.py` (định dạng, che ô nhỏ chính/bổ sung, structural zero, VLBW/ELBW, so sánh yếu tố,
cross-tab, tử vong sơ sinh, quốc gia, TPEHG) + `test_m6_load_trino.py` + `test_m4_gold.py`: **28 đạt** (+ `test_m5_serving.py`, `test_ml_member5*.py`: 59 test M4/M5/M6 đạt); ruff đạt.
Smoke test Superset (`smoke_charts.py`): **47/47 biểu đồ trả dữ liệu**, gồm bộ lọc mặc định của dashboard.

Chưa kiểm: hiển thị thật trên trình duyệt (không có công cụ chụp màn hình trong phiên này) — cần người dùng mở 7 dashboard
và xem thứ tự cột của biểu đồ ngang (top-N được lọc theo hạng ở dữ liệu; Superset tự sắp xếp khi vẽ).

## 6. Suppression và quyền riêng tư
Ngưỡng 10 trên số ca sinh, mỗi sự kiện và phần bù; che bổ sung trong tập ô cộng ra tổng; không lộ record key/hash/record_id/tín hiệu thô.
Ở các nhóm hiển thị M4 đã chốt (tuổi, học vấn, quý khám thai, BMI/tăng cân…) và bảng năm/tháng: **0 ô cần che** (đúng như M4 D-08);
ô nguồn nhỏ (188 + 28 ô yếu tố, 409 ô cross-tab, 156 + 6 ô profile tử vong) chỉ nằm ở mức chi tiết nguồn không đưa lên dashboard
(profile tử vong và cause `UCODR130` không được phục vụ). 16 quan sát DQ có số đếm < 10 được che.

## 7. Gate trước khi phục vụ công khai (chưa đạt)
1. M4 đã ký D-01…D-16 (16/12/2026). 2. Suppression do M6 hiện thực và kiểm (S-03…S-06, S-15), **chờ M4/M6 ký kiểm differencing/tải xuống**.
3. Serving artifact mới từ gói đóng băng (không sửa gói). 4. Kiểm số dòng/schema/checksum độc lập: đạt ở mức serving.
5. Manifest approval thật (người/ngày/phạm vi): **chưa**. 6. Authorization publication: **chưa** (`public_serving_approved = false`).

## 8. Giới hạn đã biết
- Chỉ 2021–2024; tử vong sơ sinh 2 năm; chỉ số quốc tế là ước tính mô hình, kết thúc 2020 (WHO/UNICEF) hoặc 2023–2024 (WB).
- `viz_country_trend.display_value` của chuỗi "số ca sinh non" hiện hai chữ số thập phân (",00"); không ảnh hưởng giá trị.
- Nạp bảng quốc gia vào Trino chậm (INSERT lô nhỏ vì heap 1 GB); nếu cần nhanh, dùng Spark Connect khi stack đầy đủ chạy.
- Dữ liệu cục bộ đã giải nén ở `data/gold-r2/` và serving ở `backups/` (Git-ignore).
