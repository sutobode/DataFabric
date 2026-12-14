# Member 5 — tuổi mẹ, học vấn, sinh non và nhẹ cân

Câu hỏi: ở ca sinh sống tại Mỹ năm 2021–2024, tuổi của mẹ và học vấn của mẹ liên quan thế nào tới sinh non và nhẹ cân.

Đây là liên hệ nhìn lại hồ sơ đã ghi nhận. Không kết luận nguyên nhân. Không dùng làm ngưỡng quyết định khám chữa.

## Quy ước đã khóa

Code chỉ đọc hằng số trong `policy.py`.

- Một dòng là một ca sinh thuộc Mỹ (`in_us_total`), không phải một người mẹ. Không có mã mẹ, nên không gộp các dòng trùng nhau.
- Sinh non (`is_preterm`): ước lượng sản khoa dưới 37 tuần. Nhẹ cân (`is_lbw`): dưới 2500 g. Hai việc tính riêng. Dòng thiếu kết cục đó bị bỏ khỏi mô hình của kết cục đó, không điền thành "không bị".
- Chỉ giữ dòng mà tuổi và học vấn đều được coi là hợp lệ. Học vấn có mã nhưng `is_education_eligible` là false vẫn bị bỏ. Mã 9 ("không rõ") không được dùng.
- Tuổi giữ số gốc. 12 nghĩa là từ 12 trở xuống, 50 nghĩa là từ 50 trở lên. Trong mô hình, tuổi trừ 30 để số chặn là odds của nhóm mốc ở tuổi 30. Odds ratio vẫn là "thêm một tuổi". Không chia nhóm tuổi mới, không điền tuổi trung bình.
- Tuổi do nguồn điền sẵn (`mother_age_status = imputed`) nằm trong mô hình chính. Mô hình `logit_age_education_v1_valid_age` bỏ các dòng đó.
- Học vấn là mã 1–8. Nhóm mốc là mã 3, tốt nghiệp THPT hoặc GED. Các mã khác là so với nhóm này.
- Chỉ hai yếu tố trên được đưa vào mô hình. Không đưa kết cục còn lại, cờ "đã quan sát", tuổi thai, cân nặng, cách đo, cờ chất lượng, hay mã nguồn.
- Xây mô hình trên 2021–2022, kiểm trên 2023, đánh giá trên 2024. Nhóm học vấn chỉ lấy từ 2021–2022. Năm 2024 không phải bộ kiểm tra mù, vì phần mô tả dân số đã dùng năm này.

Với chỉ tuổi và học vấn, ROC-AUC khoảng 0,5–0,6 là kết quả hợp lý. Không cần đổi sang thuật toán khác để tìm số cao hơn.

## Cách đọc số

- **Odds ratio (OR):** lớn hơn 1 nghĩa là nhóm đó gặp kết cục nhiều hơn nhóm mốc, sau khi đã tính cùng với yếu tố kia trong mô hình điều chỉnh. OR bằng 1 là không thấy khác. Khoảng tin cậy 95% không cắt qua 1 thì mối liên hệ đủ rõ trên mẫu này.
- **Chênh lệch tỷ lệ (điểm phần trăm):** dễ đọc hơn OR. Ví dụ 1,2 điểm phần trăm nghĩa là tỷ lệ cao hơn 1,2 điểm so với nhóm mốc.
- Mẫu có hơn mười triệu ca, nên trị số p gần như luôn rất nhỏ. Đừng dùng p để kết luận. Nhìn OR và chênh lệch tỷ lệ.
- **ROC-AUC:** mô hình tách "có" và "không" khá đến đâu. 0,5 là ngang tung đồng xu.
- **Average precision:** cùng ý đó, nhưng chú ý khi số ca "có" chỉ khoảng 1/10.
- **Calibration:** xác suất mô hình nói có khớp tỷ lệ thật không. `calibration_mae` là độ lệch trung bình giữa xác suất dự đoán và tỷ lệ quan sát. Càng gần 0 càng khớp.
- **Độ nhạy:** trong các ca thật sự sinh non (hoặc nhẹ cân), mô hình gắn cờ được bao nhiêu, nếu lấy ngưỡng bằng tỷ lệ của các năm 2021–2022. Ngưỡng này chỉ để mô tả. Không phải ngưỡng can thiệp.

Khoảng tin cậy giả định các ca sinh độc lập. Thực tế một người mẹ có thể có nhiều ca, và sinh đôi không độc lập. Không có mã mẹ nên không chỉnh được việc đó.

## Cách chạy

Từ thư mục gốc repo, dùng Python 3.11:

```text
py -3.11 -m venv .venv\member5
.venv\member5\Scripts\python -m pip install -r notebooks\ml\requirements.txt
.venv\member5\Scripts\python -m pytest tests\unit\test_ml_member5.py
.venv\member5\Scripts\python -m notebooks.ml.run
```

Lệnh `run` kiểm SHA-256 bốn file trong `backups/Data/gold-handoff/statistics/`, đọc từng năm, rồi ghi CSV vào `notebooks/ml/results/`. Notebook `01_association.ipynb` chỉ đọc các CSV đó.

Ô đếm người nhỏ hơn 10 (kể cả 0) được để trống và `suppressed=true`. Bảng lý do loại dòng giữ số 0, vì 0 nghĩa là không có dòng nào bị loại vì lý do đó. `is_safe_for_public_serving` luôn là false: bảng này cho nội bộ nhóm, chưa phải số công bố.

## File kết quả

| File | Nội dung |
|---|---|
| `exclusion_counts.csv` | Số dòng bị loại theo lý do, từng năm, từng kết cục |
| `crude_effects.csv` | OR chưa điều chỉnh của tuổi và của từng bậc học vấn |
| `adjusted_coefficients.csv` | OR khi tuổi và học vấn ở cùng một mô hình, kể cả lần bỏ tuổi do nguồn điền |
| `metrics.csv` | ROC-AUC, average precision, calibration, độ nhạy trên 2021–2022, 2023 và 2024 |
| `calibration.csv` | Tỷ lệ thật theo từng nhóm xác suất |
| `rates_by_education.csv` | Tỷ lệ quan sát theo học vấn |
| `rates_by_age.csv` | Tỷ lệ quan sát theo tuổi gốc |

Mỗi bảng có cohort, các năm, và SHA-256 của bốn file đầu vào.

## Kết quả đã đo (14/12/2026)

**Đã fit, chưa commit.** Contract `birth_analysis_0.1.0`. Cohort `in_us_total`, tuổi và học vấn đều eligible. Mô hình `logit_age_education_v1` fit trên 2021–2022; 2023 và 2024 chỉ chấm, không fit lại. `is_safe_for_public_serving=false`.

SHA-256 bốn file đầu vào, thư mục `backups/Data/gold-handoff/statistics/` (không commit):

| File | Dòng | Byte | SHA-256 |
|---|---:|---:|---|
| `stat_birth_analysis_2021.parquet` | 3.693.386 | 272.759.299 | `58a26eb9eb1a095ad939b7e4617e363fd57020aec6f56fc412f18006aecbb2d3` |
| `stat_birth_analysis_2022.parquet` | 3.699.040 | 273.447.690 | `f51ac13f53ad5207cad125f43c4ce4f50a9d32076938e7ac39015140d3e79fb4` |
| `stat_birth_analysis_2023.parquet` | 3.627.522 | 268.160.950 | `483b995e523e30c58da3a44cd3bee78fcf6e07494492311d1e300d94625c41f6` |
| `stat_birth_analysis_2024.parquet` | 3.661.098 | 270.705.639 | `257af33e7f1904722e82ee32f207c2fabe01ec94448c18f735f153b2ef584cb2` |

Tổng 14.681.046 dòng. Nguồn bảng: `lakehouse.gold_test_stat_2021_2024_01.stat_birth_analysis`, publication `gold_test_stat_2021_2024_01`.

Mẫu ước lượng, năm xây mô hình:

| Kết cục | Ca | Có kết cục | Tỷ lệ |
|---|---:|---:|---:|
| Sinh non | 7.210.365 | 749.244 | 10,39% |
| Nhẹ cân | 7.209.422 | 614.460 | 8,52% |

Tỷ lệ Silver/CDC trên `in_us_total` (không phải mẫu mô hình): sinh non 10,48% / 10,38% / 10,40% / 10,40% (2021–2024). Lệch vì mẫu mô hình bỏ ca ngoài Mỹ, ca thiếu kết cục và ca học vấn không eligible.

OR đã điều chỉnh, nhóm mốc học vấn = mã 3 (tốt nghiệp THPT hoặc GED), tuổi đã trừ 30. Khoảng tin cậy 95%.

| Đối chiếu | Sinh non | Nhẹ cân |
|---|---|---|
| Thêm một tuổi | 1,029 (1,028–1,029) | 1,016 (1,015–1,016) |
| Mã 1, lớp 8 trở xuống | 0,798 (0,786–0,809) | 0,737 (0,726–0,749) |
| Mã 2, lớp 9–12 chưa tốt nghiệp | 1,128 (1,118–1,139) | 1,145 (1,135–1,156) |
| Mã 6, cử nhân | 0,644 (0,639–0,649) | 0,617 (0,612–0,622) |
| Mã 8, tiến sĩ hoặc bằng chuyên môn | 0,593 (0,584–0,603) | 0,609 (0,598–0,619) |

Tuổi thô với nhẹ cân: OR 1,000 (0,9998–1,001), khoảng chứa 1. Sau khi đưa học vấn vào cùng mô hình, OR tuổi là 1,016. Mã 1 có tỷ lệ sinh non thô 10,04% (22.674 / 225.835), mã 3 là 11,47% (218.191 / 1.901.966): liên hệ học vấn không đơn điệu ở đáy thang. Cùng hướng đã ghi ở báo cáo M4.

| Chỉ số, mô hình chính | Sinh non, năm xây | Sinh non, 2023 | Sinh non, 2024 | Nhẹ cân, năm xây | Nhẹ cân, 2023 | Nhẹ cân, 2024 |
|---|---:|---:|---:|---:|---:|---:|
| ROC-AUC | 0,559 | 0,559 | 0,559 | 0,558 | 0,558 | 0,558 |
| Average precision | 0,127 | 0,127 | 0,126 | 0,102 | 0,102 | 0,101 |
| Calibration MAE | 0,0025 | 0,0027 | 0,0025 | 0,0020 | 0,0017 | 0,0019 |

AUC giữ nguyên trên 2023 và 2024. Calibration MAE dưới 0,003: xác suất trung bình sát tỷ lệ quan sát. AUC 0,56: thứ hạng từng ca chỉ hơn 0,50 một khoảng nhỏ. Độ nhạy tại ngưỡng bằng tỷ lệ năm xây (sinh non 10,39%) là 0,522 trên năm xây.

Bỏ tuổi `mother_age_status=imputed` trong năm xây (210 ca sinh non) cho OR tuổi 1,029, không đổi ở ba chữ số thập phân. Mô hình nhạy cảm: `logit_age_education_v1_valid_age`.

## Phiên bản đã dùng để fit

Thư viện pin trong `requirements.txt` (pandas 3.1.2, statsmodels 0.15.0, scikit-learn 1.9.1). Contract `birth_analysis_0.1.0`. Đầu vào: `backups/Data/gold-handoff/statistics/`. Unit test: `tests/unit/test_ml_member5.py`, 20/20.
