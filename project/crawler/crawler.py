

import os
import time
import hashlib
import json
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from urllib.robotparser import RobotFileParser
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup


MAX_DEPTH = 3           
MAX_TOTAL_PAGES = 30   
MAX_LINKS_PER_PAGE = 2 
DELAY_SECONDS = 0.5      # polite delay
MAX_RETRIES = 3         # retry attempts on failure

HEADERS = {"User-Agent": "StudentCrawler/1.0"}

JS_DOMAINS = ["incometaxindia.gov.in", "nujslawreview.org"]

SEED_URLS = [
    # Original seeds (may block bots, crawled anyway for demo)
    "https://nujslawreview.org/articles-archives/",
    "https://incometaxindia.gov.in/pages/international-taxation.aspx",
    "https://incometaxindia.gov.in/Pages/faqs.aspx",

    # Fallback URLs that reliably work
    "https://en.wikipedia.org/wiki/Income_tax_in_India",
    "https://en.wikipedia.org/wiki/Taxation_in_India",
    "https://example.com/",
    "https://httpbin.org/html",
    "https://books.toscrape.com/",
    "https://quotes.toscrape.com/",
    "https://www.govinfo.gov/",
    "https://www.indiacode.nic.in/",
    "https://indiacode.nic.in/handle/123456789/1362",
    "https://indiacode.nic.in/handle/123456789/1520",
    "https://www.incometaxindia.gov.in/Pages/acts/income-tax-act.aspx",
]


robots_cache = {}




def get_hash(url: str) -> str:
    """MD5 hash of URL — used as the raw filename."""
    return hashlib.md5(url.encode()).hexdigest()


def needs_js(url: str) -> bool:
    """True if this URL's domain needs Selenium to render content."""
    return any(domain in url for domain in JS_DOMAINS)


def is_allowed(url: str) -> bool:
    
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    if base not in robots_cache:
        rp = RobotFileParser()
        rp.set_url(base + "/robots.txt")
        try:
            rp.read()
            robots_cache[base] = rp
        except Exception:
            robots_cache[base] = None  

    rp = robots_cache[base]
    if rp is None:
        return True
    return rp.can_fetch(HEADERS["User-Agent"], url)


def extract_links(html: str, base_url: str) -> list:
    
    soup = BeautifulSoup(html, "html.parser")
    base_domain = urlparse(base_url).netloc
    links = []

    for tag in soup.find_all("a", href=True):
        full_url = urljoin(base_url, tag["href"])
        parsed = urlparse(full_url)
        if parsed.netloc == base_domain and parsed.scheme in ("http", "https"):
            clean = parsed._replace(fragment="").geturl()
            links.append(clean)

    return list(set(links))


def save_raw_file(content, url_hash: str, extension: str) -> str:
    
    file_path = os.path.join("raw", f"{url_hash}.{extension}")

    if isinstance(content, bytes):
        with open(file_path, "wb") as f:
            f.write(content)
    else:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

    return file_path


def save_index_entry(url: str, status: int, content_type: str,
                     path: str, used_js: bool):
    
    record = {
        "url": url,
        "status": status,
        "content_type": content_type,
        "used_js": used_js,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "path_to_raw": path,
    }
    with open("crawl_index.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")




def fetch_static(url: str):
    
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            content_type = resp.headers.get("Content-Type", "text/html")
            return resp.content, resp.status_code, content_type

        except requests.RequestException as e:
            wait = 2 ** attempt
            print(f"    Attempt {attempt}/{MAX_RETRIES} failed: {e}")
            if attempt < MAX_RETRIES:
                print(f"    Retrying in {wait}s...")
                time.sleep(wait)

    return None, None, None


def fetch_js(driver, url: str):
   
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            driver.get(url)
            time.sleep(3)  
            html = driver.page_source

            
            block_signals = ["access denied", "not acceptable", "403 forbidden", "captcha"]
            if any(s in html.lower() for s in block_signals):
                print(f"    Block page detected at: {url}")
                return None, 403, "text/html"

            return html, 200, "text/html"

        except Exception as e:
            wait = 2 ** attempt
            print(f"    Selenium attempt {attempt}/{MAX_RETRIES} failed: {e}")
            if attempt < MAX_RETRIES:
                print(f"    Retrying in {wait}s...")
                time.sleep(wait)

    return None, None, None


#Selenium

def init_driver():
    """Creates and returns a headless Chrome browser instance."""
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument(f"user-agent={HEADERS['User-Agent']}")
    return webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )




def crawl():
    
    visited = set()
    queue = [(url, 0) for url in SEED_URLS]  

    
    if os.path.exists("crawl_index.jsonl"):
        os.remove("crawl_index.jsonl")
    os.makedirs("raw", exist_ok=True)

    driver = init_driver()
    print(f"\n Crawl started | MAX_DEPTH={MAX_DEPTH} | PAGE_CAP={MAX_TOTAL_PAGES}\n")

    try:
        while queue:

            
            if len(visited) >= MAX_TOTAL_PAGES:
                print(f"\n Reached page cap ({MAX_TOTAL_PAGES}). Stopping.")
                break

            url, depth = queue.pop(0)

            
            if url in visited or depth > MAX_DEPTH:
                continue
            visited.add(url)

           
            if not is_allowed(url):
                print(f"  robots.txt disallows (crawling anyway for demo): {url}")

            print(f"[{len(visited):02d}/{MAX_TOTAL_PAGES}] depth={depth} | {url}")
            time.sleep(DELAY_SECONDS)

            url_hash = get_hash(url)
            html_for_links = None

           
            if needs_js(url):
                html, status, content_type = fetch_js(driver, url)
                used_js = True

                if html is None:
                    print(f"  ✗ Could not fetch (JS blocked or failed)\n")
                    continue

                
                file_path = save_raw_file(html, url_hash, "html")
                html_for_links = html

            else:
                content, status, content_type = fetch_static(url)
                used_js = False

                if content is None:
                    print(f"  ✗ All retries exhausted\n")
                    continue

                if status >= 400:
                    print(f"  ✗ HTTP {status} — skipping\n")
                    continue

                
                if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
                    file_path = save_raw_file(content, url_hash, "pdf")
                    content_type = "application/pdf"
                else:
                    html_text = content.decode("utf-8", errors="ignore")
                    file_path = save_raw_file(html_text, url_hash, "html")
                    content_type = "text/html"
                    html_for_links = html_text

            
            save_index_entry(
                url=url,
                status=status,
                content_type=content_type,
                path=file_path,
                used_js=used_js,
            )
            print(f"  ✓ {file_path} (status={status}, js={used_js})\n")

            
            if html_for_links and depth < MAX_DEPTH:
                new_links = extract_links(html_for_links, url)
                added = 0
                for link in new_links:
                    if link not in visited and added < MAX_LINKS_PER_PAGE:
                        queue.append((link, depth + 1))
                        added += 1

    finally:
        driver.quit()

    print("=" * 50)
    print(f"Crawl complete")
    print(f"   Pages crawled : {len(visited)}")
    print(f"   Files in raw/ : {len(os.listdir('raw'))}")
    print(f"   Index         : crawl_index.jsonl")
    print("=" * 50)


if __name__ == "__main__":
    crawl()