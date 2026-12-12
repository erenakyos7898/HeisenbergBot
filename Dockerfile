# Playwright'ın resmi, her şeyi hazır Python imajını kullanıyoruz
FROM mcr.microsoft.com/playwright/python:v1.42.0-jammy

# Çalışma dizinini ayarla
WORKDIR /app

# Gereksinimleri kopyala ve kur
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kalan tüm dosyaları kopyala
COPY . .

# Botu çalıştır
CMD ["python", "-u", "bot.py"]