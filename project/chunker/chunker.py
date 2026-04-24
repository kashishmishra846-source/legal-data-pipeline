import os
import re
import json

MIN_CHUNK_WORDS = 250   
MAX_CHUNK_WORDS = 600   
TARGET_WORDS = 400     
OVERLAP_WORDS = 60      

os.makedirs("chunks", exist_ok=True)




def estimate_tokens(text: str) -> int:
    
    return int(len(text.split()) * 1.33)



def extract_page_no(text: str):
    
    match = re.search(r"---\s*Page\s*(\d+)\s*---", text)
    if match:
        return int(match.group(1))
    return None


# Semantic Splitting

def split_into_sections(text: str) -> list:
    
    lines = text.split("\n")
    sections = []

    current_path = []       
    current_lines = []

    for line in lines:
        stripped = line.strip()

        heading_match = re.match(r"^(#{1,4})\s+(.*)", stripped)

        if heading_match:
            
            if current_lines:
                block = "\n".join(current_lines).strip()
                if block:
                    sections.append({
                        "path": list(current_path),
                        "text": block,
                    })
            current_lines = []

            level = len(heading_match.group(1))   
            heading_text = heading_match.group(2).strip()

            
            current_path = current_path[:level - 1] + [heading_text]

        else:
            current_lines.append(stripped)

    
    if current_lines:
        block = "\n".join(current_lines).strip()
        if block:
            sections.append({
                "path": list(current_path),
                "text": block,
            })

    return sections



def split_into_paragraphs(text: str) -> list:
    
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]




def build_chunks(text: str, section_path: list, page_no, url: str,
                 url_hash: str, title: str, chunk_counter: list) -> list:
    
    chunks_out = []
    words = text.split()

    if not words:
        return []

    
    i = 0
    while i < len(words):
        chunk_words = words[i: i + TARGET_WORDS]
        chunk_text = " ".join(chunk_words)

       
        char_start = text.find(" ".join(chunk_words[:5])) if len(chunk_words) >= 5 else 0
        char_start = max(char_start, 0)
        char_end = char_start + len(chunk_text)

        chunk_data = {
            "chunk_id": f"{url_hash}:{str(chunk_counter[0]).zfill(4)}",
            "url": url,
            "title": title,
            "section_path": section_path,
            "page_no": page_no,
            "char_start": char_start,
            "char_end": char_end,
            "token_estimate": estimate_tokens(chunk_text),
            "text": chunk_text,
        }

        chunks_out.append(chunk_data)
        chunk_counter[0] += 1

       
        step = TARGET_WORDS - OVERLAP_WORDS
        i += step

        
        if i < len(words) and len(words) - i < MIN_CHUNK_WORDS // 2:
            break

    return chunks_out




def process():
    if not os.path.exists("normalized_index.jsonl"):
        print("normalized_index.jsonl not found. Run normalizer first.")
        return

    total_chunks = 0

    
    with open("normalized_index.jsonl", "r", encoding="utf-8") as f_in, \
         open("chunks/chunks.jsonl", "w", encoding="utf-8") as out:

        for line in f_in:
            line = line.strip()
            if not line:
                continue

            data = json.loads(line)
            path = data.get("path_to_text", "")
            url = data.get("url", "")
            title = data.get("title", "")
            url_hash = data.get("url_hash", "")

            if not os.path.exists(path):
                print(f"  Skipping missing file: {path}")
                continue

            print(f"Chunking: {title or path}")

            with open(path, "r", encoding="utf-8") as file:
                text = file.read()

            if not text.strip():
                print(f"  Empty file, skipping.")
                continue

            
            sections = split_into_sections(text)

            if not sections:
                
                sections = [{"path": [], "text": text}]

           
            chunk_counter = [0]

            for section in sections:
                section_text = section["text"]
                section_path = section["path"]
                page_no = extract_page_no(section_text)

                if not section_text.strip():
                    continue

                word_count = len(section_text.split())

                if word_count <= TARGET_WORDS:
                    
                    chunks = build_chunks(
                        section_text, section_path, page_no,
                        url, url_hash, title, chunk_counter
                    )
                else:
                   
                    paragraphs = split_into_paragraphs(section_text)

                    
                    merged = []
                    buffer = ""
                    for para in paragraphs:
                        candidate = (buffer + "\n\n" + para).strip() if buffer else para
                        if len(candidate.split()) <= TARGET_WORDS:
                            buffer = candidate
                        else:
                            if buffer:
                                merged.append(buffer)
                            buffer = para
                    if buffer:
                        merged.append(buffer)

                    
                    for block in merged:
                        chunks = build_chunks(
                            block, section_path, page_no,
                            url, url_hash, title, chunk_counter
                        )
                        for chunk in chunks:
                            out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                            total_chunks += 1
                    continue

                for chunk in chunks:
                    out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                    total_chunks += 1

    # Summary
    token_sum = 0
    with open("chunks/chunks.jsonl", "r", encoding="utf-8") as f:
        all_chunks = [json.loads(l) for l in f if l.strip()]

    if all_chunks:
        token_sum = sum(c["token_estimate"] for c in all_chunks)
        avg = token_sum / len(all_chunks)
        print(f"\n Chunking complete")
        print(f"   Total chunks     : {len(all_chunks)}")
        print(f"   Avg tokens/chunk : {avg:.0f}")
    else:
        print("\n Chunking complete (no chunks produced)")


if __name__ == "__main__":
    process()