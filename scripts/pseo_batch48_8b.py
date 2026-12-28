#!/usr/bin/env python3
"""MCH pSEO batch48 (afternoon prep 25/12 18:00) — 5 verticali whatsapp-* (gap famiglia), qwen3:8b ONLY.
RAM-safe (N95 14GB). Strategia CHUNKED (pattern batch47_8b):
  8b non supera ~480w in un colpo -> ogni articolo in 2 chiamate (sezioni 1-4 poi 5-8),
  concatenazione -> ~600-1100w. QC sulla concatenazione (>=560w, frontmatter, indice,
  >=5 H2, <=1200w, anti-riempitivo). NP escala su retry (900->1200->1500).
La famiglia whatsapp-* era a 5/23 verticali; i 5 slugs qui NON collidono con quelli
già presenti (estetisti, palestre, parrucchieri, pmi, ristoranti) e proseguono il
fill della famiglia (pattern b51). Push locale: content/ + apps/ (deploy Vercel = riga ship dopo QC).
"""
import os, re, json, time, subprocess, datetime, urllib.request, sys

BASE = "/home/impact/mch/seo-farm"
CONTENT = f"{BASE}/content"
APPS = f"{BASE}/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/pseo_batch48_8b.log"
OLLAMA = "http://127.0.0.1:11434"
M8 = "qwen2.5:3b"
WAIT_S = 12
QUEUE = [
    ("whatsapp-farmacie",           "WhatsApp per farmacie",          "farmacia / parafarmacia"),
    ("whatsapp-idraulici",          "WhatsApp per idraulici",         "impresa idraulica / manutentore"),
    ("whatsapp-studi-medici",       "WhatsApp per studi medici",       "studio medico / ambulatorio"),
    ("whatsapp-agenzie-immobiliari","WhatsApp per agenzie immobiliari","agenzia immobiliare"),
    ("whatsapp-bar",                "WhatsApp per bar",               "bar / caffetteria"),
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
    subprocess.run(["curl","-s","-m","120",f"{OLLAMA}/api/generate","-d",
        json.dumps({"model":M8,"prompt":"warm","stream":False,"options":{"num_predict":1,"keep_alive":900}})],
        capture_output=True, text=True)
    return True

def call8b(prompt, np_, curl_m=600):
    payload = {"model": M8, "prompt": prompt, "stream": False,
              "options": {"num_predict": np_, "temperature": 0.7, "keep_alive": 900}}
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
        np_ = [1200, 1500, 1800][min(attempt, 2)]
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
    with open(f"/tmp/pseo_{slug}_draft.md","w") as f: f.write(txt)
    return "qc_fail"

def main():
    log(f"=== pSEO batch48: {len(QUEUE)} whatsapp-gap, 3b CHUNKED, NP-escal ===")
    if not warm8b():
        log("Ollama non pronto -> abort"); sys.exit(1)
    ok = 0
    for slug, name, setto in QUEUE:
        res = make_article(slug, name, setto)
        if res in ("ok","exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
            warm8b()
    log(f"=== fine batch48: {ok}/{len(QUEUE)} (DONE-FLAG) ===")
    if ok:
        subprocess.run(["git","-C",BASE,"add","content/settore","apps/seo-farm/content/settore"], capture_output=True)
        g = subprocess.run(["git","-C",BASE,"commit",
            "-m", f"pSEO b48 (afternoon 25/12): {ok} whatsapp-gap 3b-chunked (farmacie/idraulici/studi-medici/agenzie-immobiliari/bar)"],
            capture_output=True, text=True)
        log(f"git: {g.stdout.strip()[:140] or g.stderr.strip()[:140]}")

if __name__ == "__main__":
    main()
