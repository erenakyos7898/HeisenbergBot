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
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(f"[!] Telegram Hatası: {e}", flush=True)

def process_forum():
    global seen_posts
    print("[*] Tarayıcı başlatılıyor...", flush=True)
    
    browser = None
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=True, 
                timeout=30000, 
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--single-process"]
            )
            
            context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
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
                send_telegram("❌ Bot foruma giriş yapamadı!")
                browser.close()
                return

            print("[+] Giriş Başarılı.", flush=True)
            page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
            time.sleep(1.5)

            # LINKLERİ METİN OLARAK HAFIZAYA AL (Timeout hatasını çözer)
            threads = page.locator('div.structItem-title a').evaluate_all(
                "elements => elements.map(e => ({title: e.innerText, href: e.getAttribute('href')}))"
            )
            
            for thread in threads:
                try:
                    title = thread['title'].strip()
                    href = thread['href']
                    
                    if not href or "Rules" in title or "MUST READ" in title: continue
                    full_url = BASE_URL + href if href.startswith('/') else href
                    if full_url in seen_posts: continue
                        
                    print(f"[*] Yeni Konu: {title}", flush=True)
                    page.goto(full_url, timeout=30000, wait_until="domcontentloaded")
                    time.sleep(1.5) 
                    
                    if "Your name or email address" in page.content():
                        seen_posts.append(full_url) 
                        with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                        continue

                    card_content = ""
                    try:
                        element = page.locator("div.bbWrapper").first
                        if element.count() > 0:
                            card_content = element.inner_text(timeout=3000).strip()
                    except:
                        pass
                    
                    if not card_content:
                        card_content = page.locator("body").inner_text(timeout=5000)

                    # KELİME ARAMAYI BIRAKTIK, SADECE FORMAT ARAMA
                    is_card = False
                    if re.search(r'\d{13,19}', card_content): is_card = True # 13-19 haneli sayı
                    if re.search(r'\d+\|\d+\|\d+', card_content): is_card = True # | ile ayrılmış kart
                    if re.search(r'(CardNum|CVV|CardExp)', card_content, re.I): is_card = True

                    if is_card:
                        # Sayfadaki çer çöpü temizle, sadece kart satırlarını al
                        lines = card_content.split('\n')
                        card_lines = [l.strip() for l in lines if re.search(r'\d{4,}', l) or "CVV" in l.upper() or "Card" in l]
                        content = "\n".join(card_lines) if card_lines else card_content
                        
                        msg = f"💳 <b>Card</b>\n\n<pre>{html.escape(content[:1500])}</pre>"
                        send_telegram(msg)
                        print(f"    -> Telegram'a Gönderildi", flush=True)
                    
                    # Hafızaya ekle
                    seen_posts.append(full_url)
                    with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                    
                    # Listeye geri dön
                    page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"    -> Konu Hatası: {e}", flush=True)
                    seen_posts.append(full_url) 
                    with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                    # Hata olsa bile listeye geri dönmeye çalış
                    try: page.goto(TARGET_URL, timeout=30000, wait_until="domcontentloaded")
                    except: pass
            
            print("[*] Tarama bitti.", flush=True)
        except Exception as e:
            print(f"[!] Hata: {e}", flush=True)
        finally:
            if browser:
                browser.close()

if __name__ == "__main__":
    if not os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, 'w') as f: json.dump([], f)
    with open(SEEN_FILE, 'r') as f: 
        seen_posts = json.load(f)

    threading.Thread(target=run_flask).start()
    print("[*] Bot Başladı.", flush=True)
    
    while True:
        try:
            process_forum()
        except Exception as e:
            print(f"[!] Döngü Hatası: {e}", flush=True)
        
        time.sleep(10)
