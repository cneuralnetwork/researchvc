"""Generate the synthetic MLQA-Indic dataset (v1 or v2). Deterministic; not real data."""
import json
import random
import sys

import os

version = sys.argv[1] if len(sys.argv) > 1 else "v1"
os.makedirs("data", exist_ok=True)
n = {"v1": 60, "v2": 105}[version]
rng = random.Random(42)
langs = ["bn", "hi", "ml"]
test = []
with open("data/mlqa_indic_test.jsonl", "w") as f:
    for i in range(n):
        lang = langs[i % 3]
        label = "answerable" if rng.random() > (0.3 if version == "v1" else 0.25) else "unanswerable"
        rec = {"id": f"{lang}-{i:04d}", "lang": lang, "question": f"synthetic question {i}",
               "context": f"synthetic context {i % 17}", "label": label}
        test.append(rec)
        f.write(json.dumps(rec) + "\n")
with open("data/mlqa_indic_train.jsonl", "w") as f:
    for i in range(150):
        lang = langs[i % 3]
        if version == "v1" and i < 2:  # deliberate leakage in v1: two test examples copied into train
            f.write(json.dumps({**test[i], "id": f"tr-leak-{i}"}) + "\n")
            continue
        f.write(json.dumps({"id": f"tr-{lang}-{i:04d}", "lang": lang, "question": f"train question {i}",
                            "context": f"train context {i % 23}", "label": "answerable"}) + "\n")
