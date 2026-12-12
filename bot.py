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
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        if not res.json().get('ok'):
            print(f"[!] Telegram Hatası: {res.text}", flush=True)
    except Exception as e:
        print(f"[!] Telegram Bağlantı Hatası: {e}", flush=True)

def login(page):
    print("[*] Giriş yapılıyor...", flush=True)
    page.goto(f"{BASE_URL}/login/", timeout=60000, wait_until="domcontentloaded")
    time.sleep(3)
    page.fill('input[name="login"]', FORUM_USER)
    page.fill('input[name="password"]', FORUM_PASS)
    try: 
        page.click('button:has-text("Log in")')
    except: 
        page.keyboard.press("Enter")
    time.sleep(5)

def check_threads():
    global seen_posts
    print("[*] Chrome başlatılıyor...", flush=True)
    
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--single-process"]
            )
            context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36")
            page = context.new_page()
            
            # RAM tasarrufu
            page.route("**/*", lambda route: route.abort() if route.request.resource_type in ["image", "media", "font", "stylesheet"] else route.continue_())

            # İlk Giriş
            login(page)

            print("[*] Konu listesine gidiliyor...", flush=True)
            page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
            time.sleep(3)

            thread_links = page.locator('div.structItem-title a').all()
            
            new_found = False

            for link in thread_links:
                try:
                    title = link.inner_text().strip()
                    href = link.get_attribute('href')
                    if not href or "Rules" in title or "MUST READ" in title: continue
                    
                    full_url = BASE_URL + href if href.startswith('/') else href
                    
                    # HAFIZA KONTROLÜ: Eğer bu konu daha önce işlendiyse atla
                    if full_url in seen_posts:
                        continue
                        
                    print(f"[*] Konu açılıyor: {title}", flush=True)
                    page.goto(full_url, timeout=60000, wait_until="domcontentloaded")
                    time.sleep(2)
                    
                    # OTURUM KONTROLÜ (Eğer site bizi atmışsa tekrar giriş yap)
                    if "Your name or email address" in page.content() or "/login/" in page.url:
                        print("[-] Oturum düşmüş, otomatik tekrar giriş yapılıyor...", flush=True)
                        login(page)
                        page.goto(full_url, timeout=60000, wait_until="domcontentloaded")
                        time.sleep(2)

                    try:
                        card_content = page.locator("article.message").first.locator("div.bbWrapper").first.inner_text().strip()
                    except: 
                        card_content = ""

                    if re.search(r'\d{12,19}', card_content) or "CVV" in card_content.upper():
                        clean = '\n'.join([line for line in card_content.split('\n') if line.strip()])
                        msg = f"💳 <b>Card</b>\n\n<pre>{html.escape(clean[:1500])}</pre>"
                        send_telegram(msg)
                        print(f"    -> Telegram'a Gönderildi", flush=True)
                        new_found = True
                    else:
                        print(f"    -> Bu konuda kart yok.", flush=True)
                    
                    # Konuyu hafızaya ekle (İster kart olsun ister olmasın)
                    seen_posts.append(full_url)
                    with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                    
                    # Listeye geri dön
                    page.goto(TARGET_URL, timeout=60000, wait_until="domcontentloaded")
                    time.sleep(random.uniform(6, 10)) # Bekleme süresi
                    
                except Exception as e:
                    print(f"    -> Konu Hatası: {e}", flush=True)
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(3)
            
            if not new_found:
                print("[*] Yeni konu bulunamadı (Hepsi hafızada).", flush=True)

        except Exception as e:
            print(f"[!] Genel Chrome Hatası: {e}", flush=True)
        finally:
            browser.close()

if __name__ == "__main__":
    if not os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, 'w') as f: json.dump([], f)
    with open(SEEN_FILE, 'r') as f: 
        seen_posts = json.load(f)

    threading.Thread(target=run_flask).start()
    print("[*] Bot Başladı...", flush=True)
    while True:
        try:
            check_threads()
        except Exception as e:
            print(f"[!] Döngü Hatası: {e}", flush=True)
        print("[*] 60 saniye bekleniyor...", flush=True)
        time.sleep(60)