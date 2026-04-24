import re
import os
import json
import spacy


os.makedirs("ner", exist_ok=True)

CHUNKS_FILE = "chunks/chunks.jsonl"
OUTPUT_FILE = "ner/annotations.jsonl"

try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Run: python -m spacy download en_core_web_sm")
    exit()

#NORMALIZATION
def normalize_text(text):
    text = text.lower().strip()
    text = re.sub(r'\s+', ' ', text)
    text = text.replace(",", "")
    return text

#REGEX PATTERNS

SECTION_PATTERN = re.compile(
    r"\b(section|article|rule|order|clause)\s+\d+[a-zA-Z0-9()]*\)?",
    re.IGNORECASE
)

DATE_PATTERN = re.compile(
    r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{1,2}\s[A-Za-z]+\s\d{4})\b",
    re.IGNORECASE
)

MONEY_PATTERN = re.compile(
    r"(₹\s?\d[\d,]*(?:\.\d+)?(?:\s?(lakh|crore|billion|million))?)",
    re.IGNORECASE
)

NOTIFICATION_PATTERN = re.compile(
    r"\b(Circular No\.?\s?\d+/\d{4}|Notification No\.?\s?\d+/\d{4})\b",
    re.IGNORECASE
)

ACT_PATTERN = re.compile(
    r"\b([A-Z][A-Za-z\s]+ Act[, ]\s?\d{4})\b"
)

ORG_GAZETTEER = [
    "Supreme Court",
    "High Court",
    "CBDT",
    "Income Tax Department",
    "Reserve Bank of India",
    "Ministry of Finance",
    "SEBI"
]

ORG_PATTERN = re.compile(
    r'\b(?:' + '|'.join(re.escape(o) for o in ORG_GAZETTEER) + r')\b',
    re.IGNORECASE
)


def is_valid_org(text):
    text = text.strip()

    if len(text.split()) < 2:
        return False

    bad_words = [
        "tax", "regime", "scheme", "fund", "rule",
        "section", "act", "clause", "order"
    ]
    if any(word in text.lower() for word in bad_words):
        return False

    if text[0].islower():
        return False

    if "|" in text or "-" in text:
        return False

    if len(text) < 5 or len(text) > 50:
        return False

    return True



def extract_regex_entities(text):
    entities = []
    patterns = [
        ("SECTION_REF", SECTION_PATTERN),
        ("DATE", DATE_PATTERN),
        ("MONEY", MONEY_PATTERN),
        ("NOTIFICATION", NOTIFICATION_PATTERN),
    ]

    for label, pattern in patterns:
        for match in pattern.finditer(text):
            entities.append({
                "label": label,
                "text": normalize_text(match.group()),
                "start": match.start(),
                "end": match.end(),
            })

    return entities


def extract_act_names(text):
    entities = []
    for match in ACT_PATTERN.finditer(text):
        entities.append({
            "label": "ACT_NAME",
            "text": normalize_text(match.group()),
            "start": match.start(),
            "end": match.end(),
        })
    return entities


def extract_orgs(text):
    entities = []
    seen = set()

    # spaCy
    doc = nlp(text[:5000])
    for ent in doc.ents:
        if ent.label_ == "ORG":
            clean = ent.text.strip()

            if is_valid_org(clean):
                span = (ent.start_char, ent.end_char)
                if span not in seen:
                    seen.add(span)
                    entities.append({
                        "label": "ORG",
                        "text": normalize_text(clean),
                        "start": ent.start_char,
                        "end": ent.end_char,
                    })

    
    for match in ORG_PATTERN.finditer(text):
        span = (match.start(), match.end())
        if span not in seen:
            entities.append({
                "label": "ORG",
                "text": normalize_text(match.group()),
                "start": match.start(),
                "end": match.end(),
            })

    return entities




def deduplicate(entities):
    entities = sorted(entities, key=lambda e: (e["start"], -(e["end"] - e["start"])))
    result = []
    last_end = -1

    for ent in entities:
        if ent["start"] >= last_end:
            result.append(ent)
            last_end = ent["end"]

    return result


def is_valid_entity(text):
    if len(text.split()) > 8:
        return False
    if len(text) < 4:
        return False
    return True


def extract_all(text):
    entities = []
    entities.extend(extract_regex_entities(text))
    entities.extend(extract_act_names(text))
    entities.extend(extract_orgs(text))

    entities = deduplicate(entities)

    
    entities = [
        e for e in entities
        if not (e["label"] == "ORG" and not is_valid_org(e["text"]))
    ]

    entities = [e for e in entities if is_valid_entity(e["text"])]

    return entities




def run_ner():
    total_entities = 0
    total_chunks = 0

    with open(CHUNKS_FILE, "r", encoding="utf-8") as f_in, \
         open(OUTPUT_FILE, "w", encoding="utf-8") as f_out:

        for line in f_in:
            chunk = json.loads(line)
            text = chunk.get("text", "")
            chunk_id = chunk.get("chunk_id", "")

            if not text.strip():
                continue

            entities = extract_all(text)

            f_out.write(json.dumps({
                "chunk_id": chunk_id,
                "entities": entities
            }) + "\n")

            total_chunks += 1
            total_entities += len(entities)

    print("\n✅ DONE")
    print("Chunks:", total_chunks)
    print("Entities:", total_entities)




if __name__ == "__main__":
    run_ner()