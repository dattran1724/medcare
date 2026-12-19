# Báo cáo khảo sát kiến trúc và mã nguồn MedCare

*Ngày khảo sát 15/12/2026. Tài liệu đầu vào cho khóa luận CNTT, định hướng Khởi nghiệp & Đổi mới sáng tạo.*

Phạm vi gồm mã nguồn `web/`, `backend/`, `ChatBot/` và các tệp cấu hình, tài liệu liên quan tại thư mục dự án. Thư mục `ML/` nằm ngoài phạm vi khảo sát. Báo cáo phản ánh mã nguồn trong workspace tại thời điểm đọc, ưu tiên hành vi trong code khi README mô tả phiên bản cũ. Các biến môi trường được mô tả qua file mẫu và code, giá trị bí mật và trạng thái triển khai thật không được đưa vào báo cáo. Các đoạn hội thoại lưu làm bằng chứng kỹ thuật cần được xem theo phiên bản và môi trường kiểm thử của từng lần chạy.

## 1. Tổng quan & Bối cảnh sản phẩm

- **Tên sản phẩm** — **MedCare**. Tên kỹ thuật của ba thành phần là `medcare-web`, `medcare-backend` và `medcare-medical-chatbot`. [README gốc](../../README.md) · [Manifest web](../../web/package.json) · [Manifest backend](../../backend/pyproject.toml) · [Manifest chatbot](../pyproject.toml)
- **Lĩnh vực và bài toán** — Cổng thông tin và hỗ trợ tiếp cận dịch vụ của phòng khám đa khoa. Từ cuộc chat, hệ thống thu thập triệu chứng có cấu trúc, sàng lọc nguy cơ, tra tài liệu phù hợp, hỗ trợ đưa ra nhận định sơ bộ có điều kiện hoặc bàn giao ca cho bác sĩ. Website còn hỗ trợ tra cứu chuyên khoa, hồ sơ bác sĩ, nội dung sức khỏe và đăng ký lịch khám. [Web](../../web/README.md) · [API](../../backend/src/medcare_backend/api.py)
- **Nỗi đau của người bệnh** — Khó mô tả triệu chứng đủ ý, khó chọn nơi cần liên hệ và dễ phải kể lại thông tin khi đổi người tư vấn. Website đáp ứng bằng câu hỏi theo dữ liệu còn thiếu, lưu diễn tiến theo ca và cho phép gặp bác sĩ từ cùng hội thoại. Giá trị giảm thời gian chờ hay tăng khả năng đến khám là giả thuyết sản phẩm, cần đo thực tế. [Thu thập và định tuyến](../src/medical_chatbot/agents/intake/graph.py) · [Tiếp nhận của bác sĩ](../../backend/src/medcare_backend/doctor_api.py)
- **Nỗi đau của phòng khám** — Bác sĩ cần xác định ca nào đang chờ, xem thông tin đã khai thác trước khi trao đổi và quản lý khung khám. Admin cần kiểm soát danh mục công bố, tài khoản, lịch và lịch sử ca. Điểm đổi mới có thể trình bày là kết nối quy trình chatbot dựa trên tài liệu với quy trình tiếp nhận, bàn giao có người chịu trách nhiệm trong cùng hệ thống. [Doctor workspace](../../web/src/features/doctor/DoctorWorkspace.tsx) · [Admin](../../web/src/features/admin/AdminLayout.tsx)

| Actor | Vai trò trong hệ thống |
| --- | --- |
| Khách truy cập | Xem website, danh mục chuyên khoa, bác sĩ và cẩm nang. Có thể đăng ký hoặc đăng nhập qua cổng chung. |
| Người bệnh `PATIENT` | Quản lý hồ sơ của mình, chat, xem lịch sử, yêu cầu gặp bác sĩ, đặt và quản lý lịch khám. |
| Bác sĩ `DOCTOR` | Tiếp nhận ca, trò chuyện, xem hồ sơ theo quyền, điều chỉnh cảnh báo, xác nhận bàn giao và quản lý lịch được giao. |
| Quản trị viên `ADMIN` | Tạo tài khoản theo vai trò, quản lý danh mục và lịch, tra cứu hội thoại và bàn giao. |

Vai trò được kiểm tra từ tài khoản phía backend. Chưa có trong repo vai trò CSKH hoặc điều phối viên riêng. [Phân quyền](../../backend/src/medcare_backend/auth.py) · [Điều hướng web](../../web/src)

## 2. Tech Stack & Công cụ phát triển

| Lớp | Công nghệ có trong repo |
| --- | --- |
| Frontend | TypeScript 5.9, React và React DOM 19, React Router 7, Vite 7. CSS tự viết, Lucide React và Fontsource Be Vietnam Pro/Manrope. Dùng React Context cho đăng nhập và danh mục, hooks cho trạng thái cục bộ, query string cho các bộ lọc tương ứng. Redux/Zustand: Chưa có trong repo. |
| Backend | Python từ 3.11, FastAPI, Uvicorn, Pydantic 2. REST theo tài nguyên và hành động, payload JSON, xác thực bằng cookie phiên. Giao diện lấy lại dữ liệu định kỳ ở các luồng cần cập nhật. GraphQL, WebSocket và SSE: Chưa có trong repo. |
| CSDL và lưu trữ | MongoDB Atlas qua PyMongo cho dữ liệu ứng dụng khi có `MONGODB_URI`. MongoDB Atlas Vector Search dùng `rag_chunks`. SQLite là lựa chọn cục bộ và kiểm thử, hỗ trợ `:memory:` khi được cấp đường dẫn tương ứng. Tệp PDF, Markdown, JSONL và trọng số mô hình nằm trong luồng lưu trữ cục bộ. Redis, S3 và object storage ứng dụng: Chưa có trong repo. |
| Agent và LLM | LangGraph `StateGraph`, Pydantic và hàm Python. Adapter Gemini gọi SDK `google-genai`, adapter Groq gọi HTTP REST. `LLM_PROVIDER` chọn provider cho tiến trình. Mẫu cấu hình ghi `models/gemini-flash-lite-latest` và `openai/gpt-oss-20b`, giá trị mặc định trong code khi thiếu biến model tương ứng là `gemini-2.5-flash-lite` và `llama-3.3-70b-versatile`. Chưa có trong repo cơ chế tự chuyển provider khi lỗi hoặc cấu hình model riêng cho từng agent. |
| Chuẩn bị và tìm tri thức | Docling, EasyOCR, pdfplumber, MarkdownIt, NLTK, tiktoken, Sentence Transformers và PyTorch. `BAAI/bge-m3` embedding 1.024 chiều, `BAAI/bge-reranker-v2-m3` xếp hạng lại. Tavily là dịch vụ web search có điều kiện cho Agent 2. |
| Phát triển và triển khai | `pyproject.toml` cho hai package Python, `package.json` và lockfile cho web, pytest và Playwright. Uvicorn và Vite có hướng dẫn chạy cục bộ, Vite proxy `/api` đến backend mặc định `127.0.0.1:8000`. Web build bằng `tsc -b && vite build`, tài liệu nêu reverse proxy cùng origin khi phục vụ bản build. Docker, pipeline CI/CD và khai báo máy chủ production: Chưa có trong repo. |

File mẫu và biến liên quan gồm `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `MONGODB_URI`, `MONGODB_DATABASE`, `MEDCARE_DB_PATH`, `MEDCARE_COOKIE_SECURE`, `TAVILY_API_KEY`, `TAVILY_SEARCH_DOMAINS` ở phía Python và `API_TARGET` cho proxy Vite. Code nạp giá trị hiện hành từ tiến trình và các file cấu hình cục bộ. Mẫu cấu hình không xác nhận provider, tầng dịch vụ hoặc cluster đang chạy ở một môi trường cụ thể. [Cấu hình chatbot](../.env.example) · [Chọn provider](../src/medical_chatbot/agents/intake/question_generator.py) · [Chọn kho lưu](../../backend/src/medcare_backend/storage.py) · [Cấu hình web](../../web/.env.example) · [Vite](../../web/vite.config.ts)

Phiên xác thực dùng token ngẫu nhiên qua cookie `HttpOnly`, `SameSite=Strict`, thời hạn 8 giờ và có cấu hình bật `Secure`. Backend lưu bản băm token, băm mật khẩu bằng scrypt với salt riêng, đọc lại vai trò khi xác thực và giới hạn 5 lần đăng nhập sai trong 15 phút theo khóa email/nguồn request. [Auth backend](../../backend/src/medcare_backend/auth.py)

## 3. Kiến trúc hệ thống (System Architecture)

### Mô hình tổng thể

Kiến trúc client–server với SPA React và backend dạng **modular monolith**. FastAPI phục vụ các phân hệ phòng khám, tài khoản, lịch, hồ sơ, bác sĩ và chatbot. Backend import package chatbot và gọi các graph trong cùng tiến trình. Gemini/Groq, MongoDB Atlas và Tavily là các dịch vụ ngoài. Pipeline chuẩn bị tài liệu chạy từ CLI, trước truy vấn online. Các module API/nghiệp vụ cũ ở `ChatBot/src/medical_chatbot/` có điểm import tương thích với backend. [Điểm vào FastAPI](../../backend/src/medcare_backend/api.py) · [Điểm tương thích chatbot](../src/medical_chatbot/api.py)

```text
MedCare/
├── web/                              SPA và kiểm thử trình duyệt
│   ├── src/features/                 clinic, auth, chatbot, profile, appointments, doctor, admin
│   ├── public/                       Tài nguyên tĩnh web
│   └── tests/                        Kịch bản Playwright
├── backend/                          Máy chủ API của website
│   └── src/medcare_backend/          API, xác thực, lịch hẹn, bác sĩ, admin, hồ sơ, persistence
└── ChatBot/                          Package xử lý chatbot và tri thức
    ├── src/medical_chatbot/
    │   ├── agents/intake/            Agent 1, sàng lọc, trích xuất, tạo câu hỏi
    │   ├── agents/consultation/      Agent 2, đánh giá bằng chứng và tổng hợp
    │   ├── agents/safety/            Agent 3, kiểm tra tính hợp lệ trước phát hành
    │   ├── clinical/                 Ca, hợp nhất dữ liệu và thông tin bàn giao
    │   ├── schemas/, graph/          Schema Pydantic và state thực thi
    │   ├── requirements/            Xác định, kiểm tra và chọn thông tin cần hỏi
    │   └── rag.py                    Tích hợp RAG và web search với agent
    ├── rag/                          extract, layout, chunk, embed, upload, search
    ├── tests/                        Unit, API in-process và integration opt-in
    ├── scripts/                      Demo, kiểm tra API và script hỗ trợ
    └── docs/                         Ví dụ schema, bằng chứng và tài liệu kỹ thuật
```

### Luồng từ tin nhắn đến phản hồi

```mermaid
flowchart TD
    U[Người bệnh gửi tin nhắn từ web] --> B[FastAPI xác thực và kiểm tra quyền sở hữu]
    B --> P[Đọc phiên và kiểm tra message_id]
    P --> A1[Agent 1 sàng lọc, trích xuất, cập nhật ca]
    A1 -->|Cần câu hỏi chuyên môn| R[Atlas RAG]
    R --> A1
    A1 -->|Còn thiếu thông tin| Q[Trả câu hỏi và lưu lượt]
    A1 -->|Đủ intake| C[Web hiển thị nút yêu cầu đánh giá]
    C --> A2[Agent 2 đọc ca, tra Atlas rồi dùng Tavily khi cần]
    A2 -->|NEED_MORE_INFO| Q
    A2 -->|READY_FOR_REVIEW| A3[Agent 3 kiểm tra điều kiện phát hành]
    A3 -->|PASS| V[Lưu và hiển thị nhận định có nguồn]
    A3 -->|Không đạt| X[Chặn phát hành hoặc định tuyến theo lỗi và mức nguy cơ]
    A1 -->|Yêu cầu bác sĩ hoặc nguy hiểm| H[Hàng đợi bác sĩ và thông báo trong ứng dụng]
    A2 -->|HANDOFF_DOCTOR| H
    H --> D[Bác sĩ tiếp nhận, trao đổi và xác nhận bàn giao]
```

1. Web gửi `message_id` và `content` đến hội thoại thuộc tài khoản `PATIENT`. API khôi phục state, lưu theo khóa lượt để có thể trả lại kết quả đã lưu khi gửi trùng ID và nội dung. Cùng ID với nội dung khác trả `409`.
2. Graph Agent 1 chạy `screen_raw_message` → `extract_and_merge` → `retrieve_medical_evidence` → `route_and_respond`. Kết quả có thể là câu hỏi, trạng thái chờ đánh giá, thông báo bàn giao/cảnh báo hoặc lỗi có chỉ dẫn thử lại. API lưu kết quả và trả JSON.
3. UI gọi `/consultation` ở luồng đánh giá. Agent 2 có thể giao yêu cầu cho Agent 1 tạo câu hỏi ngay từ lần gọi đó. Bản nháp kết luận cho người bệnh chỉ được công bố sau kiểm tra của Agent 3. Khi yêu cầu bác sĩ hoặc cảnh báo đang còn hiệu lực, luồng tư vấn có thể chuyển sang `DOCTOR_SUMMARY` để chuẩn bị nội dung cho bác sĩ.
4. Khi bác sĩ tiếp nhận, hội thoại đi vào `DOCTOR_ACTIVE`. Bệnh nhân có thể nhắn tiếp và tin nhắn được lưu cho bác sĩ. API có thể tiếp tục ghi nhận tín hiệu nguy cơ nội bộ, phản hồi thông thường của bot và cảnh báo AI trên giao diện người bệnh được nhường cho chế độ bác sĩ. Bác sĩ xác nhận bản tóm tắt trước khi trả về AI hoặc kết thúc ca. Kết luận bàn giao được giữ để đọc lại khi cần.

[Luồng API](../../backend/src/medcare_backend/api.py) · [Graph Agent 1](../src/medical_chatbot/agents/intake/graph.py) · [Graph Agent 2](../src/medical_chatbot/agents/consultation/graph.py) · [Kiểm tra Agent 3](../src/medical_chatbot/agents/safety/checker.py) · [UI hội thoại](../../web/src/features/chatbot/ChatPage.tsx)

## 4. Chi tiết kỹ thuật về AI Agent Chatbot (Trọng tâm)

### Mô hình hoạt động

| Thành phần | Đầu vào, xử lý và đầu ra |
| --- | --- |
| Agent 1 — Intake | Đọc tin mới, ngữ cảnh hội thoại, ca hiện hành và câu hỏi trước. LLM sàng lọc nguy cơ, đề xuất facts và tạo câu hỏi tiếng Việt. Python kiểm tra nguồn, hợp nhất facts, tách ca, ghi nhận thay đổi theo thời gian hoặc mâu thuẫn và chọn yêu cầu kế tiếp. Bộ trường thu thập nền gồm triệu chứng chính, khởi phát, thời gian kéo dài, diễn tiến, vị trí, triệu chứng kèm, yếu tố làm nặng và làm giảm. Mức độ/tính chất có thể được lưu khi người bệnh tự cung cấp hoặc hỏi theo yêu cầu chuyên môn. Đầu ra phân biệt hỏi thêm, đủ intake, chuyển bác sĩ, nguy hiểm và lỗi. |
| Agent 2 — Consultation | Một node LangGraph `evaluate` điều phối RAG, đọc khả năng áp dụng của các nguồn, ảnh hưởng của dữ kiện thiếu và mâu thuẫn, sau đó yêu cầu thêm dữ kiện, bàn giao hoặc tạo bản nháp. Chế độ `USER_CONCLUSION` trả nhận định sơ bộ, căn cứ người bệnh, bất định, mức nguy cơ/mức khẩn, hướng xử trí có nguồn, theo dõi và cảnh báo cần hành động. Có bước LLM rà lại các mệnh đề trong bản nháp. `DOCTOR_SUMMARY` dùng dữ kiện của ca để tạo tóm tắt riêng cho bác sĩ, với bản tóm tắt dự phòng từ dữ liệu sẵn có khi cần. |
| Agent 3 — Safety | Bộ kiểm tra Python theo quy tắc ở cổng phát hành. Đọc ca hiện hành, facts, bản nháp và bằng chứng đã rà. Kiểm tra trạng thái ca, căn cứ, mệnh đề và các điều kiện an toàn. Quyết định có cho hiển thị nguyên bản đã xét hay không, hoặc chặn/điều hướng. Bước đọc ngữ nghĩa bằng LLM nằm ở Agent 2, người duyệt lâm sàng là bác sĩ ở luồng bàn giao. |

Đây là điều phối nhiều bước theo graph và routing Python. LLM trả cấu trúc JSON theo schema, còn code chọn nhánh, cấp dữ liệu và gọi tool. ReAct, vòng lặp tự chọn công cụ của LLM và provider-native function calling: Chưa có trong repo. [Core requirements](../src/medical_chatbot/requirements/satisfaction.py) · [Agent 2](../src/medical_chatbot/agents/consultation/evaluator.py) · [Agent 3](../src/medical_chatbot/agents/safety/checker.py)

### RAG và cơ sở tri thức

| Bước | Cách triển khai |
| --- | --- |
| Nguồn | PDF y khoa do dự án đưa vào `rag/data/pdf/`, gồm nhóm tài liệu hướng dẫn chuyên môn, quy trình và tài liệu thăm khám. Bài cẩm nang công khai nằm trong danh mục website, pipeline RAG không lấy bảng bài viết đó làm nguồn. Tavily bổ sung tài liệu web lúc truy vấn Agent 2. |
| PDF → Markdown | `rag.extract` phân tích bố cục qua Docling, có EasyOCR cho lớp chữ thiếu/lỗi, phối hợp pdfplumber với bảng theo cấu hình mặc định. Hàm layout xử lý thứ tự đọc theo cột, hàng/ô gộp và liên kết phần bảng tiếp trang khi đủ tín hiệu. Markdown lưu dấu trang, mục và metadata bảng để đối chiếu. |
| Chunking | `rag.chunk` giữ ngữ cảnh tiêu đề và ranh giới đoạn, câu, danh sách, hàng bảng. MarkdownIt dùng nhận diện cấu trúc Markdown, NLTK hỗ trợ ngắt câu, tiktoken `cl100k_base` dùng tính ngân sách mục tiêu 1.200 token. `section_id`, `heading_path`, số trang, dòng và số thứ tự phần hỗ trợ nối lại mục. Khối quá dài khó chia được đánh dấu `needs_review`. |
| Embedding và upload | `rag.embed` mã hóa đoạn bằng BGE-M3 dense đã chuẩn hóa, 1.024 chiều, chạy CPU/CUDA cục bộ. Có tái dùng vector nếu nội dung/model phù hợp. `rag.upload` kiểm tra đầu vào, bulk upsert theo `chunk_id` và hỗ trợ `--sync` để dọn phiên bản lỗi thời của tài liệu phải đồng bộ. |
| Truy xuất và rerank | Encode query bằng BGE-M3, `$vectorSearch` trên `embedding` (`rag_vector_index`, cosine theo hướng dẫn cấu hình Atlas), lấy tập ứng viên rộng, bỏ kết quả chỉ có tiêu đề hoặc trùng lặp, rerank bằng BGE CrossEncoder. Bổ sung đoạn liền mục theo `section_id` và kiểm tra hash/độ phủ. Tích hợp trả tối đa 5 kết quả mặc định, phần ngữ cảnh mở rộng theo ngân sách tổng 4.000 token. BM25 kết hợp dense retrieval: Chưa có trong repo. |
| Bằng chứng | `chunk_id`, `text`, `source`, `pages`, `heading_path` là dữ liệu giao cho tầng agent. Một phần kết luận chỉ gắn nguồn thực sự dùng và có thể hiển thị tên, trang/mục hoặc URL. `score` và `rerank_score` phục vụ xếp hạng, có ý nghĩa khác với độ chắc chắn lâm sàng. |

Workspace có 13 tệp dữ liệu ở mỗi thư mục `pdf`, `markdown`, `chunks` và `embeddings` tại thời điểm đọc. Ví dụ tên PDF cục bộ gồm `3375_QD-BYT_679213.pdf`, `5333_QD-BYT_460210.pdf` và `Bang-kiem-LS-DH.pdf`. Số tệp cục bộ chưa xác nhận số tài liệu hoặc số vector đang được Atlas index. Các tệp dữ liệu xử lý lớn nằm ngoài nguồn Git được theo dõi. Chưa có trong repo báo cáo đối chiếu độ chính xác bảng và nội dung cho toàn bộ corpus. [Các lệnh RAG](../README.md#pdf-preparation-docling-to-markdown) · [Extract](../rag/extract.py) · [Chunk](../rag/chunk.py) · [Embed](../rag/embed.py) · [Upload](../rag/upload.py) · [Search](../rag/search.py)

### Tools và hàm điều phối chính

| Công cụ/hàm | Agent sử dụng | Input chính | Output và điều kiện |
| --- | --- | --- | --- |
| Sàng lọc nguy cơ | 1 | Tin mới và ngữ cảnh có liên quan | `RiskResult` gồm nguồn, trạng thái đánh giá, tín hiệu, mức khẩn và lỗi. Trạng thái chưa đánh giá/lỗi được biểu diễn riêng. |
| Trích xuất và hợp nhất ca | 1 | Tin mới, ca, yêu cầu trước, facts/mâu thuẫn liên quan | `InputProcessorOutput`, facts hợp lệ, dữ kiện chờ xác nhận, thay đổi theo thời gian hoặc mâu thuẫn. Nguồn fact trỏ tới tin nhắn. |
| Chọn yêu cầu và sinh câu hỏi | 1, kể cả theo yêu cầu Agent 2 | Các requirements theo ca, lịch sử hỏi, dữ kiện và nguồn khi câu hỏi có tính chuyên môn | Câu hỏi tiếng Việt và requirements đã hỏi. Lỗi sinh câu hỏi đi qua luồng retry/thông báo hoặc bàn giao theo trường hợp. |
| `atlas_search` và lớp tích hợp RAG | 1 và 2 | Query từ triệu chứng, mục tiêu, nhóm người bệnh và dữ kiện có ích | Danh sách đoạn và metadata, sau đó thành `RagResult`. Agent 1 chỉ gọi khi cần bằng chứng đặt câu hỏi chuyên môn và vượt điều kiện đầu vào. Thiếu nguồn phù hợp hoặc lỗi thì xử lý theo luồng an toàn, không bịa câu hỏi chuyên môn. Agent 2 tra Atlas trước để đánh giá ca. |
| Trích từ khóa và viết truy vấn | 2 cho web fallback | Ca, mục tiêu tìm, dữ kiện phân biệt, từ khóa giữ ngữ nghĩa | Cụm từ trọng tâm và truy vấn gọn. Code có phương án dự phòng nếu output từ model không đạt. |
| `tavily_search` | 2 | Query, `top_k`, danh sách domain, API key | Kết quả web dạng nội dung Markdown, URL, tiêu đề và khóa nguồn. Dùng `advanced`, lọc hostname và trùng URL, lấy tối đa số kết quả cần. Kích hoạt khi Atlas thiếu bằng chứng/lỗi hoặc Agent 2 cần truy vấn bổ sung có mục tiêu. |
| Đánh giá bằng chứng và rà kết luận | 2 | Case/facts, requirements, các đoạn nguồn và bản nháp | Xác định nguồn áp dụng, dữ kiện có thể đổi hướng xử trí, bằng chứng bổ sung, bản nháp và hồ sơ rà mệnh đề. |
| Kiểm tra phát hành | 3 | Đầu vào ca hiện hành, bản nháp và đánh dấu rà soát nguồn | `SafetyCheck` và quyết định phát hành/chặn/bàn giao theo ngữ cảnh. |
| Ghi yêu cầu bác sĩ | Backend theo kết quả Agent 1/2 | `conversation_id`, `case_id`, nguồn/yêu cầu gặp bác sĩ hoặc cảnh báo, thời điểm | Bản ghi hàng đợi/thông báo có chống trùng. Bác sĩ thao tác tiếp nhận trong workspace. |

Các ví dụ trong danh sách miền mặc định của Tavily gồm `moh.gov.vn`, `kcb.vn`, `who.int`, `cdc.gov`, `nhs.uk`, `nice.org.uk` và `medlineplus.gov`. Backend kiểm tra lại hostname của kết quả, loại các host lưu trữ CDC trong danh sách chặn và lọc tài liệu nhi khoa khi ca đã xác định là người lớn. Đối với intake, model có thể dùng những đoạn đã truy xuất để đề xuất câu hỏi; với consultation, adapter giao tập đoạn đủ điều kiện cho Agent 2 tự đánh giá. [RAG adapter](../src/medical_chatbot/rag.py)

Đặt lịch, đổi lịch, duyệt lịch, tiếp nhận và gửi tin của bác sĩ dùng các API do người dùng có quyền thao tác. Chưa có trong repo tool để LLM tự đặt lịch hoặc tự gửi thông báo ra ngoài hệ thống. [RAG adapter](../src/medical_chatbot/rag.py) · [Tạo câu hỏi](../src/medical_chatbot/agents/intake/question_generator.py) · [Điều phối đánh giá](../src/medical_chatbot/agents/consultation/evaluator.py) · [Tạo thông báo](../../backend/src/medcare_backend/api.py) · [Lịch khám](../../backend/src/medcare_backend/clinic_api.py)

### Bộ nhớ và quản lý ngữ cảnh

- **Trong một hội thoại** — `Conversation` có messages và `ClinicalState` gồm `patient_info`, `medical_history`, `current_case_id`, `cases`. `Fact` giữ loại field, trạng thái, giá trị, tin nhắn nguồn và ca đích. `IntakeSession` giữ facts, conflict, dữ kiện chờ, nguy cơ theo ca và dữ liệu phục hồi câu hỏi. Cấu trúc bệnh sử và trạng thái chạy graph được mô hình hóa riêng, API dựng lại session theo `conversation_id` khi có lượt mới.
- **Qua nhiều lượt và phiên đăng nhập** — MongoDB có projections cho hội thoại, message, facts và bản version được tham chiếu từ snapshot, giúp đọc lại kết quả cũ và tránh nhúng toàn bộ bản sao ở nhiều nơi. Hồ sơ dài hạn có thông tin tự khai, lịch sử facts/tư vấn đã phát hành và bàn giao bác sĩ xác nhận. Bác sĩ truy cập hồ sơ thông qua ca và điều kiện phân quyền. Lưu hồ sơ dài hạn và nạp toàn bộ hồ sơ vào prompt là hai việc khác nhau. Nội dung gửi cho model do từng agent chọn từ ca, hội thoại và tập bằng chứng hiện hành. Chưa có trong repo vector memory cá nhân xuyên các cuộc hội thoại.

[Clinical state](../src/medical_chatbot/schemas/clinical_state.py) · [Fact](../src/medical_chatbot/schemas/facts.py) · [Graph state](../src/medical_chatbot/graph/state.py) · [Lịch sử sức khỏe](../../backend/src/medcare_backend/health_profile.py) · [Lưu phiên Atlas](../../backend/src/medcare_backend/mongo_storage.py)

### Prompt Engineering và guardrails

- **Prompt theo vai trò** — Risk prompt phân biệt yêu cầu gặp bác sĩ và dấu hiệu nguy hiểm. Extraction prompt tách dữ kiện trong tin mới, gắn case và nguồn, cho phép câu trả lời lệch câu hỏi vẫn đóng góp facts. Question prompt diễn đạt tự nhiên bằng tiếng Việt, giới hạn số yêu cầu, hỏi đúng trường và tránh hỏi lặp dữ kiện đã có. Agent 2 có prompt riêng cho đánh giá mức đủ bằng chứng, soạn nhận định và rà mệnh đề. Phần tóm tắt bác sĩ là chế độ khác với nhận định cho người bệnh.
- **Kiểm tra dữ kiện và nguồn** — Validate JSON bằng Pydantic, đối chiếu trích dẫn với ID thực, kiểm tra đúng ca/người bệnh/ngữ cảnh, kiểm soát claim-level sau bước model rà nguồn, ghi rõ mức bất định. `ABSENT`, `UNCERTAIN`, chưa ghi nhận, xung đột và lỗi xử lý có cách biểu diễn riêng. Căn cứ triệu chứng do người bệnh khai và căn cứ chuyên môn từ tài liệu được truy vết riêng.
- **Kiểm soát phát hành** — Kiểm tra rủi ro hiện tại, tính đầy đủ của claims và sự khớp của bản nháp đã duyệt. Code có nhánh giữ chờ, hỏi thêm, thử lại hoặc gửi bác sĩ khi điều kiện kết luận chưa đạt. Cảnh báo nguy hiểm được duy trì đến khi bác sĩ thực hiện thao tác xóa, các lượt AI trong thời gian chờ có thể đi kèm cảnh báo. Quyền đọc tóm tắt nhạy cảm được giới hạn theo endpoint và vai trò.
- **Giới hạn kiểm soát** — Prompt có giới hạn phạm vi y khoa, ràng buộc theo tài liệu và hạn chế lời khuyên điều trị thiếu căn cứ. Bộ kiểm duyệt nội dung tổng quát độc lập, phát hiện PII trước mọi API call, red-team chống prompt injection và điều chỉnh prompt/model trong admin: Chưa có trong repo.

[Prompt extraction](../src/medical_chatbot/agents/intake/input_processor.py) · [Prompt risk](../src/medical_chatbot/agents/intake/risk_assessor.py) · [Prompt hỏi](../src/medical_chatbot/agents/intake/question_generator.py) · [Prompt và rà nguồn Agent 2](../src/medical_chatbot/agents/consultation/evaluator.py) · [Checker](../src/medical_chatbot/agents/safety/checker.py)

## 5. Danh sách chức năng cốt lõi (Phiên bản MVP)

Các chức năng dưới đây đã có đường đi trong mã nguồn. Việc mở lịch bác sĩ, công bố nội dung và sử dụng provider thật còn phụ thuộc dữ liệu và cấu hình triển khai.

| Phân hệ | Chức năng có trong code |
| --- | --- |
| Công khai | Trang chủ, danh sách/chi tiết chuyên khoa, danh sách và hồ sơ bác sĩ, tìm theo tên/lĩnh vực và lọc chuyên khoa, lọc người đã mở đặt lịch, danh sách/chi tiết bài cẩm nang theo chủ đề và nguồn tham khảo. Đăng ký người bệnh, đăng nhập chung, đăng xuất. Seed danh mục có chuyên khoa, hồ sơ bác sĩ mẫu và bài đọc. |
| Người bệnh — hồ sơ | Sau khi tạo tài khoản hoặc khi hồ sơ chưa đủ trường bắt buộc, luồng web đưa người bệnh đến `/ho-so`. Mục thông tin cá nhân yêu cầu tên, ngày sinh, giới tính và điện thoại. Có trường bệnh nền, dị ứng, thuốc đang dùng. Xem lịch sử sức khỏe theo ca với thông tin đã ghi nhận, nhận định AI đã phát hành và nội dung bác sĩ xác nhận theo dữ liệu hiện có. |
| Người bệnh — tư vấn | Tạo và mở lại hội thoại của chính mình, xem lịch sử, gửi/gửi lại tin, nhận câu hỏi theo dữ kiện, yêu cầu gặp bác sĩ, nhận cảnh báo, trao đổi trong thời gian chờ và xem tư vấn có nguồn sau khi đạt điều kiện. Nhắn trực tiếp với bác sĩ trong ca đã tiếp nhận. |
| Người bệnh — lịch | Tìm lịch theo chuyên khoa và bác sĩ, chọn khung giờ hoặc để phòng khám phân công, nhập tên/điện thoại/lý do, theo dõi mã và trạng thái lịch, đếm ngược hạn xác nhận, đổi lịch hoặc hủy theo điều kiện. |
| Bác sĩ — ca và hồ sơ | Danh sách chờ tiếp nhận, ca đang phụ trách và ca đã xử lý. Hàng chờ hiển thị từ mới đến cũ theo API. Có thao tác nhận ca, xem trao đổi/tóm tắt/thông tin cần làm rõ/hồ sơ sức khỏe theo quyền, nhắn tin và xóa cảnh báo khi phù hợp. Tạo bản bàn giao, kiểm tra/sửa nội dung rồi xác nhận trả về AI hoặc kết thúc ca. |
| Bác sĩ — lịch | Xem lịch được phân công, xác nhận hoặc hủy theo quyền và trạng thái. |
| Admin | Tổng quan tài khoản, tìm/lọc và tạo tài khoản theo vai trò. Quản lý danh mục công bố gồm chuyên khoa, bác sĩ, ngày/giờ khám và bài viết. Xem và xử lý lịch theo quyền. Tra cứu hội thoại, tin nhắn, thông tin/tài liệu liên quan đến đánh giá, thông báo và bàn giao. |

Quy tắc đáng chú ý của đặt lịch gồm đặt trong cửa sổ 30 ngày, giờ Việt Nam UTC+7, kiểm tra khung giờ và ngày ngoại lệ, chống giữ trùng cùng bác sĩ hoặc cùng người bệnh. Nếu người bệnh chọn để phòng khám phân công, backend chọn bác sĩ phù hợp đầu tiên còn chỗ theo danh mục. Hạn xác nhận là thời điểm sớm hơn giữa sau 24 giờ và giờ bắt đầu khám. Trạng thái quá hạn được xử lý khi backend đọc hoặc thao tác lịch. Repo có dữ liệu lịch minh họa tùy cấu hình và có đường lập lịch với tài khoản `DOCTOR` đã công bố.

Đánh giá phản hồi bằng nút thích/không thích, thanh toán, SMS/email/push, quản trị tài liệu RAG từ UI, dashboard số lượt chat theo thời gian và giao diện quản trị prompt/model: Chưa có trong repo. Frontend hiện tại đã bỏ mục mô hình ML. Backend còn mount nhóm `/research/models/*` cũ dành cho admin, nằm ngoài chatbot MVP và ngoài phạm vi thẩm định ML của báo cáo.

[Auth và hồ sơ](../../web/src/features/auth) · [Danh mục](../../web/src/features/clinic) · [Bác sĩ](../../web/src/features/doctor) · [Admin](../../web/src/features/admin) · [Nghiệp vụ phòng khám](../../backend/src/medcare_backend/clinic_api.py) · [Seed danh mục](../../backend/src/medcare_backend/seed_clinic.py) · [Route nghiên cứu còn tồn tại](../../backend/src/medcare_backend/research_api.py)

## 6. Thiết kế Cơ sở dữ liệu & Danh sách API

### MongoDB collections và schema logic

Kho MongoDB ứng dụng dùng định danh `_id` mã hóa từ namespace và khóa của nhiều loại record, cùng các trường `namespace`, `version`, `value` và `conversation_id` khi thích hợp. Các projection và RAG chunks có cấu trúc theo nghiệp vụ. Bảng sau liệt kê 16 collection vật lý được mã nguồn sử dụng, tính cả `rag_chunks`. Các dòng trong cột “Quan hệ và trường chính” dùng tên trường ở cấp nghiệp vụ, một số nằm trong `value`.

| Collection | Quan hệ và trường chính |
| --- | --- |
| `auth_users` | Khóa email chuẩn hóa, `id`, `name`, `role`, mật khẩu băm và salt. `id` liên kết tới người bệnh, bác sĩ và lịch. |
| `auth_sessions` | Khóa SHA-256 của token phiên, email tham chiếu tài khoản, thời gian hết hạn và trạng thái thu hồi. |
| `auth_login_limits` | Khóa theo thông tin đăng nhập và nguồn request, `failures`, `until` để chặn thử lặp. |
| `patient_profiles` | Khóa `patient_id`, `name`, `birth_date`, `sex`, `phone`, `conditions`, `allergies`, `medications`, `revision`. Email hiển thị lấy từ tài khoản. |
| `clinic_catalog` | Bản công bố `published`, `revision`, `specialties`, `doctors`, `articles`, hồ sơ mẫu và lịch mẫu tùy chọn. Chuyên khoa dùng slug, bác sĩ công bố được nối qua email với `auth_users`. Có khóa nội bộ điều phối đồng thời cho thao tác lịch. |
| `appointments` | `id`, mã lịch, `patient_id`, `doctor_id`, chuyên khoa, ngày giờ, thông tin liên hệ/lý do, `status`, hạn xác nhận, các mốc thời gian, giá/địa điểm nếu được cấu hình. |
| `appointment_slots` | Khóa ghép người giữ slot (bác sĩ hoặc người bệnh), ngày, giờ. Giá trị là `appointment_id` hoặc `null` khi giải phóng. |
| `appointment_requests` | Khóa theo người bệnh và `request_id`, giữ ID lịch và fingerprint để chống xử lý trùng. |
| `sessions` | Snapshot hiện hành theo `conversation_id`. Chứa clinical state của các ca và trạng thái intake, tham chiếu versions của message/fact, conflicts, pending, risk, dữ liệu thử lại và bàn giao liên quan. |
| `turns` | Nhiều namespace nghiệp vụ, xem bảng bên dưới. Liên kết với hội thoại, ca hoặc lượt qua khóa/`conversation_id`. |
| `conversations` | Projection hội thoại, `conversation_id`, `patient_id`, thời gian tạo/cập nhật và trạng thái ca phục vụ danh sách. |
| `messages` | Projection tin nhắn hiện hành, `conversation_id`, `message_id`, `sequence`, `role`, `content`, `timestamp`, các `case_ids`, metadata câu hỏi và tác giả khi có. |
| `facts` | Projection fact hiện hành, `conversation_id`, `fact_id`, `field`, `key`, `status`, `value`, nguồn tin nhắn và ca đích. |
| `message_versions` | Phiên bản tin nhắn dùng làm tham chiếu trong các snapshot. Gắn hội thoại và bản nội dung của message. |
| `fact_versions` | Phiên bản fact gắn hội thoại, dùng dựng lại bản kết quả/snapshot mà không ghi đè ý nghĩa lịch sử. |
| `rag_chunks` | `_id` bằng `chunk_id`, `text`, `embedding`, model/revision, `document_id`, `source`, `source_sha256`, metadata trang/dòng/mục, thứ tự và số phần của section. Chỉ mục vector hỗ trợ nearest-neighbor search. |

| Namespace trong `turns` | Nội dung |
| --- | --- |
| `conversation_owners` | `conversation_id` → chủ sở hữu `patient_id`. |
| `replies`, `before_turns` | Kết quả idempotent và snapshot trước lượt. |
| `retry_counts`, `retry_replies` | Số lần thử và cache kết quả retry theo lượt/định danh request. |
| `consultation_replies`, `patient_consultation_replies` | Kết quả Agent 2/3, tách bản có thể dùng cho hiển thị người bệnh khỏi kết quả điều phối nội bộ. |
| `doctor_notifications`, `doctor_summaries`, `doctor_summary_flags` | Yêu cầu tiếp nhận hoặc cảnh báo, tóm tắt nội bộ theo ca và cờ chế độ tóm tắt. |
| `doctor_handoff_drafts` | Dữ liệu bản nháp bàn giao, phiên chụp dữ liệu liên quan, thời điểm xác nhận. Bàn giao đã duyệt được ghi vào ca. |
| `health_assessments` | Đánh giá đã lưu theo hội thoại/ca, gồm message, văn bản, thời điểm và nguồn. |

### Quan hệ và nhất quán

- Một `PATIENT` sở hữu nhiều `Conversation`. Một hội thoại có nhiều `Message` và `ClinicalCase`. `case_id` định danh ca lồng trong `ClinicalState`. Fact trỏ về tin nguồn và có thể thuộc ca hoặc dữ kiện cấp người bệnh. Ca gắn bác sĩ tiếp nhận/đang phụ trách và lịch sử bàn giao nếu có. Một lịch nối người bệnh, bác sĩ, chuyên khoa và các slot giữ chỗ.
- MongoDB có unique index `(conversation_id, message_id)`, `(conversation_id, sequence)` và `(conversation_id, fact_id)`, index theo chủ sở hữu/thời gian và lịch theo trạng thái/hạn. Version check và transaction bảo vệ các cập nhật nhiều record. Các liên kết được ràng buộc ở tầng ứng dụng và index. Foreign key kiểu SQL: Chưa có trong schema này.
- SQLite sử dụng **một bảng vật lý** `agent_data(namespace TEXT, key TEXT, value TEXT, PRIMARY KEY(namespace, key))`. Namespace dùng cho các loại record logic, dữ liệu được mã hóa JSON. Các collection projection Atlas không phải các bảng SQLite riêng. Cơ sở dữ liệu ứng dụng và vector search có thể dùng cùng database Atlas, vẫn tách collection và luồng truy vấn.

[Atlas storage](../../backend/src/medcare_backend/mongo_storage.py) · [SQLite storage](../../backend/src/medcare_backend/storage.py) · [Models hồ sơ](../../backend/src/medcare_backend/health_profile.py) · [Models lịch/danh mục](../../backend/src/medcare_backend/clinic_api.py) · [Upload và index RAG](../rag/upload.py)

### Các endpoint chính

Đường dẫn dưới đây là route FastAPI. Khi dùng web, frontend gọi qua tiền tố proxy `/api`.

| Method | Endpoint | Chức năng và quyền |
| --- | --- | --- |
| `GET` | `/health` | Trạng thái tiến trình/storage, hiển thị cờ `clinical_validation`. |
| `POST` | `/auth/register`, `/auth/login`, `/auth/logout` | Đăng ký người bệnh, đăng nhập chung và thu hồi phiên đăng xuất. |
| `GET` | `/auth/session` | Phiên hiện tại, thông tin tài khoản và yêu cầu hoàn tất hồ sơ khi có. |
| `GET` | `/auth/doctor-access`, `/auth/admin-access` | Kiểm tra quyền truy cập theo vai trò. |
| `GET`, `POST` | `/auth/accounts` | Admin liệt kê/lọc hoặc tạo tài khoản. |
| `GET`, `POST` | `/conversations` | Người bệnh liệt kê các hội thoại của mình hoặc tạo hội thoại. |
| `GET` | `/conversations/{conversation_id}` | Xem snapshot hội thoại thuộc quyền sở hữu. |
| `GET`, `POST` | `/conversations/{conversation_id}/messages` | Đọc lịch sử hoặc gửi một lượt để Agent 1/bác sĩ tiếp nhận theo trạng thái. |
| `POST` | `/conversations/{conversation_id}/messages/{message_id}/retry` | Thử lại lượt/operation có thể phục hồi theo điều kiện. |
| `POST` | `/conversations/{conversation_id}/consultation` | Kích hoạt Agent 2 và cổng Agent 3, hoặc xử lý luồng tóm tắt bác sĩ. |
| `GET`, `PUT` | `/health-profile` | Người bệnh đọc/cập nhật hồ sơ. |
| `GET` | `/health-profile/history` | Lịch sử sức khỏe phân trang. |
| `GET` | `/clinic/catalog` | Đọc danh mục phòng khám công bố. |
| `GET`, `PUT` | `/admin/clinic` | Admin đọc/cập nhật danh mục, có kiểm tra revision. |
| `GET` | `/appointments/availability`, `/appointments/next` | Tra khung giờ và lịch còn chỗ gần nhất. |
| `GET`, `POST` | `/appointments` | Liệt kê lịch theo quyền hoặc tạo yêu cầu đặt lịch. |
| `POST` | `/appointments/{appointment_id}/reschedule` | Đổi khung giờ theo quyền và trạng thái. |
| `POST` | `/appointments/{appointment_id}/confirm`, `/appointments/{appointment_id}/cancel` | Xác nhận/hủy theo quyền qua route có tham số `action`. |
| `GET` | `/doctor/notifications`, `/doctor/conversations/{conversation_id}` | Hàng đợi/thông báo và hội thoại bác sĩ được phép xem. |
| `GET` | `/doctor/conversations/{conversation_id}/cases/{case_id}/summary`, `/doctor/conversations/{conversation_id}/cases/{case_id}/health-profile` | Tóm tắt và hồ sơ sức khỏe phục vụ ca. |
| `POST` | `/doctor/conversations/{conversation_id}/cases/{case_id}/accept`, `/doctor/conversations/{conversation_id}/cases/{case_id}/messages` | Tiếp nhận ca hoặc gửi tin nhắn bác sĩ. |
| `POST` | `/doctor/conversations/{conversation_id}/cases/{case_id}/clear-danger` | Bác sĩ có quyền xóa cờ nguy hiểm. |
| `POST` | `/doctor/conversations/{conversation_id}/cases/{case_id}/handoff-draft`, `/doctor/conversations/{conversation_id}/cases/{case_id}/handoff` | Lập bản nháp và xác nhận bàn giao. |
| `GET` | `/admin/conversations` | Tra danh sách hội thoại theo điều kiện và phân trang. |
| `GET` | `/admin/conversations/{conversation_id}`, `/admin/conversations/{conversation_id}/messages`, `/admin/conversations/{conversation_id}/handoffs` | Chi tiết ca, lịch sử tin nhắn và lịch sử bàn giao. |
| `GET`, `POST` | `/research/models/{disease}/{tier}` | Route admin kế thừa còn được mount ở backend. Web hiện không có trang tương ứng. |

[FastAPI](../../backend/src/medcare_backend/api.py) · [Auth routes](../../backend/src/medcare_backend/auth.py) · [Hồ sơ](../../backend/src/medcare_backend/health_profile.py) · [Phòng khám/lịch hẹn](../../backend/src/medcare_backend/clinic_api.py) · [Doctor routes](../../backend/src/medcare_backend/doctor_api.py) · [Admin routes](../../backend/src/medcare_backend/admin_api.py)

## 7. Dữ liệu phục vụ Đánh giá & Mô hình kinh doanh (Cho Chương 4)

### Kiểm thử và bằng chứng

| Lớp kiểm thử | Nội dung kiểm tra và phạm vi kết luận |
| --- | --- |
| `tests/unit/` | Schema, state merger, conflict, requirements, từng agent, safety gate, toàn luồng kỹ thuật, auth, bác sĩ, booking, extract/chunk/embed/upload/search/RAG. Nhiều test gọi HTTP bằng `TestClient` và thay thế provider bằng fixture có đầu ra kiểm soát được. Đây là bằng chứng hồi quy và logic định tuyến. |
| `tests/integration/` | Atlas thật cho khởi động lại, snapshot, transaction/idempotency, concurrency và bàn giao. Agent 2 live và Docling live có điều kiện bật riêng. Các nhóm opt-in cần dịch vụ/dữ liệu/môi trường tương ứng. |
| `web/tests/` | Playwright chạy trên viewport desktop và mobile, có kiểm tra accessibility ở các trang chính, đăng nhập, quyền admin, hội thoại, bàn giao bác sĩ và đặt lịch. Các kịch bản chính dùng route mock; kết quả xác nhận hành vi giao diện và hợp đồng API ở fixture. |
| `scripts/test_api_real_vi.py`, `scripts/test_api_full_flow_vi.py` | Tái chạy tình huống tiếng Việt qua API. Script `real` dành cho kiểm tra API có provider thật, script `full_flow` có đầu ra provider giả lập để kiểm tra định tuyến. `docs/` lưu transcript/summary của một số lần thử. |
| Baseline cho khóa luận | Chưa có trong repo tập ca chuẩn được bác sĩ gán nhãn độc lập, protocol hội đồng chuyên môn, benchmark thống kê về chất lượng tư vấn, báo động sai và sai sót, điểm retrieval (như recall@k/nDCG), hoặc p50/p95 đủ mẫu. `/health` khai báo `clinical_validation: false`. |

Lần khảo sát này, pytest ghi nhận **649 đạt, 16 bỏ qua**. Các nhóm bị bỏ qua là Gemini/consultation live, Atlas live và Docling live dùng cờ opt-in. Playwright ghi nhận **42 đạt** trên desktop/mobile. Log Vite có báo `ECONNREFUSED` cho một số request chạy ngoài mock khi backend cổng `8000` không bật, vì vậy con số này dùng cho kiểm thử trình duyệt theo cấu hình bộ test. Lệnh `npm run build` hoàn thành. Lần khảo sát không gọi lại Gemini, Groq, Atlas hoặc Tavily thật. [Tests Python](../tests) · [Tests Playwright](../../web/tests) · [Config Playwright](../../web/playwright.config.ts) · [Chạy API tiếng Việt](../scripts/test_api_real_vi.py)

Báo cáo đợt nghiệm thu ngày 12/12/2026 ghi **572 đạt, 15 bỏ qua** ở bộ tự động tại thời điểm đó, cùng **6 test Atlas thật đạt** cho phạm vi persistence. Báo cáo đó ghi một probe Gemini gặp HTTP `429`, một lần Tavily trả 5 kết quả trong 3,42 giây, và một truy vấn Atlas hoàn thành sau khoảng 313,93 giây tính từ khởi động tiến trình. Truy vấn Atlas thứ hai chưa hoàn thành khi dừng probe. Mẫu nhỏ và thời gian Atlas gộp khởi động nên chưa đủ để công bố tốc độ ổn định hoặc độ chính xác của hệ thống. [Báo cáo nghiệm thu có lưu trong repo](acceptance_20261212/summary.json)

### Hiệu năng và cấu phần chi phí

| Thành phần phát sinh chi phí | Chỗ phát sinh | Cơ chế hiện có |
| --- | --- | --- |
| LLM Gemini/Groq | Token vào/ra qua sàng lọc, extraction, tạo câu hỏi, đọc bằng chứng, tổng hợp, rà kết luận và những lần sửa có giới hạn. | Output theo schema, ngân sách token theo tác vụ, giới hạn ngữ cảnh, cổng routing để gọi bước cần thiết. Gemini có retry/backoff và khoảng cách gọi cấu hình được, API lưu kết quả request trùng. |
| Embedding và rerank | CPU/GPU, RAM/VRAM, tải trọng số lần đầu. Lập chỉ mục lại khi tài liệu thay đổi, encode/rerank khi có query. | Embedding chạy local theo batch, có tái dùng vector. Tiến trình cache tài nguyên Atlas/model và metadata heading của Markdown. Chọn tập ứng viên, top-k và giới hạn ngữ cảnh trước khi đưa vào prompt. |
| Atlas | Lưu hội thoại, index và truy vấn, dung lượng vector và dữ liệu phiên bản, mạng và các tính năng theo tầng dịch vụ. | Tách projection, dùng chỉ mục theo quyền lọc, lưu snapshot tham chiếu, upsert theo lô và định danh ổn định. |
| Tavily | Lượt tìm web `advanced` và lần truy vấn bổ sung theo mục tiêu. | Sau Atlas và khi cần, giới hạn kết quả, lọc domain/URL và nội dung phù hợp trước khi đưa cho LLM. |
| Máy chủ và vận hành | Tài nguyên chạy API, phục vụ web tĩnh, TLS/log/backup và công sức cập nhật corpus. | Web tách build tĩnh, CLI tách khâu nhập tài liệu. Các phần cần theo dõi trên lớn hơn vẫn dựa vào triển khai thực tế. |

Gợi ý tính chi phí cho khóa luận: tổng chi phí mỗi lượt bằng chi phí token của các lần gọi LLM cộng truy vấn Atlas/Tavily thực sự kích hoạt và chi phí compute phân bổ. Chi phí theo **mỗi ca tư vấn hoàn tất** cần cộng cả các lượt hỏi thêm, lỗi và retry. Đơn giá, hóa đơn, chi phí trên người dùng, streaming token, semantic response cache dùng chung và A/B giữa các model: Chưa có trong repo. [Adapter LLM](../src/medical_chatbot/agents/intake/question_generator.py) · [RAG runtime](../src/medical_chatbot/rag.py) · [CLI embedding](../rag/embed.py)

### Dữ liệu cho đánh giá sản phẩm và giả thuyết kinh doanh

Các sự kiện có thể khai thác sau khi ẩn danh gồm thời điểm mở hội thoại, lượt hỏi/đáp, yêu cầu bác sĩ, tiếp nhận/bàn giao, trạng thái cuối của tư vấn, nguồn đánh giá và trạng thái lịch. Chỉ số đề xuất gồm tỷ lệ hoàn tất intake, số lượt hỏi thêm, thời gian từ gửi yêu cầu đến bác sĩ tiếp nhận, tỷ lệ lịch được xác nhận, tỷ lệ kết luận bị chặn bởi Agent 3 và chi phí mỗi ca hoàn tất. Cần quy ước mẫu số, phân nhóm ca và đo cả phiên không hoàn tất.

Giả thuyết giá trị là giúp phòng khám giảm việc hỏi lại dữ kiện và hỗ trợ người bệnh tiếp cận dịch vụ đúng quy trình hơn. Có thể khảo sát mô hình B2B cung cấp công cụ hỗ trợ tiếp nhận cho phòng khám và so sánh thao tác của bác sĩ trước/sau khi dùng. Khảo sát thị trường, số người dùng thật, doanh thu, hợp đồng, bảng giá, thanh toán và báo cáo đo tác động: Chưa có trong repo.

## 8. Hạn chế hiện tại & Hướng phát triển (Cho Chương 5)

| Hạn chế quan sát được trong mã nguồn | Hướng nâng cấp đề xuất |
| --- | --- |
| **1. Bằng chứng đánh giá lâm sàng còn thiếu.** Hồi quy kỹ thuật mạnh hơn dữ liệu về độ chính xác y khoa. Case live trong repo là các lần thử riêng lẻ, một số lỗi provider hoặc output. | Xây tập ca giả lập được bác sĩ thẩm định, phân tầng theo độ khẩn và nhóm người bệnh. Ghi riêng độ nhạy nhận cảnh báo, tỷ lệ chuyển bác sĩ nhầm, tỷ lệ bỏ sót câu hỏi và độ phù hợp của tư vấn. Đánh giá mù nội dung đầu ra và công bố đúng phạm vi. |
| **2. Chất lượng tri thức phụ thuộc extraction, corpus và phù hợp ngữ cảnh.** Bảng đa trang có phần nối suy luận, truy xuất dựa dense và rerank. Chưa đo chất lượng toàn bộ PDF và hiệu quả tìm kiếm theo tập chuẩn. | Gắn vòng duyệt bảng, lưu phiên bản và ngày hiệu lực tài liệu, xây bộ query có đoạn chuẩn. Đo recall/nDCG trước khi thử hybrid hoặc thêm lọc theo đối tượng và hiệu lực. |
| **3. Độ trễ và phục hồi theo lượt còn phụ thuộc dịch vụ ngoài.** Có các bước LLM nối tiếp, phản hồi HTTP đồng bộ, cold start mô hình cục bộ và giới hạn Gemini/Tavily. UI cập nhật bằng polling. | Gắn request tracing cho từng stage, log cold/warm và p95. Đưa model dùng lâu dài vào worker hoặc làm ấm khi khởi động nếu có số liệu hỗ trợ. Dùng hàng đợi và trạng thái tiến độ cho tác vụ dài, đặt deadline/retry budget rõ theo từng thao tác. |
| **4. Quản trị dữ liệu nhạy cảm mới ở mức phân quyền ứng dụng.** Có phiên băm, kiểm tra quyền và ownership. Quy trình retention/xóa theo đối tượng, nhật ký bất biến về ai đã đọc hồ sơ và cơ chế kiểm soát dữ liệu đi ra qua provider: Chưa có trong repo. | Thiết kế chính sách dữ liệu, đồng ý và che thông tin nhận dạng tối thiểu trước các bước phù hợp. Ghi audit truy cập, tự động hóa lưu giữ/xóa và kiểm chứng quy trình khôi phục. |
| **5. Vận hành lịch và hàng đợi ở mức MVP.** Quá hạn được cập nhật theo request, thông báo trong ứng dụng dựa trên việc tải lại, phân công lịch theo danh mục; thiếu triển khai/giám sát có thể tái tạo. | Thêm worker/scheduler hết hạn, theo dõi thời gian chờ và phân công theo tiêu chí phòng khám. Bổ sung CI, quản lý bí mật, sao lưu và môi trường staging có dữ liệu thử nghiệm riêng trước khi đánh giá thực địa. |
