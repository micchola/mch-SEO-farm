#!/usr/bin/env python3
"""MCH pSEO batch47 (afternoon prep 22/12 18:00) — 5 verticali ERP-gap, qwen3:8b ONLY.
RAM-safe (N95 14GB, 0 swap in uso). Strategia CHUNKED (pattern batch45b):
  8b non supera ~480w in un colpo -> ogni articolo in 2 chiamate (sezioni 1-4 poi 5-8),
  concatenazione -> ~600-1100w. QC sulla concatenazione (>=560w, frontmatter, indice,
  >=5 H2, <=1200w, anti-riempitivo). NP escala su retry (900->1200->1500).
I 5 slugi non collidono col deep notturno 21/12 (studi-legali/dentistici/barbieri/bar/artigiani)
e coprono le nicchie di lead del batch31 (idraulici/estetisti/studi-commerciali) + 2 high-value.
Push locale: content/ + apps/ (deploy Vercel = riga ship dopo QC).
"""
import os, re, json, time, subprocess, datetime, urllib.request, sys

BASE = "/home/impact/mch/seo-farm"
CONTENT = f"{BASE}/content"
APPS = f"{BASE}/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/pseo_batch47_8b.log"
OLLAMA = "http://127.0.0.1:11434"
M8 = "qwen3:8b-q4_K_M"
WAIT_S = 12
QUEUE = [
    ("erp-idraulici",          "ERP per idraulici",           "impresa edile / idraulica"),
    ("erp-estetisti",          "ERP per estetisti",           "studio estetico / centro benessere"),
    ("erp-studi-commerciali",  "ERP per studi commerciali",   "studio di consulenza / commercialista"),
    ("erp-farmacie",           "ERP per farmacie",            "farmacia / parafarmacia"),
    ("erp-fisioterapisti",     "ERP per fisioterapisti",      "studio di fisioterapia / riabilitazione"),
]

def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def avail_mb():
    try:
        with open("/proc/meminfo") as f:
            for ln in f:
                if ln.startswith("MemAvailable:"):
                    return int(ln.split()[1]) // 1024
    except Exception:
        pass
    return 99999

def warm8b():
    try:
        urllib.request.urlopen(OLLAMA + "/api/tags", timeout=20).read()
    except Exception as e:
        log(f"Ollama down? {e}"); return False
    subprocess.run(["curl","-s","-m","90",f"{OLLAMA}/api/generate","-d",
        json.dumps({"model":M8,"prompt":"warm","stream":False,"options":{"num_predict":1,"keep_alive":600}})],
        capture_output=True, text=True)
    return True

def call8b(prompt, np_, curl_m=420):
    payload = {"model": M8, "prompt": prompt, "stream": False,
              "options": {"num_predict": np_, "temperature": 0.7}}
    r = subprocess.run(["curl","-s","-m",str(curl_m),f"{OLLAMA}/api/generate","-d",json.dumps(payload)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None, f"curl rc={r.returncode}"
    try:
        return json.loads(r.stdout).get("response","").strip(), "ok"
    except Exception:
        return None, f"json {len(r.stdout)}b"

def qc_check(txt):
    wc = len(txt.split())
    if wc < 560:   return False, f"troppo corto ({wc}w, min 560)"
    if not txt.startswith("---"):  return False, "manca frontmatter"
    if "In questo articolo:" not in txt:  return False, "manca indice"
    if txt.count("## ") < 5:  return False, f"poche sezioni ({txt.count('## ')})"
    low = txt.lower()
    if len(re.findall(r"\b(software|strumento|soluzione|efficienza)\b", low)) > 4:  return False, "riempitivo"
    if wc > 1200:  return False, f"troppo lungo ({wc}w)"
    return True, f"{wc}w"

P1 = """Sei Chopper, redattore SEO B2B per MCH (automazioni AI per PMI).
Scrivi in italiano la PRIMA META' di un articolo pSEO su keyword "{kw}".
Argomento: {name}. Nicchia: {settore}.

Output (SOLO questa parte, nessun commento meta, niente backtick):
- Frontmatter YAML: title (contiene "{name}", max 60 char), description (150-155 char, con la keyword), slug: {slug}
- H1 = title.
- Riga: "In questo articolo:" + 5 link markdown [Sezione](#ancora).
- Esattamente 4 sezioni H2, ognuna 85-110 parole, concrete. La prima H2 = "Cosa e' {name} e come funziona".
- Niente tabella ne' callout in questa parte (li mettera' la seconda meta').
- Vietate ripetizioni di "software/strumento/soluzione/efficienza" (max 1-2)."""

P2 = """Stai COMPLETANDO l'articolo pSEO su "{name}" (nicchia {settore}, slug {slug}) gia' iniziato (le sezioni 1-4 esistono).
Scrivi SOLO la SECONDA META' in italiano. NON ripetere frontmatter, H1, indice ne' le sezioni 1-4.

Output (SOLO questa parte, nessun commento meta, niente backtick):
- Altre 4 sezioni H2 (5,6,7,8), ognuna 85-110 parole concrete:
  es. "Prezzi e costi tipici", "Come scegliere il provider giusto", "Vantaggi per {settore}", "Domande frequenti (FAQ)".
- Una tabella Markdown a 4 righe (colonne: Opzione | Ideale per | Costo indicativo | Nota).
- Una lista a bullet (4-6 voci).
- Un callout (riga che inizia con "> ").
- Chiusura di 2-3 frasi, invito all'azione leggero, niente CTA urlate.
- Vietate ripetizioni di "software/strumento/soluzione/efficienza"."""

def make_article(slug, name, settore):
    kw = name
    p = f"{CONTENT}/settore/{slug}.md"
    if os.path.exists(p):
        log(f"{slug}: esiste gia', salto"); return "exists"
    t0 = time.time()
    txt = ""
    for attempt in range(3):
        if avail_mb() < 1500:
            log(f"{slug}: RAM bassa ({avail_mb()}MB), attendo 60s"); time.sleep(60); continue
        np_ = [900, 1200, 1500][min(attempt, 2)]
        a, ea = call8b(P1.format(kw=kw,name=name,slug=slug,settore=settore), np_)
        if not a:
            log(f"{slug} P1: {ea} — retry attempt={attempt+1} NP={np_}"); time.sleep(WAIT_S); continue
        b, eb = call8b(P2.format(kw=kw,name=name,slug=slug,settore=settore), np_)
        if not b:
            log(f"{slug} P2: {eb} — retry attempt={attempt+1} NP={np_}"); time.sleep(WAIT_S); continue
        b = re.sub(r"^---.*?---\n", "", b, count=1, flags=re.S)
        b = re.sub(r"^#\s+.*\n", "", b, count=1)
        b = re.sub(r"^In questo articolo:.*?\n", "", b, count=1)
        txt = a.strip() + "\n\n" + b.strip()
        qc, qerr = qc_check(txt)
        if qc:
            with open(p, "w") as f: f.write(txt + "\n")
            log(f"{slug}: OK ({qc}w, P1={len(a.split())}w P2={len(b.split())}w, {time.time()-t0:.0f}s) attempt={attempt+1} NP={np_}")
            return "ok"
        log(f"{slug}: QC fallito {qerr} (P1={len(a.split())}w P2={len(b.split())}w) — retry attempt={attempt+1}")
        time.sleep(WAIT_S)
    # salva ultimo draft per ispezione
    with open(f"/tmp/pseo_{slug}_draft.md","w") as f: f.write(txt)
    return "qc_fail"

def main():
    log(f"=== pSEO batch47: {len(QUEUE)} ERP-gap, 8b CHUNKED, NP-escal ===")
    if not warm8b():
        log("Ollama non pronto -> abort"); sys.exit(1)
    ok = 0
    for slug, name, setto in QUEUE:
        res = make_article(slug, name, setto)
        if res in ("ok","exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
            warm8b()
    log(f"=== fine batch47: {ok}/{len(QUEUE)} (DONE-FLAG) ===")
    if ok:
        subprocess.run(["git","-C",BASE,"add","content/settore","apps/seo-farm/content/settore"], capture_output=True)
        g = subprocess.run(["git","-C",BASE,"commit",
            "-m", f"pSEO b47 (afternoon 22/12): {ok} ERP-gap 8b-chunked (idraulici/estetisti/studi-commerciali/farmacie/fisioterapisti)"],
            capture_output=True, text=True)
        log(f"git: {g.stdout.strip()[:140] or g.stderr.strip()[:140]}")

if __name__ == "__main__":
    main()
