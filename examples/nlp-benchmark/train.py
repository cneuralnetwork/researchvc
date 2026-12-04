"""Synthetic 'training' script for the ResearchVC demo. Results are fabricated by a
deterministic formula — they are NOT real experimental results."""

import argparse
import hashlib
import json
import os
import random

import researchvc as rvc

p = argparse.ArgumentParser()
p.add_argument("--method", default="baseline", choices=["baseline", "normalized", "char-tokenizer"])
p.add_argument("--seed", type=int, default=1)
p.add_argument("--data", default="data/mlqa_indic_test.jsonl")
p.add_argument("--config", default="configs/base.json")
a = p.parse_args()

cfg = json.load(open(a.config))
records = [json.loads(line) for line in open(a.data)]
version_bias = 0.0 if len(records) < 100 else 0.026  # v2 has cleaner labels → higher synthetic scores
base = {"baseline": {"bn": 0.670, "hi": 0.701, "ml": 0.612},
        "normalized": {"bn": 0.712, "hi": 0.704, "ml": 0.655},
        "char-tokenizer": {"bn": 0.590, "hi": 0.610, "ml": 0.603}}[a.method]
rng = random.Random(hashlib.sha256(f"{a.method}:{a.seed}:{len(records)}".encode()).digest())

with rvc.start_run(name=a.method, config={**cfg, "method": a.method, "seed": a.seed}) as run:
    run.log_dataset(a.data)
    for step in range(1, 6):
        run.log_metric("train_loss", round(1.2 / step + rng.uniform(-0.02, 0.02), 4), step=step)
    res = {}
    for lang, acc in base.items():
        v = round(acc + version_bias + rng.uniform(-0.006, 0.006), 4)
        res[f"accuracy_{lang}"] = v
        run.log_metric(f"accuracy_{lang}", v)
    res["accuracy"] = round(sum(res.values()) / 3, 4)
    run.log_metric("accuracy", res["accuracy"])
    if a.method == "char-tokenizer" and a.seed >= 2:
        raise RuntimeError("synthetic failure: loss diverged (NaN) at step 3")
    os.makedirs("results", exist_ok=True)
    json.dump(res, open(f"results/{a.method}_seed{a.seed}.results.json", "w"), indent=2, sort_keys=True)
print(json.dumps(res))
