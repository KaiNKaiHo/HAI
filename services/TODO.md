# TODO – Project HAI

## Hiện trạng
- `main.py`: chỉ có `import doenv` (sai chính tả, đúng là `dotenv`).
- `services/send_request.py`: file trống.
- `.env`: có `OPENAI_API_KEY`.

## Việc cần làm

### 1. Thiết lập môi trường
- [ ] Tạo virtualenv (`python -m venv .venv`).
- [ ] Tạo `requirements.txt` với `python-dotenv`, `openai`.
- [ ] Tạo `.gitignore` (bỏ qua `.env`, `.venv/`, `__pycache__/`).
- [ ] Tạo `.env.example` chứa `OPENAI_API_KEY=` (không có giá trị thật).
- [ ] `git init` cho project.

### 2. Sửa `main.py`
- [ ] Sửa `import doenv` → `from dotenv import load_dotenv` và gọi `load_dotenv()`.
- [ ] Kiểm tra `OPENAI_API_KEY` có tồn tại, báo lỗi rõ ràng nếu thiếu.
- [ ] Gọi hàm từ `services/send_request.py` và in kết quả.

### 3. Viết `services/send_request.py`
- [ ] Thêm `services/__init__.py` để import được như package.
- [ ] Viết hàm `send_request(prompt: str) -> str` gọi OpenAI API.
- [ ] Xử lý lỗi: thiếu key, timeout, lỗi mạng, rate limit.
- [ ] Cho phép cấu hình model qua biến môi trường (vd. `OPENAI_MODEL`).

### 4. Hoàn thiện
- [ ] Viết `README.md`: mục đích project, cách cài đặt và chạy.
- [ ] Thêm test cơ bản cho `send_request` (mock API).
