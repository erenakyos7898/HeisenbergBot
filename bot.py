import os
import time
import json
import random
import re
import html
import requests
import threading
from flask import Flask
from playwright.sync_api import sync_playwright

# ================= AYARLAR =================
TELEGRAM_TOKEN = "8758649224:AAGa30dT9RbLvL7BIR7jq1nMfPn6N23zLMY"
TELEGRAM_CHAT_ID = "-1005658571259"
FORUM_USER = "Makalegodon78"
FORUM_PASS = "Pralogorad12321"

BASE_URL = "https://altenens.is"
TARGET_URL = "https://altenens.is/forums/accounts-and-database-dumps.45/"
SEEN_FILE = "gorulen_kartlar.json"
# ===========================================

app = Flask('')
@app.route('/')
def home(): return "Bot Aktif!"
def run_flask(): 
    # Render'ın atadığı portu kullan, yoksa 10000 kullan
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        if not res.json().get('ok'):
            print(f"[!] Telegram Hatası: {res.text}")
    except Exception as e:
        print(f"[!] Bağlantı Hatası: {e}")

def check_threads():
    global seen_posts
    with sync_playwright() as p:
        print("[*] Chrome başlatılıyor...")
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--single-process"]
        )
        context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36")
        page = context.new_page()

        # RAM tasarrufu için resimleri engelle
        page.route("**/*", lambda route: route.abort() if route.request.resource_type in ["image", "media", "font", "stylesheet"] else route.continue_())

        try:
            print("[*] Giriş yapılıyor...")
            page.goto(f"{BASE_URL}/login/", timeout=60000, wait_until="domcontentloaded")
            time.sleep(3)
            page.fill('input[name="login"]', FORUM_USER)
            page.fill('input[name="password"]', FORUM_PASS)
            try: page.click('button:has-text("Log in")')
            except: page.keyboard.press("Enter")
            time.sleep(5)

            print("[*] Konu listesine gidiliyor...")
            page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
            time.sleep(3)

            thread_links = page.locator('div.structItem-title a').all()
            
            for link in thread_links:
                try:
                    title = link.inner_text().strip()
                    href = link.get_attribute('href')
                    if not href or "Rules" in title or "MUST READ" in title: continue
                    full_url = BASE_URL + href if href.startswith('/') else href
                        
                    print(f"[*] Konu açılıyor: {title}")
                    page.goto(full_url, timeout=60000, wait_until="domcontentloaded")
                    time.sleep(2)
                    
                    try:
                        card_content = page.locator("article.message").first.locator("div.bbWrapper").first.inner_text().strip()
                    except: card_content = ""

                    if re.search(r'\d{12,19}', card_content) or "CVV" in card_content.upper():
                        clean = '\n'.join([line for line in card_content.split('\n') if line.strip()])
                        msg = f"💳 <b>Card</b>\n\n<pre>{html.escape(clean[:1500])}</pre>"
                        send_telegram(msg)
                        print(f"    -> Gönderildi")
                    
                    page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
                    time.sleep(random.uniform(4, 7))
                except Exception as e:
                    print(f"    -> Hata: {e}")
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(3)
        except Exception as e:
            print(f"Genel Hata: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    if not os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, 'w') as f: json.dump([], f)
    with open(SEEN_FILE, 'r') as f: 
        seen_posts = json.load(f)

    threading.Thread(target=run_flask).start()
    print("[*] Bot Başladı...")
    while True:
        try:
            check_threads()
        except Exception as e:
            print(f"Döngü Hatası: {e}")
        time.sleep(60)