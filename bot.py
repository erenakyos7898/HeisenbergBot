import time
import requests
import os
import json
import random
import re
import html
import threading
from playwright.sync_api import sync_playwright
from flask import Flask

# ================= AYARLAR =================
# Sunucuda çalışırken şifrelerin kodda görünmemesi için "Environment Variables" kullanacağız.
# Eğer bilgisayarında test ediyorsan tırnak içlerini doldurabilirsin, sunucuda boş kalabilir.
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8758649224:AAGa30dT9RbLvL7BIR7jq1nMfPn6N23zLMY")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "-1005933198957")
FORUM_USER = os.environ.get("FORUM_USER", "Makalegodon78")
FORUM_PASS = os.environ.get("FORUM_PASS", "Pralogorad12321")

BASE_URL = "https://altenens.is"
TARGET_URL = "https://altenens.is/forums/accounts-and-database-dumps.45/"
SEEN_FILE = "gorulen_kartlar.json"
# ===========================================

# Render'ın botu uyutmasını engelleyen sahte web sunucusu
app = Flask('')
@app.route('/')
def home(): return "Bot 7/24 Aktif!"
def run_flask(): app.run(host='0.0.0.0', port=8080)

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try: 
        res = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        if not res.json().get('ok'):
            print(f"    [!] Telegram API Hatası: {res.text}")
    except Exception as e: 
        print("    [!] Telegram Bağlantı Hatası:", e)

def check_threads():
    global seen_posts
    
    with sync_playwright() as p:
        print("[*] Chrome başlatılıyor...")
        # Sunucuda ekran olmadığı için headless=True olmalı
        browser = p.chromium.launch(headless=True) 
        page = browser.new_page()

        try:
            print("[*] Giriş yapılıyor...")
            page.goto(f"{BASE_URL}/login/", timeout=60000)
            time.sleep(3)
            page.fill('input[name="login"]', FORUM_USER)
            page.fill('input[name="password"]', FORUM_PASS)
            try:
                page.click('button:has-text("Log in")')
            except:
                page.keyboard.press("Enter")
            time.sleep(5)

            print("[*] Konu listesine gidiliyor...")
            page.goto(TARGET_URL, timeout=60000)
            time.sleep(3)

            thread_links = page.locator('div.structItem-title a').all()
            
            if len(seen_posts) == 0:
                print("[*] İlk çalıştırma tespit edildi. Mevcut konular hafızaya kaydediliyor...")
                for link in thread_links:
                    href = link.get_attribute('href')
                    if href:
                        full_url = BASE_URL + href if href.startswith('/') else href
                        seen_posts.append(full_url)
                with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                print(f"[+] {len(seen_posts)} mevcut konu hafızaya alındı. Sadece yeni konular beklenecek.")
                browser.close()
                return 

            new_found = False
            for link in thread_links:
                try:
                    title = link.inner_text().strip()
                    href = link.get_attribute('href')
                    
                    if not href or "Rules" in title or "MUST READ" in title: continue
                        
                    full_url = BASE_URL + href if href.startswith('/') else href
                    
                    if full_url in seen_posts: continue
                        
                    print(f"[*] YENİ Konu açılıyor: {title}")
                    page.goto(full_url, timeout=60000)
                    time.sleep(2)
                    
                    try:
                        first_article = page.locator("article.message").first
                        card_element = first_article.locator("div.bbWrapper").first
                        card_content = card_element.inner_text().strip()
                    except:
                        card_content = ""

                    if re.search(r'\d{12,19}', card_content) or "CVV" in card_content.upper() or "SSN" in card_content.upper():
                        clean_content = '\n'.join([line for line in card_content.split('\n') if line.strip()])
                        escaped_content = html.escape(clean_content[:1500])
                        msg = f"💳 <b>Card</b>\n\n<pre>{escaped_content}</pre>"
                        
                        send_telegram(msg)
                        print(f"    -> Telegram'a Gönderildi (Yeni Kart)")
                        
                        seen_posts.append(full_url)
                        with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                        new_found = True
                    else:
                        seen_posts.append(full_url) 
                        with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                        
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(random.uniform(4, 7))
                    
                except Exception as e:
                    print(f"    -> Konu işlenirken hata: {e}")
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(3)
            
            if not new_found:
                print("[*] Yeni konu yok.")

        except Exception as e:
            print("Genel Hata:", e)
        finally:
            browser.close()

if __name__ == "__main__":
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, 'r') as f: seen_posts = json.load(f)
    else: seen_posts = []

    # Flask'ı arka planda başlat (Render için)
    threading.Thread(target=run_flask).start()
    print("[*] Web sunucusu başlatıldı.")

    print("[*] Bot Başladı. Kontrol yapılıyor...")
    while True:
        try:
            check_threads()
        except Exception as e:
            print(f"Ana Döngü Hatası: {e}")
            
        print("[*] Kontrol bitti. 60 saniye sonra tekrar bakılacak.")
        time.sleep(60)