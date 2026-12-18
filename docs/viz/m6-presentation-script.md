# M6 — Kịch bản thuyết trình: "Từ một con số đến một em bé"

Hướng kể: **đi từ hậu quả ngược về nguyên nhân rồi tới hành động.** Bắt đầu từ điều nặng nề nhất (trẻ sinh non
không qua được năm đầu), hỏi "những em bé này đến từ đâu", rồi hỏi "ta có thấy sớm được không".

## Mục tiêu

**Người nghe:** hội đồng / nhóm, đóng vai *quản lý chương trình sức khỏe bà mẹ – trẻ em*.

**Quyết định cần họ đồng ý:**
> *Đầu tư vào nhận diện nhóm nguy cơ và chuẩn bị chăm sóc sơ sinh. Chưa đầu tư vào "công cụ dự báo từng thai
> phụ", vì dữ liệu hiện có chưa cho phép.*

**Sau 9 phút, người nghe mang về 3 điều:**
1. Sinh non gắn với tử vong sơ sinh cao gấp 16 lần, và phần lớn xảy ra trong tuần đầu.
2. Nguy cơ tập trung ở những nhóm xác định được (bệnh lý thai kỳ, tiền sử sinh non, đa thai, mẹ rất trẻ hoặc lớn tuổi).
3. Nhưng với dữ liệu hiện có, **chưa dự báo được từng ca**: nên hành động ở mức nhóm.

## Mạch lập luận

```
1. HẬU QUẢ ─► 2. NGUỒN GỐC ─► 3. NHÓM NGUY CƠ ─► 4. THẤY SỚM ĐƯỢC KHÔNG? ─► 5. TIN ĐƯỢC KHÔNG? ─► 6. LÀM GÌ
 Dashboard 3   Dashboard 1,3    Dashboard 2, 6      Dashboard 6                Dashboard 5            Slide đề xuất
 34‰ vs 2‰     sinh non là      sản giật, tiền sử   AUC 0,56: chưa            hai nhánh tính         hai tầng: phòng
 52% tuần đầu  1/10 ca sinh     đa thai, chữ U      dự báo từng ca            khớp nhau, giới hạn    tránh + giảm thiểu
```

Câu chuyển giữa các phần là các câu hỏi in nghiêng. Thời lượng ~9 phút; mục 4 và 5 là chỗ cắt khi thiếu giờ.

**Quy tắc trung thực cho cả bài:** dữ liệu **mô tả, chưa hiệu chỉnh, không nhân quả**, và **không chứa thông tin
can thiệp**. Không bịa nhân vật: "một em bé" ở đây là cách nói về một nhóm 1.000 trẻ, không phải một ca cụ thể.

Chuẩn bị: `docker compose --profile bi ps` → 5 service healthy; mở sẵn tab `http://127.0.0.1:8090/superset/dashboard/m6-<0..6>-…/`,
đăng nhập, bấm full-screen từng trang để tải trước; chuẩn bị 1 slide trắng cho phần 6.

---

## 0. Mở đầu (0:00 – 0:40)

**Thao tác:** màn hình tối hoặc slide trống, chưa mở dashboard.

> "Em xin bắt đầu từ một con số. Trong 1.000 trẻ sinh non tại Mỹ năm 2024, khoảng **34 em không qua được năm đầu
> đời**. Với 1.000 trẻ sinh đủ tháng, con số là **2**.
> Hôm nay em đi ngược từ con số đó: những em bé này đến từ đâu, có nhóm nào đáng lo hơn, ta có thấy sớm được
> không, và ta nên làm gì."

---

## 1. Hậu quả: sinh non nặng đến mức nào? (0:40 – 2:00) — `m6-3-infant`

**Thao tác:** mở 'Tử vong sơ sinh'; chỉ KPI tỷ suất, biểu đồ theo tuổi thai, biểu đồ theo tuổi tử vong.

> "Tỷ suất tử vong sơ sinh toàn nước Mỹ năm 2024 là **5,52 trên 1.000** ca sinh sống.
> Nhưng bên trong con số đó là hai thế giới: trẻ **sinh non 34,48‰**, trẻ đủ tháng **2,10‰** — **gấp 16,4 lần**.
> Trẻ **nhẹ cân gấp 21 lần** trẻ không nhẹ cân.
> Và **52% số ca tử vong xảy ra ngay trong tuần đầu tiên.**
> Một lưu ý: đây là tỷ suất theo giai đoạn, chỉ có hai năm dữ liệu, nên em không nói về xu hướng."

*Câu chuyển:* **"Những em bé sinh non này đến từ đâu? Có nhiều không?"**

---

## 2. Nguồn gốc: sinh non phổ biến cỡ nào, đang đổi ra sao? (2:00 – 3:00) — `m6-1-overview`

**Thao tác:** mở 'Tổng quan'; ô KPI, đường xu hướng, biểu đồ đa thai.

> "Cứ khoảng 10 ca sinh thì có 1 ca sinh non: **10,48% năm 2021 và 10,40% năm 2024**. Nhẹ cân là 8,52%, đứng
> yên. Nghĩa là con số tổng thể **đi ngang** — không có tín hiệu nào cho thấy vấn đề tự giảm đi.
> Và có một chi tiết lạ: **đa thai chỉ chiếm khoảng 3% ca sinh, nhưng chiếm 18,5% ca sinh non.**"

*Câu chuyển:* **"Vậy trong 10 ca đó, nhóm nào đáng lo hơn?"**

---

## 3. Nhóm nguy cơ: ai có khả năng cao hơn? (3:00 – 5:15)

### 3a. Yếu tố nguy cơ (3:00 – 4:00) — `m6-2-factors`

**Thao tác:** bộ lọc mặc định (2024, sinh đơn); biểu đồ chấm RR trên thang log.

> "Em so sánh bằng **tỷ số nguy cơ, RR**: nhóm này có nguy cơ sinh non cao gấp mấy lần nhóm tham chiếu; 1 là
> không khác biệt. Bốn nhóm cao nhất: **sản giật 4,34 lần; tiền sử sinh non 3,37; tiểu đường trước thai kỳ 3,07;
> không khám thai 2,61.**
> Lưu ý: đây là số liệu mô tả. Em nói các yếu tố này **đi kèm** sinh non, không nói chúng **gây ra** sinh non."

### 3b. Tuổi mẹ và đa thai (4:00 – 5:15) — `m6-6-model`

**Thao tác:** mở 'Mô hình thống kê'; chỉ đường sinh non theo tuổi mẹ (chữ U), rồi đường theo năm tách đơn/đa thai.

> "Nhóm thống kê phân tích 14,7 triệu bản ghi và thấy: sinh non theo tuổi mẹ có **dạng chữ U** — **12,5% ở
> 15 tuổi, 9,8% ở 30 tuổi, 17,8% ở 45 tuổi**. Tức là cần để mắt đến cả mẹ rất trẻ lẫn mẹ lớn tuổi, không chỉ
> mẹ lớn tuổi.
> Còn đa thai: sinh non **62%**, so với **8,75%** ở sinh đơn. Vì vậy báo cáo sinh non nên **kèm số liệu sinh đơn**."

*Câu chuyển:* **"Nếu đã biết các nhóm này, liệu ta có thể thấy sớm từng thai phụ có nguy cơ không?"**

---

## 4. Thấy sớm được không? Chưa. (5:15 – 6:15) — `m6-6-model`

**Thao tác:** chỉ ô ROC-AUC và biểu đồ cột AUC (trục 0–1).

> "Nhóm thống kê thử xây mô hình chỉ với tuổi và học vấn của mẹ. Độ phân biệt **ROC-AUC chỉ 0,56**; 0,5 là
> tung đồng xu. Thêm hình dạng chữ U của tuổi thì cũng chỉ lên 0,561.
> Nên mô hình này dùng để **mô tả liên hệ**, không dùng để gắn cờ từng thai phụ.
> Lý do dữ liệu chưa đủ: dữ liệu cấp bản ghi chỉ có tuổi, học vấn và đơn/đa thai. Hút thuốc, tiểu đường, tiền sử
> sinh non chỉ có ở bảng tổng hợp, nên chưa đưa được vào một mô hình chung."

*Câu chuyển:* **"Vậy những con số này đáng tin đến đâu?"**

---

## 5. Tin được số liệu đến đâu? (6:15 – 7:15) — `m6-5-quality`

**Thao tác:** mở 'Chất lượng dữ liệu'.

> "Em có một bằng chứng về độ tin cậy: **hai nhóm tính độc lập ra cùng một kết quả.** Nhóm phân tích tính tỷ lệ
> từ bảng tổng hợp; nhóm thống kê tính từ 14,7 triệu bản ghi. Hai kết quả khớp nhau trong sai số **0,01 điểm
> phần trăm**.
> Chỗ chưa chắc em xin nói luôn: tỷ lệ thiếu tuổi thai tăng nhẹ, từ 0,085% lên 0,127%, và nhóm 'không rõ' có tỷ
> lệ sinh non khác nhóm có dữ liệu. Em để riêng, không loại bỏ. Các ô có 1–9 ca được che để bảo vệ danh tính.
> Tín hiệu điện tử cung mới có 3 trên 300 bản ghi, nên chưa dùng để dự đoán."

---

## 6. Vậy ta làm gì? (7:15 – 9:00)

**Thao tác:** chuyển sang slide trắng, trình bày bảng dưới đây.

> "Dữ liệu của em chỉ cho biết **nhắm vào ai**, không đo hiệu quả can thiệp. Phần *làm gì* em dựa trên khuyến cáo
> y khoa của WHO, ACOG và USPSTF. Em chia thành hai tầng, đúng với hai điều đã thấy: 34‰ tử vong, và 52% trong
> tuần đầu."

### Tầng 1 — Phòng tránh: giảm số ca sinh non (nhắm vào nhóm ở phần 3)

| Nhóm trong dữ liệu | Biện pháp thường được khuyến cáo | Ghi chú |
|---|---|---|
| Sản giật (RR 4,34) | Phát hiện sớm tiền sản giật; aspirin liều thấp cho người nguy cơ cao theo chỉ định | Do bác sĩ chỉ định |
| Tiền sử sinh non (RR 3,37) | Theo dõi chuyên khoa; đo chiều dài cổ tử cung; progesterone hoặc khâu cổ tử cung khi có chỉ định | Loại và chỉ định theo hướng dẫn hiện hành |
| Tiểu đường trước thai kỳ (RR 3,07) | Tư vấn trước mang thai, kiểm soát đường huyết trước khi thụ thai | Tác động mạnh nhất là *trước* thai kỳ |
| Không khám thai (RR 2,61) | Tăng khả năng tiếp cận khám thai đầy đủ (WHO khuyến cáo ≥ 8 lần) | Khám thai muộn trông "ít sinh non hơn" chỉ do thiên lệch thời điểm |
| Hút thuốc | Hỗ trợ bỏ thuốc trong và trước thai kỳ | |
| Mẹ rất trẻ hoặc lớn tuổi (chữ U) | Chăm sóc thai kỳ chủ động ở hai đầu của độ tuổi | |
| Đa thai (3% ca sinh, 18,5% ca sinh non) | Hạn chế đa thai do hỗ trợ sinh sản (chuyển một phôi) | Dashboard không phân biệt nguyên nhân đa thai; khuyến cáo ngoài dữ liệu |

### Tầng 2 — Giảm thiểu hậu quả khi sinh non vẫn xảy ra (nhắm vào 52% tử vong tuần đầu)

> "Không phải ca sinh non nào cũng ngăn được. Khi nguy cơ đã cao: **chuyển mẹ đến cơ sở có đơn vị chăm sóc sơ sinh
> tích cực trước khi sinh; corticosteroid trước sinh để trưởng thành phổi thai nhi; magnesi sulfat bảo vệ thần
> kinh; và chăm sóc da kề da (kangaroo) ngay sau sinh.** Vì phần lớn tử vong dồn vào tuần đầu, tầng này rất quan trọng."

### Đề xuất và kết (8:15 – 9:00)

> "Em quay lại con số đầu tiên: 34 trên 1.000. Em đề xuất ba việc:
> **Một**, lập danh sách ưu tiên theo dõi các nhóm nguy cơ ở phần 3.
> **Hai**, bảo đảm đường chuyển tuyến và năng lực chăm sóc sơ sinh cho ca nguy cơ cao, vì rủi ro dồn vào tuần đầu.
> **Ba**, **chưa** đầu tư vào công cụ dự báo từng thai phụ khi dữ liệu chưa có đủ yếu tố; trước hết hãy thu thập
> thêm các yếu tố nguy cơ ở mức bản ghi.
> Số liệu là mô tả, chưa hiệu chỉnh, chỉ có 4 năm, và chưa được duyệt công khai nên chỉ dùng nội bộ.
> Em xin cảm ơn, mời thầy cô đặt câu hỏi."

---

## Phụ lục A — Bối cảnh quốc tế (chỉ khi còn ≥ 1 phút, chèn sau phần 2) — `m6-4-country`

> "WHO 2020: sinh non Mỹ 9,98%, Việt Nam 8,59%, toàn cầu 9,93%. Chỉ làm bối cảnh, không so trực tiếp với số NCHS
> vì là ước tính mô hình, khác nguồn và năm."

## Phụ lục B — Chú giải

| Viết tắt | Nói thế nào |
|---|---|
| PTB | Sinh non, trước 37 tuần |
| LBW / VLBW | Nhẹ cân / rất nhẹ cân: dưới 2.500 / 1.500 gram |
| RR | Tỷ số nguy cơ; 1 là không khác biệt |
| OR | Tỷ số odds, đọc tương tự RR khi biến cố không hiếm |
| ROC-AUC | Mô hình tách "có" và "không" tốt đến đâu; 0,5 là tung đồng xu |
| ‰ | Trên 1.000 ca sinh sống |

## Phụ lục C — Câu hỏi dễ gặp

Chi tiết: `m6-storytelling.md` mục 5.

1. **"34 trên 1.000" là tỷ suất gì?** Tỷ suất tử vong sơ sinh theo giai đoạn 2024, trẻ sinh non; ước tính có trọng số RECWT, không phải theo đoàn hệ.
2. **Dữ liệu có chứng minh biện pháp phòng tránh hiệu quả không?** Không. Dữ liệu chỉ cho biết nhóm nào nguy cơ cao; biện pháp lấy từ khuyến cáo y khoa và cần bác sĩ chỉ định.
3. **Bỏ hút thuốc hay điều trị tiểu đường thì giảm bao nhiêu % sinh non?** Dashboard không trả lời: RR là so sánh mô tả, chưa hiệu chỉnh nhiễu.
4. **AUC 0,56 có dùng sàng lọc được không?** Không; `prediction_ready = FALSE`, chưa có thời điểm dự báo, 2024 không phải holdout mù.
5. **Vì sao tuổi đổi dấu giữa sinh đơn và đa thai?** Chưa kết luận nguyên nhân; số liệu không có biến để kiểm.
6. **Công khai được chưa?** Chưa: `public_serving_approved = false`.

## Phụ lục D — Nếu thiếu thời gian

Cắt: phần 5 (chỉ giữ câu "hai nhánh tính khớp nhau 0,01") → 3b (chỉ giữ chữ U) → phụ lục A.
**Không cắt:** phần 1 (hậu quả), phần 4 (chưa dự báo được) và tầng 2 của phần 6.

## Cần xác minh trước khi trình bày chính thức

Các biện pháp ở phần 6 là kiến thức y khoa **ngoài dữ liệu dự án**. Hãy đối chiếu và trích dẫn nguồn gốc
(WHO khuyến cáo về can thiệp cải thiện kết cục sinh non 2022; WHO khuyến cáo chăm sóc thai kỳ; ACOG/SMFM về
progesterone và khâu cổ tử cung; USPSTF về aspirin liều thấp) vì chỉ định và loại thuốc thay đổi theo thời gian.
Nếu có bác sĩ trong nhóm, nên nhờ rà lại bảng tầng 1.
