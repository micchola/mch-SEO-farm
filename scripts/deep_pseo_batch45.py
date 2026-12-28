#!/usr/bin/env python3
"""MCH Deep Research - pSEO batch45: 5 articoli nuovi in famiglie a gap.

Famiglia con piu' gap = pos-* (16 su 22 nicchie). Keyword a volume commerciale
("POS per X"). Prompt calibrato sul limite <600 parole di qwen3:8b (min 700 parole,
8 sezioni, num_predict alto) + fallback per-slug su qwen3:14b se 8b non passa QC.
Strategy: Ollama per la generazione (non Gemini). Push locale + git.
"""
import os, re, json, time, subprocess, datetime, urllib.request, sys

BASE = "/home/impact/mch/seo-farm"
CONTENT = f"{BASE}/content"
APPS = f"{BASE}/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/deep_pseo_batch45.log"
OLLAMA = "http://127.0.0.1:11434"
M8 = os.environ.get("OLLAMA_MODEL", "qwen3:8b-q4_K_M")
M14 = "qwen3:14b"
NP8 = int(os.environ.get("OLLAMA_NUM_PREDICT_8B", "1500"))
NP14 = int(os.environ.get("OLLAMA_NUM_PREDICT_14B", "1900"))
WAIT_S = 15

# 5 gap POS (nicchie ancora senza pos-*) + closes batch44 QC-fail (fisioterapisti)
QUEUE = [
    ("pos-fisioterapisti",     "POS per fisioterapisti",       "POS per fisioterapisti"),
    ("pos-officine-auto",      "POS per officine auto",        "POS per officine auto"),
    ("pos-agenzie-immobiliari","POS per agenzie immobiliari",  "POS per agenzie immobiliari"),
    ("pos-artigiani",          "POS per artigiani",            "POS per artigiani"),
    ("pos-corsi-e-scuole",     "POS per corsi e scuole",       "POS per corsi e scuole"),
]


def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def ollama_alive():
    try:
        r = urllib.request.urlopen(OLLAMA + "/api/tags", timeout=20)
        return r.status == 200
    except Exception as e:
        log(f"Ollama down? {e}")
        return False


def qc_check(txt):
    wc = len(txt.split())
    if wc < 600:
        return False, f"troppo corto ({wc}w, min 600)"
    if not txt.startswith("---"):
        return False, "manca frontmatter"
    if "In questo articolo:" not in txt:
        return False, "manca indice"
    if txt.count("## ") < 5:
        return False, "poche sezioni"
    low = txt.lower()
    if len(re.findall(r"\b(software|strumento|soluzione|efficienza)\b", low)) > 4:
        return False, "riempitivo"
    if wc > 1200:
        return False, f"troppo lungo ({wc}w, max ~1000)"
    return True, f"{wc}w"


PROMPT = """Sei Chopper, redattore SEO B2B per MCH (automazioni AI per PMI).
Scrivi un articolo pSEO in italiano, SEO-ottimizzato, su keyword "{kw}".
Argomento: {name}

REQUISITI (rispetta tutti):
- Frontmatter YAML: title (contiene la keyword "{name}", max 60 char), description (150-155 char, contiene la keyword), slug: {slug}
- H1 = title. Corpo: ALMENO 700 parole e NON piu' di 900 (mira a 750-880). Scrivi 8 sezioni H2.
- Ogni sezione H2: 80-110 parole, concreta, senza riempitivi.
- Prima riga dopo il frontmatter: "In questo articolo: " + 5 link markdown che puntano alle sezioni (Ancore: [[Sezione]]).
- Prima sezione H2 = "Cosa e' {name} e come funziona" (3-4 frasi).
- Includi: una tabella Markdown a 4 righe, 2 liste a bullet, 1 callout (blocco > ).
- Tono pratico e diretto. Vietate ripetizioni del termine "software/strumento/soluzione/efficienza" (max 1-2).
- Chiusura: 2-3 frasi, invito all'azione leggero (niente CTA marketing urlate).
- Output: SOLO il markdown completo, nessun commento meta, niente backtick di delimitazione."""


def gen_slug(slug, name, kw, model, np_, curl_m):
    p = f"{CONTENT}/settore/{slug}.md"
    if os.path.exists(p):
        log(f"{slug}: esiste gia', salto")
        return "exists"
    prompt = PROMPT.format(kw=kw, name=name, slug=slug)
    t0 = time.time()
    for attempt in range(2):
        payload = {"model": model, "prompt": prompt, "stream": False,
                   "options": {"num_predict": np_, "temperature": 0.6}}
        r = subprocess.run(
            ["curl", "-s", "-m", str(curl_m), f"{OLLAMA}/api/generate", "-d", json.dumps(payload)],
            capture_output=True, text=True)
        if r.returncode != 0:
            log(f"{slug} [{model}] curl rc={r.returncode}, riprovo"); time.sleep(WAIT_S); continue
        try:
            txt = json.loads(r.stdout).get("response", "")
        except Exception:
            log(f"{slug} [{model}] JSON Ollama non valido ({len(r.stdout)}b), riprovo"); time.sleep(WAIT_S); continue
        txt = txt.strip()
        if txt.lower().startswith("```"):
            txt = re.sub(r"^```[a-z]*\n?", "", txt)
            txt = re.sub(r"\n?```$", "", txt).strip()
        qc, qerr = qc_check(txt)
        if qc:
            with open(p, "w") as f:
                f.write(txt)
            log(f"{slug} [{model}]: OK ({qc}w, {time.time()-t0:.0f}s) attempt={attempt+1}")
            return "ok"
        log(f"{slug} [{model}]: QC fallito {qerr} — retry attempt={attempt+1}")
        time.sleep(WAIT_S)
    return "qc_fail"


def main():
    log(f"=== batch45: {len(QUEUE)} POS-gap, primario {M8} np={NP8}, fallback {M14} np={NP14} ===")
    if not ollama_alive():
        log("Ollama NON raggiungibile -> abort"); sys.exit(1)
    ok = 0
    for slug, name, kw in QUEUE:
        if ok >= 5:
            break
        res = gen_slug(slug, name, kw, M8, NP8, 900)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
            continue
        log(f"{slug}: 8b fallito -> fallback {M14}")
        res = gen_slug(slug, name, kw, M14, NP14, 1500)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
    log(f"=== fine batch45: {ok}/5 ===")
    if ok:
        subprocess.run(["git", "-C", BASE, "add", "content/settore", "apps/seo-farm/content/settore"],
                       capture_output=True)
        g = subprocess.run(["git", "-C", BASE, "commit",
                            "-m", f"deep pSEO b45: {ok} POS-gap nuovi (fisioterapisti/officine/agenzie/artigiani/corsi)"],
                           capture_output=True, text=True)
        log(f"git commit: {g.stdout.strip()[:100] or g.stderr.strip()[:100]}")


if __name__ == "__main__":
    main()
