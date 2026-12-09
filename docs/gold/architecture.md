# Gold Phase 1 — Kiến trúc đề xuất

Trạng thái: **DRAFT 0.1.0**. Phase 2 đã có ba model foundation và fixtures, chỉ ghi candidate `gold_test_*`, chưa publish. Thiết kế serving/publication dưới đây vẫn là đích. Kết quả runtime và blocker version Silver: [phase2-results.md](phase2-results.md).

### Giới hạn triển khai Phase 2

- Dùng dbt `source('gold_silver', ...)` thay `ref()` tới model Silver: ghi nhận lineage nhưng không kéo upstream build khi chưa có Bronze/staging. `gold_input` pin snapshot thực của ba inputs.
- Models mặc định disabled; cần `gold_enabled: true`, namespace `gold_test_*` và ID/timestamp explicit. Materialization `gold_candidate` từ chối bảng hiện hữu và `--full-refresh`; không DELETE/DROP/REPLACE. Fact tạo mới bằng CTAS batch hex `0`, sau đó INSERT tuần tự `1…F` trong cùng invocation; không resume/append vào candidate cũ. Chi tiết memory và restart safety tại [phase2-results.md](phase2-results.md).
- Mỗi candidate một schema mới, danh sách năm explicit trong 2021–2024 và một publication ID; chưa append nhiều publication vào shared `gold`. Fact tải tuần tự year × 16 hex-prefix batches. Chưa tạo `publication_input`/`publication_current` hoặc views serving. Runner ghi input manifest và validation artifacts ra thư mục người chạy chỉ định; chỉ gắn trạng thái validated sau khi mọi check đạt.
- Dbt có thể để lại schema rỗng/candidate dở khi lỗi; giữ nguyên để điều tra. Runner từ chối tái dùng schema, không tự cleanup.

## 1. Phạm vi và nguồn sự thật

- dbt → Trino → Iceberg **v2**, catalog `lakehouse`, namespace `gold`; không thêm dịch vụ.
- Chỉ đọc interface Silver: `birth_event`, `maternal_factor`, `ref__nchs_code`; `dq_metrics` dành cho mở rộng DQ. Không cần Bronze để phát triển Gold.
- Không đọc staging, quarantine cá thể hoặc `sim__*`. Không dựng lại Silver, giải mã sentinel hoặc tự làm sạch.
- Không có ngày sinh đầy đủ, bang/hạt US, mother/patient ID, tử vong sơ sinh hay SGA đủ điều kiện. Không tạo dimension hoặc outcome giả định cho các nội dung này.
- Bằng chứng: `../silver/gold-handoff.md` §1–4; `../silver/contract.md` §3–6, §10; `transform/dbt/models/silver/{birth_event,maternal_factor}.sql` và `schema.yml`.

## 2. Mô hình dimensional tối thiểu

```text
silver.birth_event ─────┐
                       ├─ gold.fact_birth_outcome ── gold.mart_ptb_lbw_rate
silver.maternal_factor ─┘          │        │
                       dim_birth_month    dim_mother_education
                                               ↑
                                    silver.ref__nchs_code
```

| Model | Grain và khóa (PK logic) | Quan hệ |
|---|---|---|
| `fact_birth_outcome` | Một birth record trong một publication; `(publication_id, data_year, record_key)` | N:1 với hai dimension, cùng publication |
| `dim_birth_month` | Một năm–tháng/publication; `(publication_id, birth_month_key)` | `birth_month_key = birth_year * 100 + birth_month` |
| `dim_mother_education` | Một năm–code–status/publication; `(publication_id, education_key)` | Khóa có năm để nhãn theo hiệu lực không nhân dòng fact |
| `mart_ptb_lbw_rate` | Publication × năm × cohort × phân tầng học vấn | Tổng năm và từng nhóm là hai grain phân tầng phân biệt bằng `stratum_type` |

Fact giữ mọi birth record Silver được chấp nhận, US và territories; chỉ mart Phase 1 lọc US occurrence. Join maternal bằng **cả `data_year` và `record_key`**, kiểm tập khóa bằng nhau trước khi INNER JOIN. Không tạo dimension người mẹ: maternal attributes thuộc ca sinh, không nhận diện người mẹ.

`record_key` chỉ có nghĩa trong release/schema Silver đã chốt; không là patient ID lâu dài. Dòng giống hệt thuộc tính vẫn là các bản ghi riêng. Không MERGE qua các release bằng khóa này rồi bỏ quên khóa cũ.

## 3. Serving và bên tiếp nhận

Phase 3A đã có hai marts **candidate riêng**, đọc snapshot-pinned Foundation bằng `source()` và không rebuild Foundation: [contract](phase3a-contract.md), [kết quả](phase3a-results.md). Chưa tạo serving views hoặc publication pointer. Các mô tả M6 dưới đây là thiết kế đích, không phải quyền public serving hiện tại.

Phase 3B bổ sung `mart_maternal_risk` **descriptive/unpublished** cho đúng hai thuộc tính Gold có thật (tuổi mẹ và học vấn), không suy luận nhân quả/prediction: [contract](phase3b-contract.md), [kết quả](phase3b-results.md). Các yếu tố RF khác chờ Foundation version mới.

- M4: fact và mart nội bộ có numerator/denominator, missingness; M4 phê duyệt cohort/KPI.
- M6: chỉ mart đã publish, được suppression; không tự average tỷ lệ hoặc cộng total với strata.
- M5: fact là đầu vào mô tả có thể tái lập, **chưa phải feature set**. Timing, leakage, imputation và split do M5 quyết định; không dùng GA để dự đoán PTB hay BW để dự đoán LBW.
- Mart DQ, maternal risk nhiều biến, month trends, model-ready dataset là bước sau; không mở rộng contract Phase 1 ngầm.

## 4. Refresh, lineage và publication

**Thiết kế đề xuất, cần hiện thực và kiểm chứng trước khi phục vụ tự động:**

1. Đăng ký một `publication_id` mới, years rõ ràng. Ghi commit, Gold/KPI contract version, SHA-256 package đã xác minh và **snapshot IDs local sau import** của Silver vào `gold.publication_input`. Snapshot IDs ở máy xuất không được tái sử dụng.
2. M2 xác nhận bộ đầu vào đã validate và không refresh trong lúc chụp bộ snapshot. Time travel từng bảng chỉ cố định đầu vào, không tự chứng minh các bảng đồng bộ nghiệp vụ. So key/lineage giữa birth và maternal.
3. Dbt đọc `ref()` để giữ dependency graph, bổ sung snapshot-pinned relation bằng macro dự kiến (`FOR VERSION AS OF` trên Trino, phải integration-test). Nếu chưa có pinning, chỉ cho phép pilot thủ công với Silver bất biến và kiểm snapshot trước/sau; chưa tự động publish.
4. Dựng dimensions và fact vào **publication mới**, từng năm, `--threads 1`. Fact partition `(publication_id, data_year)`; dimensions/mart partition `publication_id` khi giữ nhiều release. Dùng append vào release mới, không DELETE+append dữ liệu đang phục vụ. Mỗi bước từ chối ghi lại publication/year đã có; lỗi thì giữ candidate để điều tra, lần thử mới dùng ID mới.
5. Chạy đủ tests rồi mới cập nhật một dòng `gold.publication_current` bằng một commit Iceberg. Pointer chuyển cuối cùng; không tuyên bố transaction đa bảng. Candidate/old release không bị xóa tự động.
6. Consumer lấy pointer một lần đầu phiên và luôn truyền `publication_id` ấy trong mọi query/join. Truy vấn bỏ filter sẽ trộn releases; public views/dashboard phải enforce filter. Chưa có pointer nghĩa là chưa có release được publish.

Publication 2021 đầu tiên chứa riêng 2021. Khi mở rộng 2021–2024, publication mới phải có đủ cả bốn năm (copy rows Gold của năm không đổi với ID mới hoặc rebuild từ snapshot đã pin), rồi mới đổi pointer. Không công bố release thiếu năm. Giữ snapshots đầu vào đủ lâu để tái lập; retention cần thỏa thuận, không chạy maintenance xóa trong Phase 1.

**Rủi ro đã biết:** Silver refresh dùng DELETE pre-hook rồi append, không nguyên tử giữa statements/bảng. Asset chỉ là tín hiệu chạy, không phải coherent snapshot manifest. Import package cũng không tự phát Asset. Không dựa vào `MAX(measured_at)` hoặc một DQ row để chứng minh publication hợp lệ.

## 5. Quy ước dbt

Theo `transform/dbt/dbt_project.yml`: `models/gold` → schema `gold`, mặc định table; `on_table_exists: replace` chỉ nguyên tử ở cấp **một bảng**, không bảo đảm publication đa bảng. Khi triển khai phải override materialization cho release tables để tránh replace toàn history. Models có `schema.yml`, types, tests và mô tả; pin `format_version=2` theo cú pháp adapter đã kiểm chứng.

Tái sử dụng giới hạn memory của Silver, không sao chép `delete_data_years()` vào published fact. `table_prefix` hiện áp dụng cả `ref()` Silver nên không dùng cho production Gold; fixtures cần source mapping/injected relations cách ly rõ ràng. Xem [contracts](contracts.md) và [kế hoạch](implementation-plan.md).
