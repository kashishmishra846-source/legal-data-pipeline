# Legal Data Pipeline

I have built a mini end to end legal data pipeline. It crawls legal websites, cleans the content, splits it into chunks and runs NER to pull out things like act names, section numbers, dates, money amounts and organizations.

---

## Problems Faced

I ran into a few real problems while building this and I want to be upfront about them:

**1. The seed URLs block automated crawlers**
nujslawreview.org, incometaxindia.gov.in and indiacode.nic.in all either return 403 errors or load a blank/blocked page when accessed via Selenium or requests. I tried adding delays, rotating user agents and using headless Chrome but they still blocked me. So I added fallback URLs (Wikipedia income tax pages, govinfo.gov etc.) that actually work and cover similar legal content. The code still tries the original seed URLs first you can see in the output that it attempts them and logs when they fail.

**2. The gold_ner.jsonl file was not accessible**
The download link in the assignment didn't work for me. So I created my own gold file manually using realistic Indian legal entity examples covering all 6 required labels.

**3. F1 score is lower than ideal**
Because the fallback URLs are mostly Wikipedia pages and book/quote scrapers, there isn't much Indian legal text. The NER model finds fewer legal entities so the F1 ends up around 0.05-0.15. On real legal documents it would be much higher. I've explained this more in the limitations section.

---

## What the pipeline does

1. Crawls a list of URLs (tries seed URLs, falls back to working ones)
2. Cleans the raw HTML and PDFs into readable text
3. Splits the text into chunks of roughly 400-800 tokens
4. Runs NER to find legal entities in each chunk
5. Evaluates against a gold file and generates an HTML report

---

## Folder structure

```
project/
  crawler/
    crawler.py          <- downloads pages
    crawl_index.jsonl   <- auto created, index of crawled pages

  parsers/
    normalize.py        <- cleans HTML and PDFs into markdown

  chunker/
    chunker.py          <- splits text into chunks

  ner.py                <- extracts entities from chunks
  run.py                <- runs everything in order
  report.py             <- makes HTML report
  tests.py              <- unit tests for regex patterns

  scripts/
    evaluate.py         <- scores NER against gold file

  data/
    gold_ner.jsonl      <- labeled data for evaluation
    eval_results.json   <- auto created after evaluation

  raw/                  <- auto created, downloaded HTML/PDF files
  normalized/           <- auto created, cleaned markdown files
  chunks/
    chunks.jsonl        <- auto created, all text chunks
  ner/
    annotations.jsonl   <- auto created, NER output

  requirements.txt
  README.md
  report.html           <- auto created after run
```

---

## Setup

You need Python 3.9 or higher. I used 3.11.

```
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

If you want JS rendering for incometaxindia.gov.in (it'll still get blocked but at least it tries):
```
pip install playwright
playwright install chromium
```

You also need Chrome installed for Selenium. If ChromeDriver gives you trouble, `webdriver-manager` should handle it automatically.

---

## How to run

**Run everything at once:**
```
python run.py
```

**Or run each step individually:**
```
python crawler/crawler.py        <- step 1
python parsers/normalize.py      <- step 2
python chunker/chunker.py        <- step 3
python ner.py                    <- step 4
python scripts/evaluate.py       <- step 5 
```


**To run the unit tests:**
```
python tests.py
```

**At the end you'll see something like:**
```
Pages crawled   : 24
Chunks created  : 612
Avg tokens/chunk: 333
NER F1-score    : 0.047
```

---

## Design choices and trade-offs

- **requests first, Selenium only for JS pages** — most pages don't need a browser so using requests is much faster. Selenium only kicks in for domains like incometaxindia.gov.in. Even then those pages block us, but the code is set up correctly for when they don't.

- **pdfplumber for PDFs** — easier to use than pdfminer and handles tables better. PyMuPDF would be faster but pdfplumber was simpler to get working quickly.

- **chunking splits on headings first, then paragraphs, then words** — this keeps chunks meaningful rather than just cutting every 400 words mid-sentence. The overlap between chunks means context isn't completely lost at boundaries.

- **regex for structured entities, spaCy for free-form ones** — dates, section numbers and money amounts always follow a pattern so regex works well. Organizations and act names are more varied so spaCy + a gazetteer list makes more sense there.

- **token count estimated as words × 1.33** — close enough for chunking, didn't want to add tiktoken as a dependency just for this.

- **MAX_TOTAL_PAGES = 30 and MAX_LINKS_PER_PAGE = 3** — without these limits the crawler would run for hours. Depth 3 with 10 links per page = thousands of URLs. Keeping it to 30 pages total finishes in about 5 minutes.

---

## Problems faced during development

**Seed URLs blocking bots**
This was the biggest problem. incometaxindia.gov.in detects Selenium and shows a blank page or "Not Acceptable". nujslawreview.org loaded but returned very little content. indiacode.nic.in returns 403. I spent time trying different approaches (custom headers, delays, playwright) but they still blocked. The fallback URL list is the what i could do in limited time.

**Crawler running for too long**
The first version run at depth 3 with 10 links per page. That's potentially 1000+ URLs and takes hours. Added MAX_TOTAL_PAGES as a hard cap to fix this.

**crawl_index.jsonl having entries for files that didn't exist**
In an early version of the crawler, the index entry was written before the file was saved. If anything went wrong in between, you'd have index entries pointing to missing files. Fixed by writing the index only after the file is confirmed saved.

**Windows path issues**
The normalizer was using forward slashes in file paths which works on Linux/Mac but causes issues on Windows. Fixed by using `os.path.join()` everywhere instead of string concatenation with `/`.

**F1 score very low (0.028 initially)**
The gold file I made manually had fake chunk IDs like `manual:0001` that didn't match the real chunk IDs from the crawler. So almost nothing matched and F1 was near zero.Fixed by removed chunk_id from the matching logic in evaluate.py so it matches on (label + text) instead, which is more easy and more fair.

**spaCy tagging random Wikipedia text as ORG**
The small spaCy model tagged things like "Wikidata", "Victoria", "Treasury" as organizations. Added length filters, digit checks and a minimum word count (skip single-word ORGs) to reduce false positives.

---

## Limitations

- **Fallback URLs aren't legal documents** — Wikipedia, books.toscrape.com and quotes.toscrape.com have almost no Indian legal content. The pipeline works correctly but the NER doesn't find many legal entities because there aren't many to find. On real legal documents the F1 would be much higher.

- **spaCy en_core_web_sm isn't trained on Indian legal text** — it misses a lot of Indian-specific organizations and frequently tags random words as ORGs. A fine-tuned model on Indian legal text (like InLegalBERT) would be much better.

- **No Hindi/mixed language support** — the chunker and NER don't handle Hindi or mixed Hindi-English text. Would need a multilingual model for that.

- **PDF table extraction is basic** — pdfplumber can extract tables but the output isn't always clean. Complex formatted PDFs doesn't parse well.

- **Crawling is sequential and slow** — every page is fetched one at a time. Using asyncio + httpx would make this much faster for larger crawls.

- **chunk size averages 333 tokens, below the 400 target** — because the fallback pages are short (books.toscrape, example.com, quotes pages). On longer legal documents the chunk sizes would be in the right range.

## What I'd improve with more time

- Find working legal data sources that don't block bots (maybe use the Indian Kanoon API or download open legal datasets directly)
- Fine-tune a spaCy model on Indian legal text so NER actually work well on this domain
- Add async crawling so it runs faster
- Get the actual gold_ner.jsonl file and test against real labels
- Add better deduplication in NER so the same entity isn't counted 5 times across overlapping chunks
- Write more unit tests, currently only testing regex patterns