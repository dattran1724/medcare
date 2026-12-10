# MedCare Web

Frontend phòng khám minh họa, dùng React, TypeScript và Vite. Chatbot là một tính năng của website. Backend AI giữ tại `../ChatBot`, model ML giữ tại `../ML`.

## Chạy

```powershell
cd D:\2026\MedCare\web
npm.cmd install
npm.cmd run dev
```

Mở http://127.0.0.1:5173. Chạy backend ở terminal khác:

```powershell
cd D:\2026\MedCare\ChatBot
.venv\Scripts\python.exe -m uvicorn medical_chatbot.api:app --host 127.0.0.1 --port 8000
```

Vite proxy `/api` sang `http://127.0.0.1:8000`; đổi `API_TARGET` trong `.env` nếu backend khác địa chỉ. Khóa Groq/Gemini, Tavily và MongoDB chỉ đặt trong `.env` backend. Khi deploy cần reverse proxy `/api`, không dùng `vite preview` làm API proxy.

## Phạm vi hiện tại

- Trang chủ, chuyên khoa, tìm/lọc bác sĩ, chi tiết bác sĩ, cẩm nang và chi tiết bài viết.
- Đặt lịch, hủy lịch, xác nhận lịch ở giao diện bác sĩ: **demo, lưu sessionStorage trong cùng tab**. Chưa có backend lịch hẹn, đăng nhập hoặc phân quyền.
- Hồ sơ sức khỏe: **demo**, chưa tự đồng bộ clinical state chatbot hoặc MongoDB.
- Chat: gọi API backend thật để tạo hội thoại, gửi tin, tải lại, retry lượt thất bại và gọi `/consultation`. Lịch sử nội dung do backend lưu. Danh sách ID hội thoại của tab được lưu sessionStorage.
- Khi Agent 1 trả `PASS_TO_AGENT_2`, người dùng bấm **Tổng hợp thông tin & đánh giá**. Backend xử lý Agent 2 và kiểm tra Agent 3. Frontend hiển thị lịch sử trả về và nguồn tài liệu.
- Cảnh báo nguy hiểm lấy từ backend và được giữ khi provider lỗi; không có nút tắt cảnh báo phía người dùng.
- Yêu cầu bác sĩ được gửi dưới dạng tin nhắn qua chatbot. Web chưa có API thông báo/nhận ca/chat bác sĩ/bàn giao; không mô phỏng việc đã gửi thông báo thành công.
- Trang ML thể hiện chưa kết nối, không sinh điểm nguy cơ giả.
- Mọi bác sĩ, giá dịch vụ và lịch làm việc là dữ liệu giả cho đồ án. Ảnh minh họa Unsplash lưu ở `public/`; font Be Vietnam Pro và Manrope được phục vụ cục bộ qua Fontsource.

Backend hiện không xác thực bệnh nhân. Chỉ chạy local với thông tin giả cho đến khi bổ sung authentication, authorization và backend nghiệp vụ.

## Tổ chức code

`app/`: router và layout. `features/`: chức năng độc lập. `components/`: thành phần UI dùng chung. `lib/`: HTTP client và lưu phiên demo. Route ít dùng được tải khi mở.

## Kiểm tra

```powershell
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

E2E chạy desktop và mobile: tìm bác sĩ, đặt/xác nhận/hủy lịch demo, chat và tổng hợp có nguồn, retry và giữ cảnh báo. API trong E2E được mock theo contract backend; không phải xác nhận chất lượng LLM. Screenshot trang chủ nằm trong `test-results/`.
