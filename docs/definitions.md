# Định nghĩa nghiệp vụ: PTB, LBW, SGA

Dùng thống nhất cho Silver/Gold. Khi một nguồn dùng định nghĩa khác, ghi rõ ở tài liệu nguồn (`docs/sources/<nguồn>.md` mục 6) và trong cột `quality_flags`/`ga_method`/`bw_method`, **không gộp** chỉ số đo theo phương pháp khác nhau mà không ghi chú.

## 1. Sinh non (PTB, preterm birth)
Sinh sống ở tuổi thai **< 37 tuần hoàn thành**.

| Phân nhóm | Tuổi thai |
|---|---|
| Cực non (extremely preterm) | < 28 tuần |
| Rất non (very preterm) | 28–31 tuần |
| Non trung bình (moderate preterm) | 32–33 tuần |
| Non muộn (late preterm) | 34–36 tuần |

**Phương pháp xác định tuổi thai** (`ga_method`):
- `obstetric_estimate`: ước tính sản khoa, ví dụ NCHS `OEGest_Comb`.
- `lmp`: tính từ kỳ kinh cuối, ví dụ NCHS `COMBGEST`.
- `unknown`: không rõ phương pháp, ví dụ TPEHG.

Hai cách đo này cho tỷ lệ khác nhau, nên **không trộn**.

**Mẫu số tỷ lệ PTB:** ca sinh sống có tuổi thai đã biết. Loại các ca "không rõ": NCHS `OEGest_R3 = '3'` hoặc `OEGest_Comb = '99'`.

## 2. Nhẹ cân khi sinh (LBW, low birth weight)
Cân nặng khi sinh **< 2500 g**.

| Phân nhóm | Cân nặng |
|---|---|
| LBW | < 2500 g |
| Rất nhẹ cân (VLBW) | < 1500 g |
| Cực nhẹ cân (ELBW) | < 1000 g |

**Phương pháp đo** (`bw_method`):
- `measured`: cân tại cơ sở y tế, ví dụ NCHS `DBWT`.
- `card`: lấy từ thẻ sức khoẻ.
- `recall`: mẹ nhớ lại, gặp ở khảo sát DHS/MICS.
- `unknown`.

Chỉ số LBW quốc gia của UNICEF/WHO là **ước tính mô hình** đã hiệu chỉnh thiếu cân, không phải tỷ lệ thô.

**Mẫu số tỷ lệ LBW:** ca sinh sống có cân nặng đã biết. Loại `DBWT = '9999'`.

## 3. Nhỏ so với tuổi thai (SGA, small for gestational age)
Cân nặng khi sinh **< bách phân vị 10** theo chuẩn **INTERGROWTH-21st** cho cùng tuổi thai và giới tính.
- Chỉ áp dụng cho tuổi thai **24–42 tuần**; ngoài khoảng này gán `NULL`, không gán `false`.
- Bảng chuẩn INTERGROWTH-21st chưa được nạp. Khi cần, nạp làm `silver.ref__intergrowth21_birthweight`, ghi nguồn và license của bảng chuẩn.

## 4. Tử vong sơ sinh (NCHS Linked)
- **Infant death:** tử vong < 1 tuổi (`AGEDX` < 365 ngày). Neonatal < 28 ngày; post-neonatal 28–364 ngày.
- **Tỷ suất tử vong sơ sinh (‰):**
  - **Period:** tổng trọng số `RECWT` của ca tử vong trong năm, chia số ca sinh trong năm. Trọng số bù cho các ca tử vong không liên kết được.
  - **Cohort:** ca tử vong của trẻ sinh trong năm cohort, liên kết qua `CO_SEQNUM` + `CO_YOD`, **không** dùng `RECWT`.
  - Chi tiết: `docs/sources/nchs_linked.md`.
