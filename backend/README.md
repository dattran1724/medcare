# Medcare Backend

FastAPI phục vụ các API tài khoản, quản trị, bác sĩ và hội thoại. Package `medcare_backend` gọi các agent và RAG từ package `medical_chatbot` trong `ChatBot/`.

## Chạy từ thư mục backend

Dùng môi trường Python hiện có của dự án:

```powershell
cd D:\2026\MedCare\backend
uv pip install --python ..\ChatBot\.venv\Scripts\python.exe -e "../ChatBot[gemini,embedding,dev]" -e .
..\ChatBot\.venv\Scripts\python.exe -m uvicorn medcare_backend.api:app --host 127.0.0.1 --port 8000
```

Khi môi trường đã có thư viện chatbot và RAG, chỉ cần cài thêm `-e .` một lần. Nếu tạo môi trường Python mới, có thể cài cả hai package vào cùng môi trường đó.

Backend dùng cấu hình từ biến môi trường, sau đó đến `backend/.env` nếu có, rồi đến `ChatBot/.env` hiện tại. Giữ nguyên `MONGODB_URI` và `MONGODB_DATABASE` để dùng cùng database Atlas. Nếu chạy SQLite, đường dẫn tương đối khi khởi động từ `backend/` vẫn trỏ vào `ChatBot/` để dùng tệp SQLite hiện có. Ví dụ, tệp mặc định là `ChatBot/agent1.sqlite3`.

React tiếp tục gọi `/api` qua Vite và dùng cổng `8000`. Có thể kiểm tra API tại `http://127.0.0.1:8000/docs`.

## Tạo admin đầu tiên

```powershell
..\ChatBot\.venv\Scripts\python.exe -m medcare_backend.create_account --email admin@example.com --name "Quản trị MedCare" --role ADMIN
```

Script hỏi mật khẩu và ghi tài khoản vào cùng database với ứng dụng FastAPI.

## Danh mục phòng khám, lịch hẹn và mô hình

- Lệnh `..\ChatBot\.venv\Scripts\python.exe -m medcare_backend.seed_clinic` thêm dữ liệu khởi đầu cho `clinic_catalog` bằng cấu hình database hiện hành. Lệnh bổ sung chi tiết cho các chuyên khoa khởi đầu thiếu trường này và giữ các trường đã lưu.
- Danh mục hiển thị hồ sơ minh họa khi chưa có hồ sơ bác sĩ công bố. Lịch đặt khám chỉ lấy từ tài khoản bác sĩ có ngày và giờ khám được công bố.
- Trong **Quản trị → Danh mục phòng khám**, công bố chuyên khoa trước, sau đó thêm hồ sơ bằng email của tài khoản bác sĩ đã cấp và chọn ngày, giờ làm việc. Chỉ có hồ sơ đã công bố xuất hiện trên website. Cẩm nang được cập nhật ở cùng mục.
- Người dùng đặt lịch theo khung giờ backend trả về. Hệ thống giữ khung giờ theo bác sĩ khi nhận yêu cầu. Bác sĩ phụ trách hoặc quản trị viên xác nhận trong **Lịch hẹn**. Khi hủy một lịch còn hiệu lực, khung giờ được mở lại.
- Để trình diễn khi chưa có lịch bác sĩ thực tế, chạy `..\ChatBot\.venv\Scripts\python.exe -m medcare_backend.seed_clinic --demo-booking`. Lịch thử nghiệm ở Nội tổng quát dùng hồ sơ minh họa và thông tin người khám mẫu. Admin xác nhận tại **Lịch hẹn** hoặc tắt khung giờ trong **Danh mục phòng khám**. Khi có lịch bác sĩ thực tế, hệ thống chỉ mở các lịch đã công bố.
- **Quản trị → Mô hình ML** dùng các tệp XGBoost trong `../ML/models`. Backend ưu tiên Python tại `../ML/.venv`. Có thể đặt `MEDCARE_ML_PYTHON` và `MEDCARE_ML_MODEL_DIR` nếu triển khai nơi khác. Môi trường ML cần `joblib`, `pandas` và `xgboost`.
- API mô hình chỉ nhận hàng dữ liệu nghiên cứu đã tiền xử lý với bộ cột đúng như tệp mô hình. Chỉ cấu hình đường dẫn tệp mô hình tin cậy của dự án. Kết quả dùng để kiểm thử kỹ thuật, chưa dùng trong quyết định chăm sóc.

## Kiểm tra hồi quy

Chạy bộ test hiện có từ thư mục `ChatBot/` sau khi cài hai package:

```powershell
cd ..\ChatBot
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Các đường dẫn import cũ như `medical_chatbot.api:app` vẫn trỏ đến cùng ứng dụng backend trong môi trường đã cài hai package.
