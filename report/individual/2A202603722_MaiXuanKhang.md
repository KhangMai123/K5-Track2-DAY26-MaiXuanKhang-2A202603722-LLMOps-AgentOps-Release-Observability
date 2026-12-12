# Báo cáo cá nhân · Day26 Release gate — Mai Xuân Khang · 2A202603722

**Kết quả chính.** Trên cùng 20 ticket, v2 phân loại đúng mức ưu tiên cho 19 ticket, tăng 9 ticket so với v1. Bản hotfix đạt điểm tổng cao hơn nhưng mỗi ticket đắt gấp 16,54 lần v2. Sau lần diễn tập phát hành khẩn cấp, nhãn `production` đã trở về v2. Lần đánh giá sau rollback tái lập đủ 11 chỉ số của v2.

## 1. Thông tin

- Họ tên và MSSV theo [student.yaml](../../student.yaml) — Mai Xuân Khang, **2A202603722**, K5, Track 2.
- Email nộp bài — maixkhang2004@gmail.com.
- [Repository cá nhân trên GitHub](https://github.com/KhangMai123/K5-Track2-DAY26-MaiXuanKhang-2A202603722-LLMOps-AgentOps-Release-Observability)
- Windows, Python 3.11.18. Google ADK 2.16.1, Langfuse SDK 4.18.0, OpenInference Google ADK 1.1.12.
- Bộ thường `ds-306cb50aad` gồm 20/60 ticket, 8 ticket cần tra đơn. Bộ cao điểm `ds-efeac32ab0` gồm 20/40 ticket, 17 ticket cần tra đơn.

[Hàm chọn dữ liệu](../../src/lab/data.py) dùng mã học viên và tên bộ làm hạt giống, sắp xếp ID và băm danh sách để định danh tập mẫu. [Bộ sinh hotfix](../../src/lab/faults.py) cũng chọn thay đổi theo mã học viên. Giữ nguyên mã giúp chạy lại đúng bài và tránh chọn một tập dễ hơn. [Mô hình giả lập](../../src/lab/mock_llm.py) cố định phép lấy mẫu theo ID và loại quyết định. Vì vậy có thể đối chiếu từng đầu ra và chỉ số khi giữ nguyên cấu hình, dù thời điểm, mã lần chạy và mã trace thay đổi.

## 2. CP1 — Trace agent ADK

Chạy `python src/part1_adk_tracing.py` với `gemini-4-hydrogen`. [Dữ liệu Langfuse của bốn ví dụ](../../submission/evidence/cp1-langfuse.txt) ghi thời điểm, span cha và con, số token từng lần gọi và phản hồi. Tổng token bên dưới cộng trường `total` của các span sinh nội dung, gồm cả token suy luận.

| Ví dụ | Trace ID | Token | Quan sát |
|---|---|---:|---|
| [1 · Chào hỏi](../../submission/evidence/cp1-example1-tool.jpg) | `87adafde9647a37bb924ae927a80e567` | 328 | Trong `hello_agent`, hai lần gọi mô hình bao quanh span tool `say_hello`. Tool trả về “Hello Langfuse 👋”. |
| 2 · [Tên và tag](../../submission/evidence/cp1-example2-named.jpg) · [Metadata](../../submission/evidence/cp1-example2-metadata.jpg) | `7d15378931e87b179c9c16a8e26c71ca` | 320 | Cả 5 span có tên trace `hello-agent-request`, tag `google-adk`, `cookbook` và metadata `example=named-trace`. |
| 3 · [Researcher](../../submission/evidence/cp1-example3-researcher.jpg) · [Writer](../../submission/evidence/cp1-example3-writer.jpg) | `82b972fcafa8e07bccf075ceebf04e4c` | 1.500 | Trong `research-pipeline`, `researcher` dùng 479 token, sau đó `writer` dùng 1.021 token. |
| [4 · Phản hồi](../../submission/evidence/cp1-example4-feedback.jpg) | `175774481f88c5fbe3b665068db532c6` | 341 | Trace `adk-request` có `user-feedback` kiểu `NUMERIC`, giá trị 1, nhận xét “The answer was helpful.” |

Ở ví dụ 2, `propagate_attributes` đặt thuộc tính vào ngữ cảnh OpenTelemetry hiện hành. Vòng `async for` tiêu thụ `run_async()` ngay trong khối này nên khi ADK tạo các span, chúng còn đọc được ngữ cảnh. `run()` tạo luồng và vòng lặp sự kiện riêng. Nếu thiếu bước truyền ngữ cảnh sang luồng đó, thuộc tính có thể mất. Bản ADK 2.16.1 đang dùng có gọi `contextvars.copy_context().run` trong `Runner.run`. Vì vậy kết quả ở đây xác nhận cách chạy bất đồng bộ truyền đủ thuộc tính, chưa chứng minh mọi phiên bản đồng bộ đều làm mất chúng.

Giao diện làm tròn số token của `writer` thành 1k. Bảng dùng số nguyên từ API. Ở ví dụ 3, `output_key="research_facts"` lưu hai ý về giám sát ứng dụng LLM và các công cụ quản lý prompt, chi phí, đánh giá. Đầu vào của lần gọi `0e0f7152a056f7cd` chứa nguyên kết quả của `researcher` sau khi ADK thay `{research_facts}`. Câu tóm tắt giữ cả hai ý và hai hình thức triển khai cloud hoặc tự vận hành. Ở ví dụ 4, mã tạo trước được dùng cho cả span gốc và đối tượng nhận score. API trả về `subject.kind=trace` và đúng ID ở bảng.

## 3. CP2 — Release unit và baseline

[Bundle v1](../../release/bundles/v1.yaml) có digest `sha256:417e8368e80dc27a`. [Hàm tính digest](../../src/lab/bundle.py) chỉ lấy các trường hiện diện trong `model`, `params`, `prompt`, `tools`. Chúng quyết định mô hình, cách sinh, chỉ dẫn và hợp đồng gọi công cụ. JSON chuẩn hóa sắp khóa ở mọi cấp, giữ thứ tự danh sách, mã hóa UTF-8 rồi lấy 16 ký tự hex đầu của SHA-256. Tên, mô tả và thông điệp thay đổi ở cấp ngoài cùng không làm đổi hành vi. Mô tả bên trong schema công cụ vẫn thuộc `tools`.

```powershell
python src/run.py init
python src/run.py status
python src/run.py eval --label production
```

[Baseline](../../submission/reports/eval-v1-417e8368.json) đạt 66,67%, bằng trung bình 85% loại sự cố, 50% mức ưu tiên và 65% chuyển cấp. Cả 20 kết quả đều là JSON hợp lệ, 8/8 lần tra đơn không lỗi. Bảng ở mục 5 ghi cả độ trễ và chi phí.

**Sai nhiều nhất ở mức ưu tiên.** [Bộ lọc phiên bản v1-417e8368](../../submission/evidence/cp2-langfuse-filter-v1.jpg) trả về 70 trace gốc, gồm 20 lượt baseline, 10 lượt thử giới hạn mẫu và hai lượt đánh giá baseline ở CP4, mỗi lượt 20 ticket. Để phân tích riêng baseline ban đầu, tôi chọn phiên `eval-main-1191172c`. Hai ví dụ dưới đây đối chiếu [nhãn gốc](../../data/tickets.jsonl) với [đầu ra lấy từ Langfuse](../../submission/evidence/langfuse-verify.txt). Thứ tự các trường là loại, mức ưu tiên, chuyển cấp.

| Ticket và trace ID | Nhãn đúng | Dự đoán v1 | Nhận xét |
|---|---|---|---|
| T003 · `edb716107f3dbaae41cddd294dd8ba01` | giao_tre, P1, true | giao_tre, P3, true | Đơn VIP chậm 5 ngày bị xếp cùng mức với câu hỏi thông tin. |
| T007 · `5630634e3317788e322a6b12ab46ea81` | hang_hong, P1, true | hang_hong, P2, true | Ghế trị giá 11,5 triệu đồng đã nứt, không sử dụng được. |

**Ảnh Langfuse của T007** · [Đầu ra](../../submission/evidence/cp2-v1-T007.jpg) · [Phiên bản](../../submission/evidence/cp2-v1-T007-version.jpg) · [Điểm](../../submission/evidence/cp2-v1-T007-scores.jpg). Ảnh T003 đặt cạnh v2 ở mục 5.

v1 chỉ liệt kê P1–P3. Trong mô phỏng, thiếu quy tắc cho từng mức khiến xác suất đúng cơ sở của `priority` chỉ là 0,62. Mô hình không suy luận trực tiếp từ số tiền. Hai tình huống gợi ý cách viết quy tắc theo tác động, còn phép đo trên cùng tập ticket kiểm tra hiệu quả.

**Thử tính bất biến.** Trong bản sao tách biệt có registry v1, đổi `temperature` từ 0,2 lên 0,3 rồi chạy `python src/run.py eval --label production`. [CLI thoát với mã 1](../../submission/evidence/cp2-immutable.txt) vì digest mới `sha256:f749318531a3be89` khác bản đăng ký. Giữ nguyên version giúp truy lại đúng nội dung đã tạo trace. Nhãn `production` có thể trỏ sang version khác để phát hành hoặc phục hồi mà vẫn giữ lịch sử.

## 4. CP3 — Eval gate

Áp dụng [gate-v1](../../release/policy.yaml) cho cả hai phía. Hàm kiểm tra bằng chứng trước, sau đó mới đánh giá đồng thời năm điều kiện chất lượng.

```powershell
$base = "submission/reports/eval-v1-417e8368.json"
python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/cp3-v1-limit10.json
python src/run.py gate --baseline $base --candidate submission/reports/cp3-v1-limit10.json
python src/run.py eval --bundle scratch/v1-temp.yaml --out submission/reports/cp3-temperature.json
python src/run.py gate --baseline $base --candidate submission/reports/cp3-temperature.json
```

1. [Mẫu 10 ticket](../../submission/reports/cp3-v1-limit10.json) có điểm 56,67% và chấm đủ 10/10. [Gate trả INCONCLUSIVE, mã 2](../../submission/evidence/cp3-gate-inconclusive.txt) vì cần ít nhất 15 ticket. INCONCLUSIVE báo thiếu bằng chứng để kết luận. FAIL cho biết có đủ bằng chứng và ít nhất một điều kiện bị vi phạm. Cùng một bundle vẫn có thể cho điểm khác khi lấy một phần dữ liệu. Cho qua lúc này sẽ biến thiếu bằng chứng thành chấp thuận. Cần bổ sung mẫu trước khi kết luận.
2. [Bản thử](../../scratch/v1-temp.yaml) chỉ tăng temperature lên 1,2. [Kết quả đủ 20 mẫu](../../submission/reports/cp3-temperature.json) có điểm 43,33%. [Gate trả FAIL, mã 1](../../submission/evidence/cp3-gate-scratch.txt). JSON hợp lệ 90% thấp hơn 95%, mức giảm điểm 0,233334 vượt 0,02. Ba điều kiện còn lại đạt, với lỗi tool 0% và cả hai tỷ số p95, chi phí bằng 1.

Nếu chỉ đặt sàn 90%, một bản từ 99% giảm còn 96% vẫn qua. [Kiểm thử biên](../../tests/test_my_lab.py) xác nhận mức giảm 3 điểm phần trăm bị chặn, còn đúng 2 điểm được chấp nhận. So sánh tương đối đo phần chất lượng mất đi so với bản người dùng đang nhận.

## 5. CP4 — Candidate và phát hành

[Bundle v2](../../release/bundles/v2.yaml) có digest `sha256:875fddb201a6c49b`. Giữ nguyên `logix-mini`, temperature 0,2, giới hạn 256 token và schema `lookup_order(order_id)`. Tôi bổ sung quy tắc P1–P3 theo thiệt hại, điều kiện chuyển cấp và một ví dụ hỏi thông tin. Trong mô phỏng, cả ba nhóm thay đổi cùng tác động đến đầu ra. Lần chạy này đo hiệu quả tổng hợp, chưa tách riêng tác động của từng câu.

```powershell
python src/run.py ci --candidate release/bundles/v2.yaml
python src/run.py eval --bundle release/bundles/v2.yaml --out submission/reports/cp4-v2.json
python src/run.py release --candidate release/bundles/v2.yaml --judge-timeout 0.3
python src/run.py release --candidate release/bundles/v2.yaml
python src/run.py status
```

| Chỉ số trên 20 ticket thường | [v1](../../submission/reports/eval-v1-417e8368.json) | [v2](../../submission/reports/rel-bbb2a0a167-candidate.json) | [v3 sau override](../../submission/reports/eval-v3-hotfix-5bcadfc7.json) | [v2 phục hồi](../../submission/reports/cp5-v2-restored.json) |
|---|---:|---:|---:|---:|
| Điểm tổng | 66,67% | 95% | 98,33% | 95% |
| Category | 85% | 90% | 100% | 90% |
| Priority | 50% | 95% | 95% | 95% |
| Escalate | 65% | 100% | 100% | 100% |
| JSON hợp lệ | 100% | 100% | 100% | 100% |
| Lỗi tool | 0% | 0% | 0% | 0% |
| Tỷ lệ đã chấm | 100% | 100% | 100% | 100% |
| p95 mô phỏng (ms) | 1.062,4 | 1.097,6 | 1.939,6 | 1.097,6 |
| Chi phí mô phỏng (USD/ticket) | 0,000064 | 0,000078 | 0,001290 | 0,000078 |
| Gate khi xét phát hành | Mốc chuẩn | PASS | FAIL | Không chạy lại gate |

Mức ưu tiên tăng **45 điểm phần trăm**, chuyển cấp tăng 35 và phân loại tăng 5. Điểm tổng tăng 28,33 điểm phần trăm. Trên T003, [trace v1](../../submission/reports/eval-v1-417e8368.json) `edb716107f3dbaae41cddd294dd8ba01` trả P3. [Trace v2](../../submission/reports/cp4-v2.json) `4b6d95ba836fd5ec7fd4aae1d9623beb` đã trả P1, giữ đúng `giao_tre` và chuyển cấp. T007 còn sai P2 ở v2, nên vẫn cần kiểm tra lỗi còn lại trước khi áp dụng cho dữ liệu thật.

| T003 · v1 đã đăng ký | T003 · v2 trước khi đăng ký |
|---|---|
| ![v1 xếp P3 cho đơn VIP giao trễ](../../submission/evidence/cp2-v1-T003.jpg) | ![v2 sửa mức ưu tiên thành P1](../../submission/evidence/cp4-candidate-T003.jpg) |
| [v1-417e8368](../../submission/evidence/cp2-v1-T003-version.jpg) · [Đúng 2/3 trường](../../submission/evidence/cp2-v1-T003-scores.jpg) | [cand-875fddb2](../../submission/evidence/cp4-candidate-T003-version.jpg) · [Đúng 3/3 trường](../../submission/evidence/cp4-candidate-T003-scores.jpg) |

Đổi lại, p95 tăng 35,2 ms (3,31%), chi phí tăng 0,000014 USD/ticket (21,88%). [Hai tỷ số 1,0331 và 1,21875](../../submission/reports/rel-bbb2a0a167-gate.json) đều dưới trần 1,30 và 2,00. Số liệu chi phí trong bài là số mô phỏng mà CLI làm tròn đến sáu chữ số thập phân.

- [PAUSED · rel-4bdfcf247e](../../submission/evidence/cp4-paused.txt). Tham số 0,3 là xác suất giả lập chưa chấm. Cả hai bên thực tế chỉ chấm 12/20, tức 60% so với yêu cầu 90%. [Gate](../../submission/reports/rel-4bdfcf247e-gate.json) dừng trước năm phép so sánh. Production vẫn là v1.
- [PROMOTED · rel-bbb2a0a167](../../submission/evidence/cp4-promoted.txt). Chấm đủ 20/20, đạt cả năm điều kiện. [Registry](../../release/registry.json) dùng lại version 2 đã đăng ký ở lần tạm dừng vì digest trùng nhau.
- [Kết quả CI tại máy](../../submission/evidence/cp4-ci.txt) trả mã 0. Trên [PR #1](https://github.com/KhangMai123/K5-Track2-DAY26-MaiXuanKhang-2A202603722-LLMOps-AgentOps-Release-Observability/pull/1), GitHub Actions chạy 40 test thành công rồi đánh giá `release/bundles/v2.yaml` trên nền v1. Log ghi PASS cho cả năm điều kiện. [Ảnh check xanh](../../submission/evidence/cp4-pr1-green.jpg) · [Ảnh log gate](../../submission/evidence/cp4-pr1-gate.jpg) · [Log GitHub Actions](https://github.com/KhangMai123/K5-Track2-DAY26-MaiXuanKhang-2A202603722-LLMOps-AgentOps-Release-Observability/actions/runs/48957520402/job/150578888532).

## 6. CP5 — Báo cáo sự cố hotfix

### Diễn biến INC-2601

23 giờ là thời điểm trong kịch bản của đề. Bảng dùng giờ chạy thật ngày 12/12/2026 tại Việt Nam (UTC+7), quy đổi từ [nhật ký phát hành](../../release/audit_log.jsonl) và thời gian của report.

| Giờ | Sự kiện | Bằng chứng |
|---|---|---|
| 15:57:20 | Sinh v3 từ production v2 | [make-fault](../../submission/evidence/cp5-make-fault.txt) |
| 15:57:21 | CI trả mã 1 | [Hai tỷ số vượt trần](../../submission/evidence/cp5-ci.txt) |
| 15:57:43 | BLOCKED, giữ v2 | [rel-d0c1737cca](../../submission/evidence/cp5-blocked.txt) |
| 15:58:16 | OVERRIDE-PROMOTED, nhãn sang v3 dù gate vẫn FAIL | [rel-2f6100d2fc](../../submission/evidence/cp5-override.txt) |
| 15:58:16–15:58:20 | Đánh giá lại production, xác nhận p95 và chi phí đều tăng | [eval-main-8bbbb1d0](../../submission/evidence/cp5-live.txt) |
| 15:58:22 | ROLLED-BACK, nhãn trở về v2 | [rel-148d233dc8](../../submission/evidence/cp5-rollback.txt) |
| 15:58:22–15:58:26 | Đánh giá v2 sau khôi phục | [Kết quả](../../submission/evidence/cp5-restored.txt) |

### Nguyên nhân và tác động

[Diff](../../submission/evidence/cp5-diff.txt) cho thấy chỉ trường `model` đổi từ `logix-mini` sang `logix-pro`. [Hotfix](../../release/bundles/v3-hotfix.yaml) có digest `sha256:5bcadfc753e6437f`. Theo bảng giá mô phỏng, mỗi triệu token đầu vào tăng từ 0,15 lên 2,50 USD, đầu ra từ 0,60 lên 10 USD. Độ trễ cơ sở tăng từ 350 lên 950 ms và thời gian mỗi token đầu ra từ 6 lên 9 ms.

Bảng đối chiếu [baseline v2](../../submission/reports/rel-d0c1737cca-baseline.json) và [candidate v3](../../submission/reports/rel-d0c1737cca-candidate.json) với [dữ liệu trên Langfuse](../../submission/evidence/langfuse-verify.txt). Lọc `v2-875fddb2` và `cand-5bcadfc7`. Dùng metadata `latency_ms_simulated` vì thời gian thực thi hàm giả lập trên máy không phản ánh thời gian suy luận mô phỏng.

| Ticket | Trace v2 → trace v3 | Token vào / ra ở cả hai bản | Độ trễ (ms) | USD/ticket |
|---|---|---:|---:|---:|
| T003 | `2b3508a681cc7bf58c5c5ff96ea29fae` → `eb38ac7adceed9e133326fa0b5ceba4e` | 283 / 61 | 1.076,2 → 1.915,8 | 0,00007905 → 0,00131750 |
| T007 | `ef9251bad54a086780c6dfd6e0d01ed8` → `39ee38d2bbfc3d8cb97ad023d2a1e6c7` | 272 / 61 | 917,7 → 1.755,1 | 0,00007740 → 0,00129000 |

| Ảnh Langfuse | v2 đang phục vụ | v3 khi xét duyệt |
|---|---|---|
| T003 | [Đầu ra](../../submission/evidence/cp4-v2-T003.jpg) · [Phiên bản](../../submission/evidence/cp4-v2-T003-version.jpg) · [Điểm](../../submission/evidence/cp4-v2-T003-scores.jpg) · [Độ trễ](../../submission/evidence/cp4-v2-T003-latency.jpg) | [Đầu ra](../../submission/evidence/cp5-v3-T003.jpg) · [Phiên bản](../../submission/evidence/cp5-v3-T003-version.jpg) · [Điểm](../../submission/evidence/cp5-v3-T003-scores.jpg) · [Độ trễ](../../submission/evidence/cp5-v3-T003-latency.jpg) |
| T007 | [Đầu ra](../../submission/evidence/cp5-v2-T007.jpg) · [Phiên bản](../../submission/evidence/cp5-v2-T007-version.jpg) · [Điểm](../../submission/evidence/cp5-v2-T007-scores.jpg) · [Độ trễ](../../submission/evidence/cp5-v2-T007-latency.jpg) | [Đầu ra](../../submission/evidence/cp5-v3-T007.jpg) · [Phiên bản](../../submission/evidence/cp5-v3-T007-version.jpg) · [Điểm](../../submission/evidence/cp5-v3-T007-scores.jpg) · [Độ trễ](../../submission/evidence/cp5-v3-T007-latency.jpg) |

Hai cặp đều giữ nguyên đầu ra và lượng token. Riêng T003, mức tăng 839,6 ms khớp đúng với 600 ms cơ sở cộng 283 × 0,2 ms đầu vào và 61 × 3 ms đầu ra. Điều này nối thay đổi model với chênh lệch thực đo. Sau override, trace T003 `b0adbe3799737d8edfee307f747880a5` mang phiên bản `v3-5bcadfc7` và lặp lại 1.915,8 ms.

**Ảnh T003 sau override** · [Đầu ra](../../submission/evidence/cp5-live-T003.jpg) · [Phiên bản](../../submission/evidence/cp5-live-T003-version.jpg) · [Điểm](../../submission/evidence/cp5-live-T003-scores.jpg) · [Độ trễ](../../submission/evidence/cp5-live-T003-latency.jpg).

[Gate chặn](../../submission/reports/rel-d0c1737cca-gate.json) vì p95 tăng 842 ms, tỷ số 1,7671 > 1,30, và chi phí tăng 0,001212 USD/ticket, tỷ số 16,5385 > 2. Điểm tổng tăng 3,33 điểm phần trăm do phân loại đúng thêm hai ticket. **Nếu chỉ giữ ngưỡng tuyệt đối hiện có thì lỗi sẽ lọt.** JSON hợp lệ 100% ≥ 95%, lỗi tool 0% ≤ 5%. Một trần ngân sách hoặc độ trễ tuyệt đối riêng có thể giúp phát hiện, nhưng policy hiện tại không có hai trần đó.

### Xử lý và phòng ngừa

```powershell
python src/run.py make-fault
python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml
python src/run.py ci --candidate release/bundles/v3-hotfix.yaml
python src/run.py release --candidate release/bundles/v3-hotfix.yaml
python src/run.py release --candidate release/bundles/v3-hotfix.yaml --override emergency-promotion-v1 --reason "Diễn tập yêu cầu Sales thử phân loại chính xác hơn trong ca tối, giới hạn một lượt eval rồi khôi phục v2." --ticket INC-2601
python src/run.py eval --label production
python src/run.py rollback --to-version 2 --reason "Khôi phục phiên bản ổn định sau khi phát hiện regression" --ticket INC-2601
python src/run.py eval --label production --out submission/reports/cp5-v2-restored.json
```

Các lệnh trên mô tả thứ tự thực nghiệm từ trạng thái production v2 trước sự cố. [Gate của lần override](../../submission/reports/rel-2f6100d2fc-gate.json) vẫn ghi FAIL. Ngoại lệ chỉ thay đổi hành động phát hành. Trong vận hành thật, nên giới hạn quyền này cho người trực có thẩm quyền, yêu cầu người thứ hai duyệt, gắn hạn hết hiệu lực và ghi rõ bản đích để khôi phục. Mọi thay đổi model cần so chi phí và độ trễ trên cùng tập mẫu trước khi mở rộng lưu lượng.

Đo bằng `time.perf_counter()` từ khi khởi chạy tiến trình CLI tới khi tiến trình kết thúc, rollback mất **1,860860 giây**, gồm khởi động Python và đồng bộ Langfuse. Ba bản đã đăng ký giữ nguyên. Hệ thống chỉ dời nhãn từ v3 sang v2 và ghi thêm một dòng audit, nên bỏ qua được các bước dựng và triển khai lại mã. [Trạng thái cuối](../../submission/evidence/cp5-status.txt) và việc đánh giá lại cho thấy chi phí và p95 đã phục hồi.

### Kiểm chứng trên GitHub Actions

[PR #2](https://github.com/KhangMai123/K5-Track2-DAY26-MaiXuanKhang-2A202603722-LLMOps-AgentOps-Release-Observability/pull/2) chỉ thêm `v3-hotfix.yaml` trên nền v2. Cả 40 test đều đạt. Bước đánh giá bundle trả mã 1 vì tỷ số p95 và chi phí cùng vượt trần. Ba điều kiện còn lại đều đạt. [Ảnh check đỏ](../../submission/evidence/cp5-pr2-red.jpg) · [Ảnh log gate](../../submission/evidence/cp5-pr2-gate.jpg) · [Log GitHub Actions](https://github.com/KhangMai123/K5-Track2-DAY26-MaiXuanKhang-2A202603722-LLMOps-AgentOps-Release-Observability/actions/runs/48957730157/job/150579555327).

Bản nộp giữ tệp hotfix để tái lập sự cố. Nhãn `production` trong registry trỏ đến v2 sau rollback.

## 7. Bonus

### B1 — Canary theo phiên

[Router](../../src/lab/canary.py) lưu kết quả lần gán đầu tiên. Một phiên có bucket 12 sẽ ở nhóm ổn định khi tỷ lệ là 5%. Nếu so lại mỗi lượt ở mức 25%, chính bucket 12 sẽ lọt vào canary dù mã băm không hề đổi. Điều này có thể khiến một khách hàng nhận hai quyết định khác nhau giữa cuộc hội thoại.

[Hai kiểm thử](../../tests/test_my_canary.py) bao phủ tăng 5% → 25% → 50%, giảm về 0%, biên 100%, kết thúc rồi gán lại phiên, dừng canary, thứ tự danh sách cần xử lý nốt và phiên mới sau khi dừng. [Cả hai đều đạt](../../submission/evidence/b1-canary.txt) với `pytest -q tests/test_my_canary.py`. Trong bản sao thử nghiệm, khi thay điều kiện để gán lại ở mọi lượt, bộ test trả mã 1.

### B2 — Dịch chuyển phân phối đầu vào

```powershell
python src/run.py drift
python src/run.py eval --label production --dataset peak --out submission/reports/cp-b2-v2-peak.json
```

[Log drift](../../submission/evidence/b2-drift.txt) cho **PSI = 1,2019**, thuộc mức `drift`. Mỗi nhóm đóng góp `(a − e) × ln(a/e)` với tỷ lệ nhỏ hơn 0,0001 được nâng lên mức đó. Dùng hợp các nhóm để không bỏ sót nhóm mới xuất hiện hoặc biến mất. Theo [ngưỡng có sẵn](../../src/lab/drift.py), dưới 0,1 là ổn định, từ 0,1 đến hết 0,2 cần theo dõi và trên 0,2 là dịch chuyển đáng kể.

| Loại | Mẫu thường (20) | Toàn bộ cao điểm dùng cho PSI (40) | Mẫu cao điểm dùng cho eval (20) |
|---|---:|---:|---:|
| Giao trễ | 15% | 57,5% | 70% |
| Hàng hỏng | 35% | 5% | 0% |
| Sai địa chỉ | 25% | 17,5% | 15% |
| Hoàn tiền | 15% | 10% | 15% |
| Khác | 10% | 10% | 0% |

Cùng v2 `sha256:875fddb201a6c49b`, [bộ cao điểm](../../submission/reports/cp-b2-v2-peak.json) giảm từ 95% xuống 85%. Category giảm 90% → 75%, priority 95% → 90% và escalate 100% → 90%. Số ticket cần tra cứu tăng từ 8 lên 17, p95 tăng từ 1.097,6 lên 1.116,0 ms. Chi phí vẫn là 0,000078 USD/ticket, JSON hợp lệ 100%, lỗi tool 0% và chấm đủ 20/20.

Phân phối giao trễ tăng mạnh, đồng thời ID ticket cũng thay đổi nên phép lấy mẫu cố định của mô hình có đầu vào khác. Hai tập nhỏ này chưa đủ để quy toàn bộ mức giảm cho riêng tỷ lệ giao trễ. Tôi đề xuất theo dõi từ 0,1, chỉ báo động khi PSI trên 0,2 ở hai cửa sổ liên tiếp, mỗi cửa sổ ít nhất 200 ticket có nhãn, đồng thời xem độ chính xác từng nhóm. Với nhóm chiếm 5%, 200 mẫu cho khoảng 10 trường hợp thay vì chỉ một ở cỡ mẫu 20. Đây là đề xuất cần hiệu chỉnh theo lịch sử, chưa áp dụng vào policy.

## 8. Khó khăn và cách xử lý

- Đọc trace và score qua các đường dẫn cũ trả HTTP 410. Theo [hướng dẫn chuyển API của Langfuse](https://langfuse.com/faq/all/deprecated-api-migration), tôi gom observation theo `traceId` từ `v2/observations` và lấy `subject,details` từ `v3/scores` để kiểm tra cả đối tượng nhận score và lời nhận xét. [Bản đối chiếu](../../submission/evidence/langfuse-verify.txt) có 290 trace đánh giá, 126 span công cụ. Bốn ví dụ ADK được kiểm riêng.
- [Đối chiếu score theo từng trace](../../submission/evidence/langfuse-scores.txt) cho thấy cả 290 lượt đều có `json_valid` nhưng chỉ 274 lượt có `field_accuracy`. Chênh lệch đúng 16 lượt ở lần PAUSED, gồm 8 lượt mỗi bên. Nếu quy những lượt chưa chấm thành điểm 0, kết quả sẽ phản ánh cả sự chậm trễ của bộ chấm. Với T003, `field_accuracy` tăng từ 2/3 ở v1 lên 3/3 ở v2. T007 vẫn ở 2/3.
- Khi đánh giá bundle trước lúc đăng ký, trace có tiền tố `cand-`. Lọc ngay theo `v3-` sẽ bỏ sót lần bị chặn. Tôi nối hai giai đoạn bằng digest đầy đủ và kiểm tra lại `run_id` của mỗi report.
- Tên report mặc định của hai lần đánh giá cùng bundle có thể trùng. Dùng `--out` riêng cho thử nghiệm giới hạn mẫu, phục hồi và cao điểm. Kiểm tra tái lập trong thư mục tách biệt, không gửi trace lần hai. Cả 15 report đánh giá khớp từng chỉ số và từng ticket khi loại ID trace, 4 kết quả gate khớp với cặp đầu vào. `pytest -q` đạt 40/40 test, gồm 9 test công khai và 31 trường hợp bổ sung.

### Xem lại quyết định phát hành

Các lệnh dưới đây chỉ đọc dữ liệu đã lưu. Lệnh đầu hiển thị năm hành động trong audit. Hai lệnh sau tính lại gate của v2 và hotfix theo đúng baseline tại thời điểm xét phát hành. Mã thoát dự kiến lần lượt là 0 và 1.

```powershell
python src/run.py status
python src/run.py gate --baseline submission/reports/rel-bbb2a0a167-baseline.json --candidate submission/reports/rel-bbb2a0a167-candidate.json
python src/run.py gate --baseline submission/reports/rel-d0c1737cca-baseline.json --candidate submission/reports/rel-d0c1737cca-candidate.json
```

## 9. Tự đánh giá

Ước lượng theo [rubric](../../RUBRIC.md) dựa trên bằng chứng hiện có, chưa có kết quả test ẩn.

| Tiêu chí | Ước lượng | Căn cứ |
|---|---:|---|
| C1 | 10/10 | Có ảnh cả bốn ví dụ, điểm gắn đúng trace và giải thích ngữ cảnh bất đồng bộ. |
| C2 | 14/15 | Đã kiểm tra digest, tính bất biến, bộ lọc phiên bản và hai lỗi P1. |
| C3 | 24/25 | 23 test gate và hai thí nghiệm có log. |
| C4 | 19/20 | Có đối chiếu T003, hai lần xét phát hành và PR #1 qua gate. |
| C5 | 20/20 | PR #2 bị chặn vì chi phí và p95. Hai cặp trace xác nhận nguyên nhân, audit ghi ngoại lệ và rollback. |
| C6 | 9/10 | Có ảnh trace, kết quả hai PR, đối chiếu số liệu và phân tích khó khăn. Chưa tính bước nộp link LMS. |
| **Điểm chính** | **96/100** | |
| B1 | 4/5 | Hai test phát hiện lỗi gán lại và kiểm tra dừng canary. |
| B2 | 4/5 | Có PSI, số liệu cao điểm và điều kiện cảnh báo đề xuất. |

Bài học rõ nhất là lần v3 đạt 98,33% nhưng chi phí tăng hơn 16 lần. Nếu chỉ xem điểm phân loại, tôi sẽ chọn bản làm vượt ngân sách. Việc ghi riêng kết quả gate và hành động phát hành giúp truy lại quyết định ngoại lệ ngay cả sau khi đã khôi phục.

## 10. Tài liệu tham khảo

- [Đề bài Day26](https://github.com/VinUni-AI20k/K5-Track2-Day26-LLMOps-AgentOps-Release-Observability/tree/3c5ba1103b86c8067c737192e227bc0e613044e0), [quy tắc gate](../../release/policy.yaml), [cách tính metric](../../src/lab/evaluate.py).
- [Google ADK về session state](https://adk.dev/sessions/state/), [mã nguồn Runner](https://github.com/google/adk-python/blob/v2.16.1/src/google/adk/runners.py), [OpenTelemetry Context](https://opentelemetry.io/docs/specs/otel/context/).
- [Langfuse tích hợp Google ADK](https://langfuse.com/integrations/frameworks/google-adk), [Langfuse Public API](https://langfuse.com/docs/api-and-data-platform/features/public-api).
- Codex và ChatGPT hỗ trợ triển khai, viết và chạy kiểm thử, đối chiếu trace với số liệu thực nghiệm, phân tích sự cố và soạn báo cáo.
