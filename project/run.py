import os
import json
import subprocess
import sys




def install_dependencies():
    print("installing dependencies...")
    subprocess.call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "-q"])

   
    try:
        import spacy
        spacy.load("en_core_web_sm")
    except:
        print("downloading spacy model...")
        subprocess.call([sys.executable, "-m", "spacy", "download", "en_core_web_sm"])

    print("done")


def run_step(script_name):
    print(f"\nrunning {script_name}...")
    result = subprocess.call([sys.executable, script_name])
    if result != 0:
        print(f"something went wrong in {script_name}, check the output above")
        sys.exit(1)


def get_summary():
   
    pages = 0
    crawl_index = "crawl_index.jsonl"
    if not os.path.exists(crawl_index):
        crawl_index = "crawler/crawl_index.jsonl"
    if os.path.exists(crawl_index):
        with open(crawl_index) as f:
            pages = sum(1 for line in f if line.strip())

    chunks = 0
    avg_tokens = 0
    if os.path.exists("chunks/chunks.jsonl"):
        all_chunks = []
        with open("chunks/chunks.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    all_chunks.append(json.loads(line))
        chunks = len(all_chunks)
        if chunks > 0:
            avg_tokens = round(sum(c["token_estimate"] for c in all_chunks) / chunks)

    return pages, chunks, avg_tokens


def get_f1():
    if not os.path.exists("data/gold_ner.jsonl"):
        return "N/A (no gold file)"

    try:
        from scripts.evaluate import evaluate
        f1 = evaluate()
        if f1 is None:
            return "N/A"
        return f1
    except Exception as e:
        print(f"evaluation failed: {e}")
        return "error"


def main():
    print("=" * 40)
    print("  Legal Data Pipeline")
    print("=" * 40)

    os.makedirs("raw", exist_ok=True)
    os.makedirs("normalized", exist_ok=True)
    os.makedirs("chunks", exist_ok=True)
    os.makedirs("ner", exist_ok=True)
    os.makedirs("data", exist_ok=True)

    # step 1 -install deps
    print("\n[1/6] checking dependencies")
    install_dependencies()

    # step 2 -crawl
    print("\n[2/6] crawling")
    run_step("crawler/crawler.py")

    # step 3 -normalize
    print("\n[3/6] normalizing")
    run_step("parsers/normalize.py")

    # step 4 -chunk
    print("\n[4/6] chunking")
    run_step("chunker/chunker.py")

    # step 5 -ner
    print("\n[5/6] running NER")
    run_step("ner.py")

    # step 6 -generate report
    print("\n[6/6] generating report")
    try:
        import report
        report.generate_report()
        print("report saved to report.html")
    except Exception as e:
        print(f"report generation failed: {e}")

    
    pages, chunks, avg_tokens = get_summary()
    f1 = get_f1()

    print("\n" + "=" * 40)
    print("  Pipeline done - Summary")
    print("=" * 40)
    print(f"  Pages crawled   : {pages}")
    print(f"  Chunks created  : {chunks}")
    print(f"  Avg tokens/chunk: {avg_tokens}")
    print(f"  NER F1-score    : {f1}")
    print("=" * 40)


if __name__ == "__main__":
    main()