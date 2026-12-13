import os
import time
import json
import random
import re
import html
import requests
import threading
import hashlib
import libsql_client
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

# Turso Veritabanı Bağlantısı
db = None
try:
    db_url = os.environ.get("TURSO_DATABASE_URL")
    db_token = os.environ.get("TURSO_AUTH_TOKEN")
    if db_url and db_token:
        db = libsql_client.create_client_sync(url=db_url, auth_token=db_token)
        db.execute("CREATE TABLE IF NOT EXISTS sent_cards (card_hash TEXT PRIMARY KEY)")
        print("[+] Turso Veritabanına başarıyla bağlanıldı. Kalıcı hafıza AKTİF.", flush=True)
    else:
        print("[!] TURSO URL veya TOKEN eksik! Veritabanı bağlantısı yok, bot çalışmayacak.", flush=True)
except Exception as e:
    print(f"[!] Veritabanı Bağlantı Hatası: {e}", flush=True)

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        return res.json().get('ok', False)
    except Exception as e:
        print(f"[!] Telegram Hatası: {e}", flush=True)
        return False

def process_forum():
    if not db:
        print("[!] Veritabanı yok. İşlem iptal edildi.", flush=True)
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

            print("[*] Giriş yapılıyor...", flush=True)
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

            # SADECE EN YENİ 5 KONUYA BAK
            threads = page.locator('div.structItem-title a').evaluate_all(
                "elements => elements.slice(0, 5).map(e => ({title: e.innerText, href: e.getAttribute('href')}))"
            )
            threads.reverse() # En eskiden en yeniye doğru sırala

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

                    # KELİME ARAMAYI BIRAKTIK, FORMAT ARAMA YAPIYORUZ
                    is_card = False
                    if re.search(r'\d{13,19}', card_content): is_card = True 
                    if re.search(r'\d+\|\d+\|\d+', card_content): is_card = True 
                    if re.search(r'(CardNum|CVV|CardExp)', card_content, re.I): is_card = True

                    if is_card:
                        lines = card_content.split('\n')
                        card_lines = [l.strip() for l in lines if re.search(r'\d{4,}', l) or "CVV" in l.upper() or "Card" in l]
                        content = "\n".join(card_lines) if card_lines else card_content
                        
                        # KARTIN BENZERSİZ KİMLİĞİNİ OLUŞTUR (Sadece sayılar)
                        card_identity = "".join(re.findall(r'\d+', content))
                        
                        # MD5 HASH KULLANIYORUZ (Değişmez, kalıcı)
                        card_hash = hashlib.md5(card_identity.encode('utf-8')).hexdigest()

                        # VERİTABANINDAN KONTROL ET
                        is_already_sent = False
                        try:
                            res = db.execute("SELECT card_hash FROM sent_cards WHERE card_hash = ?", [card_hash])
                            if len(res.rows) > 0:
                                is_already_sent = True
                                print(f"[-] Kart zaten atılmış (Veritabanında var). Atlanıyor.", flush=True)
                        except Exception as e:
                            print(f"[!] DB Sorgu Hatası: {e}", flush=True)

                        if not is_already_sent:
                            msg = f"💳 <b>Card</b>\n\n<pre>{html.escape(content[:1500])}</pre>"
                            if send_telegram(msg):
                                print(f"[+] YENİ Kart Gönderildi: {title}", flush=True)
                                try:
                                    db.execute("INSERT OR IGNORE INTO sent_cards (card_hash) VALUES (?)", [card_hash])
                                    print(f"    -> Kart veritabanına kaydedildi.", flush=True)
                                except Exception as e:
                                    print(f"[!] DB Kayıt Hatası: {e}", flush=True)
                    
                    page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"    -> Konu Hatası: {e}", flush=True)
                    try: page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    except: pass
            
            print("[*] Tarama bitti.", flush=True)
        except Exception as e:
            print(f"[!] Hata: {e}", flush=True)
        finally:
            if browser: browser.close()

if __name__ == "__main__":
    threading.Thread(target=run_flask).start()
    print("[*] Bot Başladı.", flush=True)
    
    while True:
        try:
            process_forum()
        except Exception as e:
            print(f"[!] Döngü Hatası: {e}", flush=True)
        
        time.sleep(15)
