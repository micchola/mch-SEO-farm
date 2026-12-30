#!/usr/bin/env python3
"""MCH pSEO b50 (30/12, prep 18:00): 5 articoli verticale a più volume (oss + confronti su nicchie ad alto volume: bar, pizzerie, parrucchieri, estetisti).
qwen2.5:3b via pseo_one.py (resume-safe). Log -> output su stdout (cron lo sposta su logs/).
"""
import subprocess, sys

BATCH50 = [
    ("oss-bar", "Software Open Source per Bar", "bar"),
    ("oss-pizzerie", "Software Open Source per Pizzerie", "pizzerie"),
    ("oss-parrucchieri", "Software Open Source per Parrucchieri", "parrucchieri"),
    ("oss-estetisti", "Software Open Source per Estetisti", "estetisti"),
    ("confronti-bar", "Software per Bar: quale scegliere (confronto)", "bar"),
]

rcs = []
for slug, nome, settore in BATCH50:
    r = subprocess.run([sys.executable, "scripts/pseo_one.py", slug, nome, settore])
    rcs.append((slug, r.returncode))

print(f"b50 DONE: {[(s, 'OK' if c == 0 else f'rc={c}') for s, c in rcs]}")
