1. Copy `.env.example` thành `.env` và điền `OPENAI_API_KEY`:

   ```bash
   cp .env.example .env
   ```

2. Cài môi trường và chạy test để kiểm tra:

   ```bash
   conda activate hai
   ```

   ```bash
   pip install -r requirements.txt && python -m pytest -v
   ```
