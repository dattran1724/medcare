# MedCare Web

Frontend MedCare dùng React, TypeScript và Vite. FastAPI nằm tại `../backend`, các agent và RAG tại `../ChatBot`, mô hình ML tại `../ML`.

## Chạy

```powershell
cd D:\2026\MedCare\web
npm.cmd install
npm.cmd run dev
```

Mở http://127.0.0.1:5173. Sau khi [cài backend](../backend/README.md), chạy API ở terminal khác:

```powershell
cd D:\2026\MedCare\backend
..\ChatBot\.venv\Scripts\python.exe -m uvicorn medcare_backend.api:app --host 127.0.0.1 --port 8000
```

Vite proxy `/api` sang `http://127.0.0.1:8000`; đổi `API_TARGET` trong `.env` của web nếu backend khác địa chỉ. Cấu hình Groq/Gemini, Tavily và MongoDB do backend đọc từ biến môi trường, `backend/.env` hoặc `ChatBot/.env` hiện tại. Khi deploy cần reverse proxy `/api`, không dùng `vite preview` làm API proxy.

## Phạm vi hiện tại

- Các trang chuyên khoa, đội ngũ bác sĩ và cẩm nang đọc nội dung đã công bố từ API. Quản trị viên cập nhật tại `/quan-tri/danh-muc`.
- Đăng ký, đăng nhập, đăng xuất và khôi phục phiên qua API thật. Ba vai trò `PATIENT`, `DOCTOR`, `ADMIN` lấy từ database; đăng nhập chung bằng email/mật khẩu. Phiên 8 giờ bằng cookie HttpOnly, SameSite Strict. Không lưu mật khẩu hoặc token vào localStorage/sessionStorage.
- Admin có layout riêng tại `/quan-tri` để quản lý tài khoản, lịch hẹn, hội thoại và danh mục.
- `/quan-tri/hoi-thoai` cho phép tra cứu hội thoại, xem tin nhắn theo trang, thông tin đã thu thập, đánh giá gần nhất cho người dùng và trạng thái chuyển bác sĩ. Mọi API thuộc `/admin/conversations` đều yêu cầu quyền `ADMIN` và chỉ đọc.
- Lịch hẹn lấy khung giờ còn trống từ backend. Người dùng đặt hoặc hủy lịch của mình, bác sĩ phụ trách và quản trị viên có thể xác nhận.
- Hồ sơ sức khỏe và lịch sử tư vấn đọc từ backend. Dữ liệu tự khai và đánh giá từ hội thoại được hiển thị riêng.
- Chat gọi API để tải danh sách hội thoại theo tài khoản, tạo hội thoại, gửi tin, retry lượt thất bại và gọi `/consultation`.
- Khi Agent 1 trả `PASS_TO_AGENT_2`, người dùng bấm **Tổng hợp thông tin & đánh giá**. Backend xử lý Agent 2 và kiểm tra Agent 3. Frontend hiển thị lịch sử trả về và nguồn tài liệu.
- Cảnh báo nguy hiểm lấy từ backend và được giữ khi provider lỗi; không có nút tắt cảnh báo phía người dùng.
- `/khong-gian-bac-si` là khu vực riêng để xem ca chờ, nhận ca, nhắn tin hai chiều và duyệt bàn giao. Khi đang chờ, người dùng vẫn có thể nhắn AI. Khi bác sĩ đã nhận ca, người dùng nhắn trực tiếp cho bác sĩ trong cùng hội thoại. Admin theo dõi trạng thái yêu cầu trong mục Hội thoại.
- `/quan-tri/mo-hinh-ml` chạy mô hình nghiên cứu trên hàng dữ liệu đã tiền xử lý và loại bỏ định danh. Trang công khai dẫn tới đặt lịch và trao đổi với bác sĩ.
- Danh mục trống cho đến khi quản trị viên công bố dữ liệu phòng khám. Ảnh trang chủ và ảnh minh họa bài viết nằm ở `public/`.

Backend kiểm tra vai trò bác sĩ và admin theo phiên đăng nhập. API quản lý tài khoản `/auth/accounts` yêu cầu `ADMIN`. Các route `/conversations` kiểm tra quyền sở hữu hội thoại theo tài khoản người dùng.

## Tài khoản

- Mọi tài khoản đăng nhập tại `/dang-nhap`, không chọn vai trò. Backend đọc role đã lưu và frontend chuyển tới hồ sơ người dùng, không gian bác sĩ hoặc quản trị.
- Đăng ký công khai `/dang-ky` chỉ tạo `PATIENT`. Bác sĩ do admin cấp tại `/quan-tri/tai-khoan`; không còn mã mời hay đăng ký bác sĩ công khai.
- Tạo admin đầu tiên bằng terminal tại `backend/`:

```powershell
cd D:\2026\MedCare\backend
..\ChatBot\.venv\Scripts\python.exe -m medcare_backend.create_account --email admin@example.com --name "Quản trị MedCare" --role ADMIN
```

Nhập mật khẩu hai lần khi được hỏi; mật khẩu không hiện trên màn hình hoặc tham số dòng lệnh. Không có tài khoản/mật khẩu admin mặc định. Tài khoản bác sĩ cũ vẫn đăng nhập bằng email/mật khẩu như trước.

- Khi deploy HTTPS, đặt `MEDCARE_COOKIE_SECURE=true`. Chạy local HTTP giữ `false`.
- Backend dùng store hiện có: SQLite khi chạy local, hoặc các collection `auth_users`, `auth_sessions`, `auth_login_limits` khi cấu hình Atlas. Chưa có luồng xác minh email, đặt lại mật khẩu hoặc phê duyệt hồ sơ hành nghề.
- Bản ghi cũ chỉ lưu ở trình duyệt không được chuyển thành lịch đã gửi. Hội thoại có chủ sở hữu đã lưu trên backend hiển thị lại khi đăng nhập.

## Tổ chức code

`app/` chứa router và layout. `features/` chứa chức năng. `components/` chứa thành phần chung. `lib/` chứa HTTP client.

## Kiểm tra

```powershell
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

E2E desktop và mobile bao gồm đăng nhập, phân quyền, công bố danh mục, đặt/hủy/xác nhận lịch, tải hội thoại và bàn giao bác sĩ. Playwright mô phỏng phản hồi API. Các test backend kiểm tra dữ liệu và phân quyền tại API.

Kiểm tra API tài khoản bằng store trong bộ nhớ (không gọi LLM/Atlas):

```powershell
cd D:\2026\MedCare\ChatBot
.venv\Scripts\python.exe -m pytest tests/unit/test_auth.py -q -p no:cacheprovider
```
