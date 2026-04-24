

import os
import re
import json
from bs4 import BeautifulSoup
import pdfplumber

RAW_DIR = "raw"
OUT_DIR = "normalized"

os.makedirs(OUT_DIR, exist_ok=True)


BOILERPLATE_TAGS = ["script", "style", "nav", "footer", "header", "aside", "iframe", "noscript"]




def detect_language(text: str) -> str:
    
    devanagari = len(re.findall(r'[\u0900-\u097F]', text))
    return "hi" if devanagari > 50 else "en"




def normalize_html(file_path: str) -> tuple:
   
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        html = f.read()

    soup = BeautifulSoup(html, "html.parser")

   
    for tag in soup(BOILERPLATE_TAGS):
        tag.decompose()

    
    title = "No Title"
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    elif soup.find("h1"):
        title = soup.find("h1").get_text(strip=True)

    lines = []

    for tag in soup.find_all(["h1", "h2", "h3", "h4", "p", "li", "table"]):
        
        if tag.name in ("h1", "h2", "h3", "h4"):
            content = tag.get_text(strip=True)
            if content:
                level = int(tag.name[1])
                lines.append("#" * level + " " + content + "\n")

        
        elif tag.name == "p":
            content = tag.get_text(strip=True)
            if content:
                lines.append(content + "\n")

        
        elif tag.name == "li":
            content = tag.get_text(strip=True)
            if content:
                lines.append("- " + content)

        
        elif tag.name == "table":
            table_lines = convert_table_to_markdown(tag)
            if table_lines:
                lines.append("\n" + "\n".join(table_lines) + "\n")

    text = "\n".join(lines)


    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    return text, title


def convert_table_to_markdown(table_tag) -> list:
  
    rows = table_tag.find_all("tr")
    if not rows:
        return []

    md_rows = []

    for i, row in enumerate(rows):
        cells = row.find_all(["th", "td"])
        if not cells:
            continue

        cell_texts = [c.get_text(strip=True).replace("|", "\\|") for c in cells]
        md_rows.append("| " + " | ".join(cell_texts) + " |")

        
        if i == 0:
            md_rows.append("|" + "|".join(["---"] * len(cells)) + "|")

    return md_rows




def normalize_pdf(file_path: str) -> tuple:
    
    text = ""
    title = os.path.basename(file_path)  

    try:
        with pdfplumber.open(file_path) as pdf:

            
            if pdf.metadata:
                title = pdf.metadata.get("Title", "").strip() or title

            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text() or ""
                text += f"\n\n--- Page {i + 1} ---\n\n"
                text += page_text

                
                tables = page.extract_tables()
                for table in tables:
                    text += "\n"
                    for row in table:
                       
                        clean_row = [str(cell).strip() if cell else "" for cell in row]
                        text += "| " + " | ".join(clean_row) + " |\n"
                    text += "\n"

    except Exception as e:
        print(f"  Error reading PDF: {file_path} | {e}")

    return text.strip(), title




def process():
    if not os.path.exists("crawl_index.jsonl"):
        print("crawl_index.jsonl not found. Run crawler first.")
        return

    
    with open("crawl_index.jsonl", "r", encoding="utf-8") as f_in, \
         open("normalized_index.jsonl", "w", encoding="utf-8") as index_out:

        for line in f_in:
            line = line.strip()
            if not line:
                continue

            data = json.loads(line)

            url = data.get("url", "unknown")
            file_path = data.get("path_to_raw", "")
            content_type = data.get("content_type", "")

            if not file_path or not os.path.exists(file_path):
                print(f"  Skipping missing file: {file_path}")
                continue

            print(f"Processing: {file_path}")

            url_hash = os.path.basename(file_path).split(".")[0]

            try:
                if "pdf" in content_type or file_path.endswith(".pdf"):
                    text, title = normalize_pdf(file_path)
                    source_type = "pdf"
                else:
                    text, title = normalize_html(file_path)
                    source_type = "html"

            except Exception as e:
                print(f"  Skipping bad file: {file_path} | {e}")
                continue

            if not text.strip():
                print(f"  Empty content, skipping: {file_path}")
                continue

            out_path = os.path.join(OUT_DIR, f"{url_hash}.md")

            with open(out_path, "w", encoding="utf-8") as out:
                out.write(text)

            
            lang = detect_language(text)

            out_data = {
                "url": url,
                "url_hash": url_hash,
                "source_type": source_type,
                "title": title,
                "detected_language": lang,
                "char_count": len(text),
                "path_to_text": out_path,
            }

            index_out.write(json.dumps(out_data) + "\n")
            print(f"  Saved → {out_path} ({lang}, {len(text)} chars)")

    print("\n Normalization complete.")


if __name__ == "__main__":
    process()