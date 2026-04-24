import json
import os
import re



def normalize_text(text):
    text = text.lower().strip()
    text = text.replace(",", "")
    text = re.sub(r"\s+", " ", text)
    return text


PRED_FILE = "ner/annotations.jsonl"
GOLD_FILE = "data/gold_ner.jsonl"


def load_jsonl(path):
    data = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                data.append(json.loads(line))
    return data


def get_entity_set(records):
    
    entity_set = set()
    for record in records:
        for ent in record.get("entities", []):
            key = (
                ent.get("label", "").upper(),
                normalize_text(ent.get("text", ""))
            )
            entity_set.add(key)
    return entity_set


def calc_f1(tp, fp, fn):
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    if precision + recall == 0:
        f1 = 0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return round(precision, 3), round(recall, 3), round(f1, 3)


def evaluate():
    if not os.path.exists(PRED_FILE):
        print(f"prediction file not found: {PRED_FILE}")
        print("run ner.py first")
        return None

    if not os.path.exists(GOLD_FILE):
        print(f"gold file not found: {GOLD_FILE}")
        print("place gold_ner.jsonl inside data/ folder")
        return None

    pred_records = load_jsonl(PRED_FILE)
    gold_records = load_jsonl(GOLD_FILE)

    pred_set = get_entity_set(pred_records)
    gold_set = get_entity_set(gold_records)

    all_labels = sorted(set(k[0] for k in pred_set | gold_set))

    print("\n--- NER Evaluation Results ---\n")
    print(f"{'Label':<20} {'Precision':>10} {'Recall':>10} {'F1':>10}")
    print("-" * 55)

    for label in all_labels:
        pred_label = {k for k in pred_set if k[0] == label}
        gold_label = {k for k in gold_set if k[0] == label}

        tp = len(pred_label & gold_label)
        fp = len(pred_label - gold_label)
        fn = len(gold_label - pred_label)

        p, r, f1 = calc_f1(tp, fp, fn)
        print(f"{label:<20} {p:>10} {r:>10} {f1:>10}")

    tp_total = len(pred_set & gold_set)
    fp_total = len(pred_set - gold_set)
    fn_total = len(gold_set - pred_set)
    p, r, f1 = calc_f1(tp_total, fp_total, fn_total)

    print("-" * 55)
    print(f"{'OVERALL':<20} {p:>10} {r:>10} {f1:>10}")

    print(f"\nPredicted: {len(pred_set)} entities")
    print(f"Gold     : {len(gold_set)} entities")
    print(f"Matched  : {tp_total} entities")
    print(f"\nNER F1-score: {f1}")

    
    os.makedirs("data", exist_ok=True)
    with open("data/eval_results.json", "w", encoding="utf-8") as out:
        json.dump({"precision": p, "recall": r, "f1": f1}, out)

    return f1 


if __name__ == "__main__":
    evaluate()