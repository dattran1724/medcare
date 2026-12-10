# CONTEXT DỰ ÁN CHATBOT Y TẾ — DÀNH CHO CODEX

> Đọc toàn bộ file trước khi phân tích, tạo hoặc sửa code.
> Ngày tổng hợp: 19/10/2026.
> Chủ dự án đang bắt đầu triển khai chatbot bằng Python + LangGraph.
> File `Base Agent 1.csv` sẽ được cung cấp thêm để tham khảo chi tiết ý tưởng Agent 1.
> Tài liệu này là context và hướng dẫn làm việc, không phải đặc tả y khoa đã thẩm định.

## 1. Mục tiêu làm việc

Giúp chủ dự án xây dựng chatbot y tế theo từng phần có thể chạy và kiểm tra được. Không dừng ở tạo cây thư mục hoặc viết pseudocode khi nhiệm vụ yêu cầu triển khai.

Trước khi code, đọc repository thực tế và hướng dẫn AGENTS.md áp dụng nếu có. Không giả định file đã có nội dung chỉ vì đã tạo cây thư mục.

Chủ dự án dùng Codex để code trên máy của mình. Đã có một bản starter được tạo trong cuộc trao đổi trước để minh họa, nhưng không mặc định bản đó đã được giải nén, đưa vào repository hoặc chấp nhận làm implementation chính thức. Chỉ coi code hiện hữu trong workspace là căn cứ về tiến độ triển khai.

## 2. Bối cảnh và phạm vi sản phẩm

- Chatbot là một phần của webapp y tế lớn hơn, không phải toàn bộ webapp.
- Phạm vi hiện tại: tiếp nhận vấn đề sức khỏe và hội thoại tư vấn; chưa ưu tiên booking/lịch hẹn.
- Module chatbot nằm trong thư mục gốc tên `ChatBot`.
- Công nghệ chatbot đã định hướng: Python + LangGraph.
- Chatbot phục vụ nhiều loại vấn đề sức khỏe, không giới hạn vào một bệnh cụ thể.
- Hiện tập trung code Agent 1 và nghiên cứu/tích hợp RAG theo từng bước.
- Cần thiết kế có khả năng bổ sung Agent 2 và Agent 3.
- React, Node.js và MongoDB từng được cân nhắc cho webapp. Không tự coi đây là stack cuối cùng của toàn bộ hệ thống.
- Không tự tạo lại frontend, auth, quản lý người dùng hoặc các module nghiệp vụ webapp ngoài phạm vi được giao.

## 3. Cách đọc các tài liệu

1. Ưu tiên yêu cầu mới và rõ ràng của chủ dự án.
2. Dùng file này để hiểu mục tiêu, ranh giới và hướng triển khai hiện tại.
3. Đọc `Base Agent 1.csv` khi được cung cấp để hiểu chi tiết nghiệp vụ và ví dụ.
4. Nếu có `medical_chatbot_agent1_context_pack.md`, đọc như tài liệu bổ sung về ý tưởng tổng thể.
5. Các CSV/context pack là thiết kế tham khảo, không phải hợp đồng bất biến cần sao chép từng dòng.
6. Có thể sửa lỗi cú pháp, hợp nhất ví dụ không nhất quán và đề xuất cải tiến. Không tự thay đổi mục tiêu, quyền AI/Doctor hoặc điều kiện an toàn mà không giải thích.
7. Nếu khác biệt ảnh hưởng schema lưu bền, quyền truy cập hoặc quyết định safety, chỉ rõ và thống nhất trước khi làm phần phụ thuộc. Tiếp tục những phần độc lập.
8. Không biến ví dụ JSON có lỗi, dấu `|` liệt kê enum hoặc dữ liệu minh họa thành runtime data.

## 4. Kiến trúc ba agent

### Agent 1 — Tiếp nhận và khai thác thông tin

- Hiểu tin nhắn và vấn đề chính.
- Xác định case cũ, case mới hoặc chưa rõ.
- Trích xuất thông tin người bệnh và facts của case.
- Đề xuất cập nhật dữ liệu có cấu trúc.
- Sàng lọc nguy cơ, xác định thông tin còn thiếu.
- Hỏi thêm hoặc chuyển Agent 2/bác sĩ theo policy.
- Sử dụng RAG hỗ trợ khai thác và sàng lọc khi cần.

Không chẩn đoán cuối cùng, kê đơn hoặc tạo tư vấn điều trị cuối cùng.

### Agent 2 — Đánh giá và tư vấn y khoa

- Nhận thông tin đã thu thập, đánh giá và dùng Medical RAG khi cần.
- Có thể trả `NEED_MORE_INFO` cùng requirements cho Agent 1.
- Tạo bản nháp tư vấn để Agent 3 kiểm tra.
- Chuyển bác sĩ khi không đủ tin cậy hoặc vượt phạm vi.

### Agent 3 — Kiểm tra an toàn và độ tin cậy

- Kiểm tra grounding, mâu thuẫn với dữ liệu bệnh nhân, nguy cơ, phạm vi và độ tin cậy.
- PASS: cho phép gửi tư vấn.
- FAIL: chuyển bác sĩ theo policy.
- Chưa có yêu cầu tự sửa câu trả lời hoặc tạo vòng sửa bản nháp nhiều lần.

Agent là trách nhiệm nghiệp vụ, không nhất thiết tương ứng đúng một lần gọi LLM. Một agent có thể là subgraph gồm nhiều bước code và LLM.

## 5. Vai trò của LangGraph

- Dùng LangGraph để biểu diễn workflow bằng state, nodes và edges.
- Graph tổng có thể điều phối ba agent; Agent 1 có subgraph riêng.
- Các bước validate, merge, tính requirements và routing có thể là Python thuần.
- Chỉ các bước cần hiểu/ngôn ngữ/suy luận phù hợp mới gọi LLM.
- Không bắt buộc dùng supervisor LLM để điều phối toàn hệ thống.
- Một lượt graph xử lý một tin nhắn; khi ASK_MORE có thể kết thúc lượt và chờ message tiếp theo.
- Mỗi message mới đi qua bước tiếp nhận/phân giải case, kể cả sau một lần tư vấn.
- Không tự dùng interrupt cho mọi câu hỏi. Nếu cần pause/resume để bác sĩ duyệt, thiết kế rõ checkpoint, quyền resume và idempotency.
- Graph State chứa dữ liệu thực thi; Clinical State chứa dữ liệu y tế có cấu trúc. Không mặc định lưu mọi dữ liệu trung gian thành bệnh sử.

## 6. Ranh giới LLM và code

LLM được đề xuất structured facts, case mapping, sự kiện, nhu cầu RAG, kết quả risk có căn cứ và câu hỏi theo requirements được chọn.

Code chịu trách nhiệm:

- Cấp ID và kiểm tra case thuộc đúng conversation/người dùng.
- Validate dữ liệu LLM/RAG tại runtime.
- Kiểm tra quyền ghi field và merge dữ liệu.
- Tính thông tin còn thiếu và chọn requirement để hỏi.
- Thực thi điều kiện PASS, handoff, emergency.
- Thay đổi workflow và chế độ AI/Doctor.
- Lưu dữ liệu, audit và quản lý retry/idempotency.

Không để LLM trực tiếp ghi database, tự đổi quyền hoặc tự điều khiển workflow qua một output không được kiểm tra.

## 7. Clinical State, History và Case

### Các nhóm dữ liệu định hướng

- Thông tin người bệnh: tuổi, giới tính, tình trạng mang thai khi liên quan.
- Thông tin nền: bệnh nền, phẫu thuật, thuốc đang dùng, dị ứng, tiền sử gia đình.
- Danh sách vấn đề/case và current case.
- Mỗi case: triệu chứng chính, bệnh sử hiện tại, dữ liệu lâm sàng, diễn biến, nguy cơ, missing information, workflow và chế độ phản hồi.

Không bắt buộc giữ nguyên JSON sơ bộ trong CSV nếu cần chuẩn hóa để triển khai. Nếu dùng tên field khác, cần mapping/documentation thống nhất; không duy trì hai schema mâu thuẫn.

### Nguyên tắc

- History lưu message gốc; State lưu dữ liệu đã chuẩn hóa. Hai phần không thay nhau.
- Không reset toàn bộ state khi có vấn đề mới.
- Có thể có nhiều case đang hoạt động.
- Một message có thể liên quan nhiều case. Nếu MVP chỉ hỗ trợ một đích, ghi rõ giới hạn và không gán nhầm facts.
- Case chưa rõ: giữ thông tin chờ xác nhận, không merge bừa vào current case.
- Case đã hoàn tất có thể mở lại khi người dùng bổ sung thông tin.
- Không dùng lại kết luận cũ một cách máy móc.

## 8. Facts, provenance và conflict

Fact cần thể hiện được:

- Nội dung/định danh fact, field, value.
- `PRESENT | ABSENT | UNCERTAIN`.
- Đoạn nguồn và message nguồn.
- Case đích khi là dữ liệu của case.
- Thông tin thời gian khi cần.

Chưa nhắc tới không có nghĩa ABSENT. Danh sách rỗng không đủ phân biệt chưa hỏi với đã phủ định. Không quy đổi mô tả mức đau thành điểm số do model tự đoán.

Allowlist định hướng: thông tin người bệnh, thông tin nền, triệu chứng chính, bệnh sử hiện tại, dữ liệu lâm sàng. Extractor không được ghi risk, workflow, mode, lifecycle hoặc ID.

Thông tin lâm sàng chưa có field chuyên biệt có thể lưu dưới dạng mở được kiểm soát sau validation. Không dùng cơ chế này để lách allowlist.

Conflict theo từng fact:

- CORRECTION: có căn cứ user đang sửa thông tin → thay giá trị.
- TEMPORAL_CHANGE: có căn cứ thay đổi theo thời gian → cập nhật hiện tại và lưu diễn biến.
- AMBIGUOUS: chưa rõ sửa hay thay đổi → giữ pending conflict và hỏi lại.

Không tự ghi đè chỉ vì giá trị mới đến sau. Cần xử lý riêng từng fact vì một message có thể chứa nhiều loại thay đổi.

## 9. Requirement Engine và câu hỏi

Nguồn requirements:

1. Core: thông tin cơ bản cần khai thác.
2. Complaint-specific: theo nhóm triệu chứng.
3. Dynamic: từ intake event/rule, RAG hoặc Agent 2.

Mức ưu tiên: `CRITICAL → HIGH → OPTIONAL`.

- Code tính applicability, deduplicate và kiểm tra requirement đã được đáp ứng chưa.
- Phải khớp đúng fact/key/ngữ nghĩa cần hỏi, không chỉ thấy field đích khác rỗng.
- Nhiều requirements cùng target không tự động được đáp ứng cùng lúc.
- Khi còn CRITICAL, ưu tiên batch CRITICAL; hết mới đến HIGH.
- OPTIONAL không chặn PASS.
- HIGH blocking phải có định nghĩa rõ; không để model tự quyết không truy vết được.
- Câu trả lời một phần chỉ hoàn thành phần có dữ liệu.
- Phải có cách xử lý user không biết, từ chối hoặc không thể trả lời để tránh hỏi vô hạn.
- Question Generator chỉ diễn đạt requirement được chọn, không tự thêm câu hỏi ngoài phạm vi.
- Conflict/case clarification cần được xử lý rõ cùng luồng hỏi thêm.

Catalog trong tài liệu là ví dụ định hướng. Không coi một vài nhóm triệu chứng là bộ quy tắc y khoa hoàn chỉnh.

## 10. Risk và RAG

### Risk

Hướng thiết kế: LLM assessment + Medical RAG khi cần + validation/policy bằng code.

- Kết luận lâm sàng định hướng: SAFE hoặc DANGEROUS.
- SAFE chỉ có nghĩa chưa phát hiện lý do chuyển tuyến theo assessment hiện tại, không bảo đảm bệnh nhân không có bệnh/nguy cơ.
- Risk signal phải có căn cứ từ dữ liệu bệnh nhân, không lấy danh sách nguy cơ trong tài liệu làm triệu chứng đã xác nhận.
- Khi nguồn assessment hợp lệ kết luận DANGEROUS, không tự hạ SAFE để tiếp tục flow thường.
- Timeout, parse lỗi hoặc thiếu evidence không được mặc định SAFE.
- Có thể cần trạng thái vận hành nội bộ chưa đánh giá được; tách rõ với kết luận risk.
- Sàng lọc raw message không được bị bỏ qua chỉ vì case mapping/extraction chưa thành công.

### RAG

RAG là subsystem dùng chung, không bắt buộc là agent thứ tư.

Tách hai luồng:

- Ingestion: đọc tài liệu, chuẩn hóa/chia đoạn, index cùng metadata.
- Retrieval: nhận query, tìm bằng chứng liên quan, trả kết quả truy vết được.

Với Agent 1, RAG hỗ trợ cần hỏi gì, red flags nào cần kiểm tra và bối cảnh quan trọng. Không dùng RAG Agent 1 để sinh tư vấn điều trị cuối cùng.

Có thể gọi khi thiếu complaint/intake rule, risk cần evidence hoặc Input Processor đề xuất cần thêm kiến thức. Orchestrator quyết định thực thi.

Output định hướng: additional requirements, red flags cần kiểm tra, risk recommendation và evidence. Validate trước khi sử dụng; nếu evidence mới dẫn tới DANGEROUS thì xử lý risk trước PASS.

Không tự chọn vector database, embedding model hoặc corpus y khoa như một quyết định đã chốt. Chỉ ra lựa chọn và lý do khi đến bước tích hợp.

## 11. Actions và bác sĩ

Actions nghiệp vụ định hướng của Agent 1:

`ASK_MORE | PASS_TO_AGENT_2 | HANDOFF_DOCTOR | EMERGENCY`.

PASS chỉ khi xác định vấn đề chính, không còn CRITICAL/HIGH blocking, không còn conflict chưa giải quyết, risk hợp lệ là SAFE và requirements quan trọng từ RAG đã xử lý.

Handoff khi nguy hiểm, vượt scope, không đủ tin cậy, review fail hoặc user yêu cầu bác sĩ.

- DANGEROUS không tự động đồng nghĩa EMERGENCY trong mọi trường hợp; cần policy phân biệt.
- Có thông điệp an toàn phù hợp và handoff summary truy vết được.
- Không nói bác sĩ đã tiếp nhận nếu mới chỉ tạo yêu cầu chuyển.
- DOCTOR_ACTIVE: AI không tư vấn bình thường; vẫn có thể lưu thông tin và chạy safety monitoring.
- Chỉ hành động bác sĩ đã được xác thực mới cho phép RETURN_TO_AI.
- Contract phải biểu diễn được không phản hồi thường, lỗi xử lý và thông điệp handoff; không ép mọi tình huống vào `question`.

## 12. Tổ chức thư mục định hướng

```text
ChatBot/
  README.md
  PROJECT_CODING_CONTEXT.md hoặc CODEX_PROJECT_CONTEXT.md
  pyproject.toml
  .env.example
  docs/
  src/
    medical_chatbot/
      config.py
      bootstrap.py
      api/
      application/
      schemas/
      graph/
      agents/
        intake/
      clinical/
      requirements/
        catalogs/
      safety/
      rag/
        ingestion/
        retrieval/
      ports/
      adapters/
        llm/
        persistence/
        checkpointing/
  tests/
    unit/
    integration/
    fixtures/
  evaluations/
    datasets/
    runners/
  scripts/
```

- `api/`: ranh giới HTTP khi nối webapp; chưa bắt buộc làm trước.
- `application/`: điểm gọi chatbot, phối hợp tải/lưu và chạy graph.
- `schemas/`: contracts dùng chung trong chatbot.
- `graph/`: orchestration tổng.
- `agents/intake/`: graph/node/prompt riêng của Agent 1.
- `clinical/`: case, facts, validation, conflict, merge.
- `requirements/`: applicability, satisfaction, selection và catalog.
- `safety/`: assessment, validation, PASS/handoff policies dùng chung.
- `rag/`: kiến thức, truy xuất và evidence.
- `ports/`: interface tới các dependency bên ngoài.
- `adapters/`: implementation model/database/checkpoint.
- Thêm `agents/consultation/`, `agents/review/` khi thực sự triển khai.

Đây là khung định hướng, không yêu cầu mỗi hàm có một file hoặc tạo đầy đủ thư mục rỗng. Có thể bắt đầu gọn rồi tách module khi có trách nhiệm rõ. Không tự di chuyển toàn repository nếu cây thực tế khác mà vẫn đáp ứng ranh giới.

## 13. Tích hợp webapp và lưu trữ

- Nếu backend webapp không dùng Python, chatbot có thể chạy service Python riêng.
- Backend webapp xác thực/phân quyền; chatbot vẫn cần kiểm tra danh tính tin cậy và scope của request nội bộ.
- Xác định rõ bên sở hữu ghi History, Clinical State, handoff records và audit; tránh hai service cùng cập nhật không kiểm soát.
- Checkpoint LangGraph là trạng thái thực thi, không mặc định thay thế History hoặc hồ sơ y tế.
- Không tự xây hệ thống tài khoản cho chatbot khi webapp đã quản lý tài khoản.
- API key/model credentials chỉ nằm ở server.

## 14. Quy tắc code

- Dùng runtime validation cho HTTP, LLM, RAG và config; type hint không thay runtime checks.
- Logic nghiệp vụ quan trọng phải test độc lập được, không phụ thuộc model thật.
- Inject model/RAG/persistence qua interface phù hợp; không trừu tượng hóa quá mức.
- Không hardcode SAFE/PASS hoặc trả thành công giả khi lỗi.
- Phân biệt operational error với kết luận lâm sàng.
- Có timeout/retry hữu hạn; tránh vòng lặp LLM hoặc Agent 2 → Agent 1 vô hạn.
- Kiểm soát message trùng và cập nhật đồng thời khi triển khai persistence.
- Không log secrets hoặc bệnh sử nguyên vẹn vào application log thông thường.
- Test/fixture dùng dữ liệu giả; không dùng thông tin sức khỏe cá nhân trong cuộc trao đổi làm dữ liệu mặc định của sản phẩm.
- Không commit `.env`, credentials, dữ liệu bệnh nhân hoặc checkpoint runtime.
- Không thay đổi/xóa code người dùng ngoài phạm vi yêu cầu.
- Đọc tài liệu chính thức phù hợp phiên bản trước khi dùng API LangGraph/provider; không đoán tên class hoặc method.

## 15. Kiểm thử và tiến trình triển khai

Ưu tiên làm theo lát cắt có thể chạy:

1. Cấu hình Python project, schemas và một luồng Agent 1 tối thiểu.
2. Fact validation, conflict/merge, requirement satisfaction và routing.
3. Graph chạy bằng fake providers, có tests chứng minh không PASS sai.
4. LLM structured extraction và question generation thật.
5. Risk assessment và safety policy đủ cho phạm vi thử nghiệm.
6. RAG, evidence validation và routing sau RAG.
7. Persistence/history/audit và API kết nối webapp.
8. Evaluation rồi mới mở rộng Agent 2/3.

Có thể điều chỉnh thứ tự theo code hiện hữu; không coi từng bước là lý do bỏ kiểm thử.

Các trường hợp quan trọng: case cũ/mới/chưa rõ; phủ định/không chắc; fact cấm/sai nguồn; correction/temporal/ambiguous; trả lời một phần; yêu cầu bác sĩ; doctor mode; RAG DANGEROUS/UNCERTAIN/lỗi; model JSON lỗi/timeout; không có chief complaint; concurrent/duplicate request khi có persistence.

- Unit/integration tests mặc định dùng mock, không ngầm gọi API có phí.
- Demo CLI phải ghi rõ fake hay live.
- Evaluation đo extraction, hỏi đúng, routing, false PASS, bỏ sót nguy cơ và hallucination; không chỉ accuracy chung.
- Tests pass không tương đương sản phẩm đã đạt chất lượng y khoa.

## 16. Cách Codex bắt đầu một nhiệm vụ

1. Đọc context này, CSV nếu có và code liên quan.
2. Nêu ngắn gọn phạm vi sẽ triển khai và giả định quan trọng.
3. Tiến hành code phần đã rõ; chỉ hỏi khi thiếu quyết định ảnh hưởng thực chất.
4. Chạy kiểm tra tương ứng; sửa lỗi do thay đổi của mình.
5. Báo ngắn gọn: đã có gì, lệnh chạy, kết quả test, mock/live và giới hạn còn lại.

Không tuyên bố đã làm RAG/model thật nếu chỉ có interface hoặc mock. Không gọi Agent 1 là hoàn chỉnh khi vẫn thiếu safety/routing/persistence quan trọng cho phạm vi sử dụng.

## 17. Prompt gợi ý để giao việc tiếp

> Đọc CODEX_PROJECT_CONTEXT.md và Base Agent 1.csv trước khi làm việc. CSV là tài liệu tham khảo ý tưởng, không cần sao chép máy móc. Kiểm tra repository rồi bắt đầu xây Agent 1 bằng Python + LangGraph theo từng phần chạy được. Giữ ranh giới LLM đề xuất và code kiểm soát State/workflow. Chỉ rõ lựa chọn triển khai, viết kiểm thử cho các hành vi quan trọng và báo đúng phần mock/live. Không tạo thêm tính năng webapp ngoài chatbot.
