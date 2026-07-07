FROM python:3.12-slim

WORKDIR /app

# Bağımlılıklar (katman önbelleği için önce requirements)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Uygulama
COPY . /app/api/

# Root olmayan kullanıcı
RUN useradd -m appuser
USER appuser

EXPOSE 8000

# Container İÇİ port 8000 (host'a yalnızca compose'daki tek port map edilir)
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
