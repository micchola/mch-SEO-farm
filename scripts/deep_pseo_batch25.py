#!/usr/bin/env python3
"""
MCH Deep Run 7/12 (22:00-01:00) — PSEO batch25 (5 articoli nuovi, qwen3:8b)
Strategia: chiudi i gap di 'preventivi' (alta intenzione) su palestre e pasticcerie,
e aggiungi 'marketing' ai 3 settori locali a volume massimo: ristoranti,
agenzie immobiliari, palestre. Tutti 5 i slug sono NUOVI (non nei 161 esistenti).
"""
import json, os, sys, time, urllib.request, datetime

OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'qwen3:8b-q4_K_M')

sys.path.insert(0, os.path.dirname(__file__))
from generate_batch import PROMPT_SECTOR_V2

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'content', 'settore')
QC = os.path.join(BASE, 'logs', 'pseo_batch25_qc.json')
NUM_PREDICT = int(os.environ.get('OLLAMA_NUM_PREDICT', '900'))

CANDIDATES = [
    ('preventivi', 'palestre'),
    ('preventivi', 'pasticcerie'),
    ('marketing', 'ristoranti'),
    ('marketing', 'agenzie-immobiliari'),
    ('marketing', 'palestre'),
]


def ollama_call(prompt, max_tokens=1200, retries=3):
    last = ''
    for attempt in range(retries):
        try:
            payload = json.dumps({"model": OLLAMA_MODEL, "prompt": prompt,
                                  "stream": False, "think": False,
                                  "options": {"num_ctx": 4096, "num_predict": max_tokens,
                                              "temperature": 0.7}})
            req = urllib.request.Request(f"{OLLAMA_URL}/api/generate",
                data=payload.encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=1500) as r:
                last = json.load(r).get('response', '')
            if len(last) >= 300:
                if last.lstrip().startswith('Thinking'):
                    last = last.split('Response:', 1)[-1]
                return last
            print(f'  ⚠️ output corto ({len(last)} chars) — retry {attempt+1}/{retries}')
            time.sleep(5)
        except Exception as e:
            print(f'  ❌ Ollama: {e} — retry {attempt+1}/{retries}')
            time.sleep(30)
    return last


def qc_text(t):
    checks = {
        'words': len(t.split()),
        'has_square_brackets': bool(__import__('re').search(r'\[[^\]]+\]', t)),
        'software_count': t.lower().count('software'),
        'has_disclaimer': 'affiliate' in t.lower(),
    }
    checks['pass'] = checks['words'] >= 400 and not checks['has_square_brackets'] and checks['software_count'] >= 2 and checks['has_disclaimer']
    return checks


def main():
    os.makedirs(OUT, exist_ok=True)
    existing = set(f[:-3] for f in os.listdir(OUT) if f.endswith('.md'))
    results, overwrote = [], 0
    for i, (cat, sec) in enumerate(CANDIDATES, 1):
        slug = f"{cat}-{sec}"
        if slug in existing:
            print(f"  [skip] {slug} già esiste")
            continue
        print(f"  [{i}/{len(CANDIDATES)}] {slug} — Ollama qwen3:8b ...", flush=True)
        prompt = PROMPT_SECTOR_V2.format(category=cat, sector=sec)
        t0 = time.time()
        try:
            c = ollama_call(prompt)
        except Exception as e:
            print(f"    ❌ Ollama error: {e}")
            results.append({'slug': slug, 'status': 'fail', 'error': str(e)})
            continue
        dt = time.time() - t0
        qc = qc_text(c)
        ok = qc['pass']
        with open(os.path.join(OUT, f"{slug}.md"), 'w') as f:
            f.write(c)
        results.append({'slug': slug, 'status': 'ok' if ok else 'weak',
                        'time': round(dt, 1), **qc})
        print(f"    {'✅' if ok else '⚠️'} {dt:.0f}s, {qc['words']} parole, brackets={qc['has_square_brackets']}, software={qc['software_count']}")
        time.sleep(1)
    summary = {
        'date': datetime.datetime.now().isoformat(),
        'model': OLLAMA_MODEL,
        'candidates': [f"{c}-{s}" for c, s in CANDIDATES],
        'generated': len(results),
        'ok': sum(1 for r in results if r.get('status') == 'ok'),
        'weak': sum(1 for r in results if r.get('status') == 'weak'),
        'fail': sum(1 for r in results if r.get('status') == 'fail'),
        'overwrote': overwrote,
        'articles': results,
    }
    with open(QC, 'w') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n✅ batch25: {summary['ok']} ok / {summary['weak']} weak / {summary['fail']} fail — QC → {QC}")


if __name__ == '__main__':
    main()
