#!/usr/bin/env python3
"""MCH pSEO — Deep batch30 (deep 11/12 22:00): 5 NUOVI articoli pSEO settoriali.
~186 slug in content/settore dopo batch29 (5 marketing-*, live 10/12).
Strategia batch30: espansione categoria ecommerce (oggi 1 solo file, gap
massiccio) su keyword ad alto volume (delivery/ordini online pizzeria e
ristorante) + chiusura gap griglia su nicchie outreach MCH (artigiani ~87
lead DB, studi commerciali ~88+84 lead DB, corsi-e-scuole B2B educazione).
Candidati batch30 (verificati liberi in content/settore, 11/12 22:00):
  primari: ecommerce-pizzerie, ecommerce-ristoranti,
           fidelizzazione-corsi-e-scuole, email-marketing-artigiani,
           preventivi-studi-commerciali
  backup:  preventivi-corsi-e-scuole, preventivi-barbieri,
           fidelizzazione-artigiani, email-marketing-fisioterapisti,
           fidelizzazione-fabbri
Stesso prompt/setting collaudato batch17-29:
generate_batch.PROMPT_SECTOR_V2 + blocco strutturale H2 obbligatori.
Ollama qwen3:8b-q4_K_M (think off, num_ctx 4096, num_predict 2400, timeout
1500s — ~12-14 min/articolo su N95). QC gate inline + QC-warn.
Sincronizza content/settore -> apps/seo-farm/content/settore.
Uso: cd /home/impact/mch/seo-farm/scripts && OLLAMA_MODEL=qwen3:8b-q4_K_M python3 deep_pseo_batch30.py
"""
import json, os, sys, time, urllib.request, shutil
import generate_batch as gb

OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'qwen3:8b-q4_K_M')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..'))

SETTORE = os.path.join(REPO, 'content', 'settore')
APPS = os.path.join(REPO, 'apps', 'seo-farm', 'content', 'settore')
os.makedirs(SETTORE, exist_ok=True)
os.makedirs(APPS, exist_ok=True)

# Candidati batch30 (deep 11/12): 5 primari + 5 backup.
# Verificato 11/12 22:00: nessuno dei 10 slug presente in content/settore.
CANDIDATI = [
    ('ecommerce', 'pizzerie'),            # gap categoria ecommerce (1 file), high-volume delivery
    ('ecommerce', 'ristoranti'),          # ordini online ristoranti, high-volume
    ('fidelizzazione', 'corsi-e-scuole'), # chiude griglia fidelizzazione (gap)
    ('email-marketing', 'artigiani'),     # gap griglia email + nicchia outreach artigiani
    ('preventivi', 'studi-commerciali'),  # gap griglia preventivi + nicchia outreach commercialisti
    # backup (usati solo se un primario è già esistente o QC-fatal)
    ('preventivi', 'corsi-e-scuole'),
    ('preventivi', 'barbieri'),
    ('fidelizzazione', 'artigiani'),
    ('email-marketing', 'fisioterapisti'),
    ('fidelizzazione', 'fabbri'),
]
N_CERCATI = 5
QC_JSON = os.path.join(REPO, 'logs', 'pseo_batch30_qc.json')


def ollama_call(prompt, max_tokens=2400, retries=3):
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
                result = json.load(r)
            last = result.get('response', '')
            if len(last) >= 300:
                return last
            print(f'  ⚠️ output corto ({len(last)} chars) — retry {attempt+1}/{retries}', file=sys.stderr)
            time.sleep(5)
        except Exception as e:
            print(f'  ❌ Ollama: {e} — retry {attempt+1}/{retries}', file=sys.stderr)
            time.sleep(30)
    return last


def qc_fatal(text):
    issues = []
    words = len(text.split())
    if words < 400:
        issues.append(f'word_count={words}')
    n_h2 = text.count('\n## ')
    if n_h2 < 3:
        issues.append(f'h2={n_h2}')
    if '|' not in text:
        issues.append('no_table')
    low = text.lower()
    if not any(m in low for m in ('faq', 'domande', 'q&a', 'frequently asked')):
        issues.append('no_faq')
    return issues


def qc_warn(text):
    warns = []
    for p in ('TOOL_X', 'TOOL_1', 'TOOL_2', '[link]', '[LINK', '[Tool]', '[tool]', '[tool entry]', '[tool pro]', '[DISCLAIMER', '[X]'):
        if p in text:
            warns.append(f'placeholder {p}')
    if 'software' not in text.lower():
        warns.append('missing software')
    return warns


def main():
    existing = {f[:-3] for f in os.listdir(SETTORE) if f.endswith('.md')}
    targets = []
    seen = set()
    for c, s in CANDIDATI:
        slug = f'{c}-{s}'
        if slug in existing or slug in seen:
            continue
        targets.append((c, s))
        seen.add(slug)
    if not targets:
        print('  ❌ nessun nuovo candidato disponibile', file=sys.stderr); return
    print(f'🚀 Deep pSEO batch30 — {OLLAMA_MODEL} — {len(targets)} candidati, genero finché non ne ho {N_CERCATI} OK', file=sys.stderr)
    for c, s in targets:
        print(f'   → {c}-{s}', file=sys.stderr)

    ok, fail, overwrote = 0, 0, 0
    report = []
    for i, (category, sector) in enumerate(targets, 1):
        if ok >= N_CERCATI:
            break
        slug = f'{category}-{sector}'
        path = os.path.join(SETTORE, f'{slug}.md')
        prompt = gb.PROMPT_SECTOR_V2.format(category=category, sector=sector)
        prompt += ("\nRICORDO STRUTTURALE (obbligatorio, non saltare NESSUNA sezione della struttura sopra): "
                   "devi includere ESATTAMENTE questi H2 in quest'ordine: "
                   "'## Come scegliere' (3 criteri), '## I 10 tool' (10 tool reali con prezzi/pro/contro), "
                   "'## Tabella confronto' (tabella markdown a 4 colonne), "
                   "'## Il nostro consiglio', '## FAQ' (3 domande in grassetto con risposta). "
                   "Chiudi con la riga di disclaimer.")
        t0 = time.time()
        content = ollama_call(prompt, 2400, retries=3)
        elapsed = time.time() - t0
        fatal = qc_fatal(content)
        warns = qc_warn(content)
        entry = {'slug': slug, 'status': None, 'seconds': round(elapsed, 1),
                 'words': len(content.split()), 'chars': len(content), 'fatal': fatal, 'warns': warns}
        if fatal:
            fail += 1
            entry['status'] = 'qc_fatal'
            report.append(entry)
            print(f'  [{i}/{len(targets)}] {slug} ⚠️ QC-fatal: {fatal} ({elapsed:.0f}s) — NON scritto', file=sys.stderr)
            continue
        with open(path, 'w') as f:
            f.write(content)
        ok += 1
        app_path = os.path.join(APPS, f'{slug}.md')
        existed_app = os.path.exists(app_path)
        shutil.copy2(path, app_path)
        if existed_app:
            overwrote += 1
        entry['status'] = 'ok'
        report.append(entry)
        w = f' ℹ️ QC-warn: {warns}' if warns else ''
        print(f'  [{i}/{len(targets)}] {slug} ✅ ({elapsed:.0f}s, {entry["words"]} parole, {len(content):,} chars){w} — sync su apps/', file=sys.stderr)
        time.sleep(1)

    os.makedirs(os.path.dirname(QC_JSON), exist_ok=True)
    with open(QC_JSON, 'w') as f:
        json.dump({'model': OLLAMA_MODEL, 'generated': time.strftime('%Y-%m-%d %H:%M'),
                   'ok': ok, 'fail': fail, 'overwrote': overwrote, 'articles': report}, f, ensure_ascii=False, indent=2)
    print(f'\n📊 Deep pSEO batch30: {ok} OK, {fail} QC-fail, {overwrote} overwrote (target {N_CERCATI})', file=sys.stderr)
    print(f'   → {SETTORE} (+ sync su {APPS})', file=sys.stderr)
    print(f'   → QC report: {QC_JSON}', file=sys.stderr)


if __name__ == '__main__':
    main()
