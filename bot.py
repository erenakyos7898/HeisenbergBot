import os
import time
import json
import random
import re
import html
import requests
import threading
import hashlib
from flask import Flask
from playwright.sync_api import sync_playwright

# ================= AYARLAR =================
TELEGRAM_TOKEN = "8758649224:AAGa30dT9RbLvL7BIR7jq1nMfPn6N23zLMY"
TELEGRAM_CHAT_ID = "-1005658571259"
FORUM_USER = "Makalegodon78"
FORUM_PASS = "Pralogorad12321"
BASE_URL = "https://altenens.is"
TARGET_URL = "https://altenens.is/forums/accounts-and-database-dumps.45/"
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
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(f"[!] Telegram Hatası: {e}", flush=True)

# ================= TURSO HTTP API BAĞLANTISI =================
TURSO_HTTP_URL = "https://heisenbergbot-galara543626.aws-eu-central-1.turso.io/v2/pipeline"
TURSO_TOKEN = os.environ.get("TURSO_AUTH_TOKEN", "BURAYA_TOKEN_YAZ")

def db_execute(sql, args=None):
    if args is None: args = []
    headers = {
        "Authorization": f"Bearer {TURSO_TOKEN}",
        "Content-Type": "application/json"
    }
    # Turso HTTP API parametre formatı
    formatted_args = [{"type": "text", "value": str(arg)} for arg in args]
    payload = {
        "requests": [
            {"type": "execute", "stmt": {"sql": sql, "args": formatted_args}},
            {"type": "close"}
        ]
    }
    try:
        res = requests.post(TURSO_HTTP_URL, json=payload, headers=headers, timeout=10)
        if res.status_code == 200:
            return res.json()
        else:
            print(f"[!] DB Hatası: {res.status_code} - {res.text}", flush=True)
            return None
    except Exception as e:
        print(f"[!] DB Bağlantı Hatası: {e}", flush=True)
        return None

# Veritabanı Bağlantı Testi ve Tablo Oluşturma
print("[*] Veritabanına bağlanılıyor (HTTP API)...", flush=True)
test_res = db_execute("CREATE TABLE IF NOT EXISTS sent_cards (card_hash TEXT PRIMARY KEY)")
if test_res:
    print("[+] Turso HTTP Veritabanı Bağlantısı BAŞARILI.", flush=True)
    send_telegram("✅ Bot başlatıldı. Veritabanı bağlantısı başarılı (HTTP).")
else:
    print("[!] Veritabanı Bağlantısı BAŞARISIZ!", flush=True)
    send_telegram("❌ Veritabanı Hatası! Token'ı kontrol et. Bot çalışmayacak.")
# =============================================================

def process_forum():
    if not test_res:
        return

    print("[*] Tarayıcı başlatılıyor...", flush=True)
    browser = None
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=True, 
                timeout=30000, 
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--single-process"]
            )
            
            context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36")
            page = context.new_page()
            page.route("**/*", lambda route: route.abort() if route.request.resource_type in ["image", "media", "font", "stylesheet"] else route.continue_())

            page.goto(f"{BASE_URL}/login/", timeout=30000, wait_until="domcontentloaded")
            page.fill('input[name="login"]', FORUM_USER)
            page.fill('input[name="password"]', FORUM_PASS)
            try: page.click('button:has-text("Log in")', timeout=3000)
            except: page.keyboard.press("Enter")
            time.sleep(4) 

            if "Your name or email address" in page.content() or "/login/" in page.url:
                print("[!] Giriş yapılamadı!", flush=True)
                browser.close()
                return

            print("[+] Giriş Başarılı.", flush=True)
            page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
            time.sleep(1.5)

            threads = page.locator('div.structItem-title a').evaluate_all(
                "elements => elements.slice(0, 5).map(e => ({title: e.innerText, href: e.getAttribute('href')}))"
            )
            threads.reverse() 

            for thread in threads:
                try:
                    title = thread['title'].strip()
                    href = thread['href']
                    
                    if not href or "Rules" in title or "MUST READ" in title: continue
                    full_url = BASE_URL + href if href.startswith('/') else href
                        
                    page.goto(full_url, timeout=30000, wait_until="domcontentloaded")
                    time.sleep(1.5) 

                    card_content = ""
                    try:
                        element = page.locator("div.bbWrapper").first
                        if element.count() > 0:
                            card_content = element.inner_text(timeout=3000).strip()
                    except: pass
                    
                    if not card_content:
                        card_content = page.locator("body").inner_text(timeout=5000)

                    is_card = False
                    if re.search(r'\d{13,19}', card_content): is_card = True 
                    if re.search(r'\d+\|\d+\|\d+', card_content): is_card = True 
                    if re.search(r'(CardNum|CVV|CardExp)', card_content, re.I): is_card = True

                    if is_card:
                        lines = card_content.split('\n')
                        card_lines = [l.strip() for l in lines if re.search(r'\d{4,}', l) or "CVV" in l.upper() or "Card" in l]
                        content = "\n".join(card_lines) if card_lines else card_content
                        
                        card_identity = "".join(re.findall(r'\d+', content))
                        card_hash = hashlib.md5(card_identity.encode('utf-8')).hexdigest()

                        # Veritabanı Kontrolü (HTTP API)
                        res = db_execute("SELECT card_hash FROM sent_cards WHERE card_hash = ?", [card_hash])
                        is_sent = False
                        
                        if res and 'results' in res and len(res['results']) > 0:
                            rows = res['results'][0].get('response', {}).get('result', {}).get('rows', [])
                            if len(rows) > 0:
                                is_sent = True
                                print(f"[-] Kart zaten gönderilmiş. Atlanıyor.", flush=True)

                        if not is_sent:
                            # Kaydet
                            db_execute("INSERT INTO sent_cards (card_hash) VALUES (?)", [card_hash])
                            # Gönder
                            msg = f"💳 <b>Card</b>\n\n<pre>{html.escape(content[:1500])}</pre>"
                            send_telegram(msg)
                            print(f"[+] YENİ Kart Gönderildi ve Kaydedildi: {title}", flush=True)
                    
                    page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    time.sleep(1)
                    
                except Exception as e:
                    try: page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    except: pass
            
            print("[*] Tarama bitti.", flush=True)
        except Exception as e:
            print(f"[!] Hata: {e}", flush=True)
        finally:
            if browser: browser.close()

if __name__ == "__main__":
    threading.Thread(target=run_flask).start()
    
    if test_res:
        print("[*] Bot Başladı.", flush=True)
        while True:
            try:
                process_forum()
            except Exception as e:
                print(f"[!] Döngü Hatası: {e}", flush=True)
            time.sleep(15)
