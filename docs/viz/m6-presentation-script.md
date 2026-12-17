# M6 — Kịch bản thuyết trình: "Sinh non: bao nhiêu, vì ai, nguy hiểm thế nào, làm gì"

## Mục tiêu

**Người nghe:** hội đồng / nhóm, đóng vai *quản lý chương trình sức khỏe bà mẹ – trẻ em*.

**Quyết định cần họ đồng ý:**
> *Đưa nguồn lực vào các nhóm nguy cơ xác định được và vào chuẩn bị chăm sóc sơ sinh,
> thay vì chỉ theo dõi tỷ lệ sinh non toàn quốc.*

**Mạch kể (mỗi phần trả lời một câu hỏi, câu trả lời mở ra câu hỏi tiếp):**

```
1. TOÀN CẢNH            2. YẾU TỐ NGUY CƠ         3. VÌ SAO NGUY HIỂM        4. PHÒNG TRÁNH & GIẢM THIỂU
Bao nhiêu? Có đổi      Ai có nguy cơ cao?        Sinh non dẫn tới gì?       Làm gì với nhóm đó?
không?                 ─────────────────►        ─────────────────►         ─────────────────►
Dashboard 1            Dashboard 2               Dashboard 3                Slide đề xuất + Dashboard 2, 5
"Đi ngang → không      "Nguy cơ tập trung        "Tử vong gấp 16 lần,       "Mỗi nhóm có biện pháp
 biết làm gì"           ở nhóm xác định được"     52% trong tuần đầu"        tương ứng; hai tầng"
```

Thời lượng ~9 phút. Dashboard 4 (quốc tế) là phụ lục.

**Quy tắc trung thực cho cả bài:** dữ liệu của em là **mô tả, chưa hiệu chỉnh, không nhân quả**, và **không
chứa thông tin về can thiệp**. Phần 1–3 là *bằng chứng từ dữ liệu*; phần 4 là *khuyến cáo y khoa bên ngoài
dữ liệu*, dùng dữ liệu để chọn nhóm cần nhắm tới.

Chuẩn bị: `docker compose --profile bi ps` → 5 service healthy; mở sẵn tab
`http://127.0.0.1:8090/superset/dashboard/m6-<0..5>-…/`, đăng nhập, bấm full-screen để tải trước.

---

## Mở đầu (0:00 – 0:45) — `m6-0-start`

> "Mỗi năm có hơn 3,6 triệu ca sinh tại Mỹ, và khoảng 1 trong 10 em bé sinh non — trước 37 tuần.
> Câu chuyện hôm nay đi theo bốn bước: **sinh non nhiều đến đâu, ai có nguy cơ cao, vì sao nguy hiểm,
> và chúng ta có thể làm gì.** Dữ liệu là hơn 14,7 triệu ca sinh 2021–2024 của CDC, cùng số liệu tử vong
> sơ sinh và chỉ số quốc tế. Thuật ngữ em dùng: *sinh non* là trước 37 tuần; *nhẹ cân* là dưới 2.500 gram."

---

## 1. Toàn cảnh: bao nhiêu, có đổi không? (0:45 – 2:00) — `m6-1-overview`

**Thao tác:** ô KPI + đường xu hướng PTB / LBW / VLBW; sau đó biểu đồ đa thai.

> "Năm 2021 sinh non là 10,48%, năm 2024 là 10,40%. Nhẹ cân vẫn 8,52%. Nghĩa là **đi ngang**, thay đổi chưa
> tới 0,1 điểm phần trăm. Chỉ rất nhẹ cân, dưới 1.500 gram, giảm khoảng 4%.
>
> Ngoài ra có một điều đáng chú ý: **đa thai chỉ chiếm khoảng 3% số ca sinh nhưng chiếm 18,5% số ca sinh non.**
> Bỏ đa thai ra, tỷ lệ sinh non còn 8,75%.
>
> Vậy nếu chỉ nhìn con số toàn quốc, ta thấy 'không có gì đổi' — nhưng con số đó cho biết *bao nhiêu*,
> không cho biết *ai*."

**Câu chuyển:** "Vậy ai là những người có nguy cơ cao hơn?"

---

## 2. Yếu tố nguy cơ: ai có nguy cơ cao? (2:00 – 4:15) — `m6-2-factors`

**Thao tác:** bộ lọc mặc định (2024, sinh đơn); biểu đồ chấm RR.

> "Em so sánh bằng **tỷ số nguy cơ, RR**: nhóm này có nguy cơ sinh non cao gấp mấy lần nhóm tham chiếu;
> 1 là không khác biệt. Bốn nhóm cao nhất:
> **sản giật 4,34 lần; tiền sử sinh non 3,37; tiểu đường trước thai kỳ 3,07; không khám thai 2,61.**"

**Thao tác:** đổi bộ lọc sang 'Hút thuốc'; biểu đồ chéo theo nhóm tuổi.

> "Có phải chỉ do mẹ lớn tuổi? Em chia theo nhóm tuổi: ở **mọi nhóm tuổi**, hút thuốc, tiền sử sinh non và
> tiểu đường đều đi kèm sinh non cao hơn."

**Thao tác:** hai biểu đồ đầu trang (tỷ lệ và số ca theo tuổi mẹ).

> "Một lưu ý khi ưu tiên: **tỷ lệ cao không có nghĩa là nhiều ca.** Tỷ lệ cao nhất ở mẹ từ 40 tuổi, nhưng
> số ca nhiều nhất ở nhóm 30–34 tuổi, chiếm 29%.
> Và đây là số liệu mô tả: em nói các yếu tố này **đi kèm** sinh non, không nói chúng **gây ra** sinh non."

**Câu chuyển:** "Sinh non có đáng để ta đầu tư vào những nhóm này không? Hậu quả là gì?"

---

## 3. Vì sao sinh non nguy hiểm? (4:15 – 5:30) — `m6-3-infant`

**Thao tác:** KPI tỷ suất; biểu đồ theo tuổi tử vong; biểu đồ theo tuổi thai và cân nặng.

> "Tỷ suất tử vong sơ sinh năm 2024 là 5,52 trên 1.000 ca sinh sống.
> Trẻ **sinh non: 34,48 trên 1.000; đủ tháng: 2,10 — gấp 16,4 lần.** Trẻ **nhẹ cân gấp 21 lần**.
> Và **52% ca tử vong xảy ra ngay trong tuần đầu.**
>
> Hai điều rút ra: sinh non là yếu tố gắn với kết cục nặng nề nhất; và vì phần lớn nguy cơ dồn vào những
> ngày đầu, **chuẩn bị trước và trong lúc sinh quan trọng không kém phòng ngừa**.
> Lưu ý: đây là tỷ suất theo giai đoạn, chỉ có hai năm dữ liệu, nên em không nói xu hướng."

**Câu chuyển:** "Biết nhóm nguy cơ và biết hậu quả rồi — vậy ta làm gì?"

---

## 4. Phòng tránh và giảm thiểu (5:30 – 8:15)

**Thao tác:** chuyển sang slide / bảng dưới đây (có thể quay lại `m6-2-factors` để chỉ từng nhóm).

> "Trước hết, em nói rõ: dashboard của em **không đo hiệu quả can thiệp**. Dữ liệu cho em biết *nhắm vào
> ai*; còn *làm gì* em dựa trên khuyến cáo y khoa của WHO, ACOG và USPSTF. Em chia thành hai tầng."

### Tầng 1 — Phòng tránh: giảm số ca sinh non (nhắm vào nhóm nguy cơ ở phần 2)

| Nhóm trong dữ liệu | Biện pháp thường được khuyến cáo | Ghi chú |
|---|---|---|
| Sản giật (RR 4,34) | Phát hiện sớm tiền sản giật; aspirin liều thấp cho người nguy cơ cao theo chỉ định | Theo hướng dẫn hiện hành; do bác sĩ chỉ định |
| Tiền sử sinh non (RR 3,37) | Theo dõi chuyên khoa; đo chiều dài cổ tử cung; progesterone hoặc khâu cổ tử cung khi có chỉ định | Loại và chỉ định theo hướng dẫn hiện hành |
| Tiểu đường trước thai kỳ (RR 3,07) | Tư vấn trước mang thai, kiểm soát đường huyết trước khi thụ thai | Tác động mạnh nhất là *trước* thai kỳ |
| Không khám thai (RR 2,61) | Tăng khả năng tiếp cận khám thai đầy đủ (WHO khuyến cáo ≥ 8 lần khám) | Xem lưu ý về thiên lệch thời điểm ở dưới |
| Hút thuốc | Hỗ trợ bỏ thuốc lá trong và trước thai kỳ | |
| Đa thai (3% ca sinh, 18,5% ca sinh non) | Hạn chế đa thai do hỗ trợ sinh sản (chuyển một phôi) | Dashboard không phân biệt nguyên nhân đa thai; đây là khuyến cáo ngoài dữ liệu |

### Tầng 2 — Giảm thiểu hậu quả: khi sinh non vẫn xảy ra (nhắm vào 52% tử vong tuần đầu)

> "Không phải ca sinh non nào cũng ngăn được. Khi nguy cơ sinh non đã cao, những việc làm được là:
> **chuyển mẹ đến cơ sở có đơn vị chăm sóc sơ sinh tích cực trước khi sinh; corticosteroid trước sinh để
> trưởng thành phổi thai nhi; magnesi sulfat bảo vệ thần kinh; và chăm sóc da kề da (kangaroo) ngay sau sinh.**
> Vì 52% ca tử vong dồn vào tuần đầu, tầng này có ý nghĩa rất lớn."

### Đề xuất cho người quản lý (7:30 – 8:15)

> "Từ dữ liệu và từ khuyến cáo, em đề xuất ba việc:
> **Một**, lập danh sách ưu tiên theo dõi những thai phụ thuộc các nhóm nguy cơ ở phần 2.
> **Hai**, bảo đảm đường chuyển tuyến và năng lực chăm sóc sơ sinh cho các ca có nguy cơ cao — vì phần lớn
> rủi ro nằm ở tuần đầu.
> **Ba**, báo cáo sinh non kèm sinh đơn, thêm rất nhẹ cân vào KPI phụ, và đặt chỉ số chất lượng dữ liệu
> cạnh KPI chính."

---

## Giới hạn & kết (8:15 – 9:00) — `m6-5-quality`

> "Em xin nêu ba giới hạn. **Một**: số liệu mô tả, chưa hiệu chỉnh, không kết luận nhân quả — ví dụ khám thai
> muộn trông có vẻ ít sinh non hơn chỉ vì những ca sinh sớm không kịp 'khám muộn'.
> **Hai**: chỉ 4 năm; tử vong sơ sinh chỉ 2 năm; tỷ lệ thiếu tuổi thai tăng nhẹ từ 0,085% lên 0,127%.
> **Ba**: bộ dữ liệu chưa được duyệt công khai nên chỉ dùng nội bộ.
> Cảm ơn thầy cô, mời thầy cô đặt câu hỏi."

---

## Phụ lục A — Bối cảnh quốc tế (nếu còn thời gian, chèn sau phần 1) — `m6-4-country`

> "WHO 2020: sinh non Mỹ 9,98%, Việt Nam 8,59%, toàn cầu 9,93%. Chỉ làm bối cảnh, không so trực tiếp với
> NCHS vì là ước tính mô hình, khác nguồn và năm."

## Phụ lục B — Chú giải

| Viết tắt | Nói thế nào |
|---|---|
| PTB | Sinh non, trước 37 tuần |
| LBW / VLBW | Nhẹ cân / rất nhẹ cân: dưới 2.500 / 1.500 gram |
| RR | Tỷ số nguy cơ; 1 là không khác biệt |
| ‰ | Trên 1.000 ca sinh sống |

## Phụ lục C — Câu hỏi dễ gặp

1. **Dữ liệu có chứng minh biện pháp phòng tránh hiệu quả không?** Không. Dữ liệu chỉ cho biết nhóm nào
   nguy cơ cao; biện pháp lấy từ khuyến cáo y khoa và cần được bác sĩ chỉ định.
2. **Bỏ hút thuốc / điều trị tiểu đường thì giảm được bao nhiêu % sinh non?** Dashboard không trả lời được:
   RR là so sánh mô tả, chưa hiệu chỉnh nhiễu.
3. **Việt Nam thấp hơn Mỹ thì kết luận gì?** Không so trực tiếp (xem Phụ lục A).
4. **Công khai được chưa?** Chưa: `public_serving_approved = false`.

## Phụ lục D — Nếu thiếu thời gian

Cắt: biểu đồ chéo theo tuổi (phần 2) → đa thai trong bảng tầng 1 → phụ lục A.
**Không cắt:** phần 3, tầng 2 của phần 4, và phần giới hạn.

## Cần xác minh trước khi trình bày chính thức

Các biện pháp ở phần 4 là kiến thức y khoa **ngoài dữ liệu dự án**. Hãy đối chiếu và trích dẫn nguồn gốc
(WHO khuyến cáo về can thiệp cải thiện kết cục sinh non 2022; WHO khuyến cáo chăm sóc thai kỳ; ACOG/SMFM về
progesterone và khâu cổ tử cung; USPSTF về aspirin liều thấp) vì chỉ định và loại thuốc thay đổi theo thời
gian. Nếu có bác sĩ trong nhóm, nên nhờ rà lại bảng tầng 1.
