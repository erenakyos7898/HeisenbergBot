import os
import time
import json
import random
import re
import html
import requests
from playwright.sync_api import sync_playwright

# ================= AYARLAR =================
TELEGRAM_TOKEN = os.environ.get("8758649224:AAGa30dT9RbLvL7BIR7jq1nMfPn6N23zLMY", "BURAYA_TOKEN_YAZ")
TELEGRAM_CHAT_ID = os.environ.get("-1005658571259") # YENİ GRUP ID'SI
FORUM_USER = os.environ.get("FORUM_USER", "Makalegodon78")
FORUM_PASS = os.environ.get("FORUM_PASS", "Pralogorad12321")

BASE_URL = "https://altenens.is"
TARGET_URL = "https://altenens.is/forums/accounts-and-database-dumps.45/"
SEEN_FILE = "gorulen_kartlar.json"
# ===========================================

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
        # Render'da ekran olmadığı için headless=True ve gerekli argümanlar
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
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
                print("[*] İlk çalıştırma, mevcut konular hafızaya alınıyor...")
                for link in thread_links:
                    href = link.get_attribute('href')
                    if href:
                        full_url = BASE_URL + href if href.startswith('/') else href
                        seen_posts.append(full_url)
                with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                print(f"[+] {len(seen_posts)} konu kaydedildi. Sadece yeniler beklenecek.")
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
                    
                    print(f"[*] Yeni konu: {title}")
                    page.goto(full_url, timeout=60000)
                    time.sleep(2)
                    
                    try:
                        first_article = page.locator("article.message").first
                        card_element = first_article.locator("div.bbWrapper").first
                        card_content = card_element.inner_text().strip()
                    except:
                        card_content = ""

                    if re.search(r'\d{12,19}', card_content) or "CVV" in card_content.upper():
                        clean = '\n'.join([l for l in card_content.split('\n') if l.strip()])
                        escaped = html.escape(clean[:1500])
                        send_telegram(f"💳 <b>Card</b>\n\n<pre>{escaped}</pre>")
                        print("    -> Gönderildi.")
                        seen_posts.append(full_url)
                        with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                        new_found = True
                    else:
                        seen_posts.append(full_url)
                        with open(SEEN_FILE, 'w') as f: json.dump(seen_posts, f)
                        
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(random.uniform(4, 7))
                except Exception as e:
                    print(f"    -> Hata: {e}")
                    page.goto(TARGET_URL, timeout=60000)
                    time.sleep(3)
            
            if not new_found:
                print("[*] Yeni konu yok.")
        except Exception as e:
            print(f"Genel Hata: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, 'r') as f: seen_posts = json.load(f)
    else: seen_posts = []

    print("[*] Bot Başladı.")
    while True:
        try:
            check_threads()
        except Exception as e:
            print(f"Döngü Hatası: {e}")
        print("[*] 60 saniye bekleniyor...")
        time.sleep(60)