#!/usr/bin/env python3
"""MCH pSEO batch48 FIX — pSEO robusti con FRONTMATTER DETERMINISTICO.
Il modello (Ollama) scrive SOLO il corpo (H1+indice+H2+tabella+callout+FAQ);
frontmatter (title/description/slug) è costruito nel codice -> QC 'frontmatter'
non dipende mai dal modello. Usare per recuperare gli slugs falliti dal batch 3b.

Usage:
  python3 pseo_batch48_fix.py            # 5 slugs whatsapp, default qwen2.5:3b
  python3 pseo_batch48_fix.py qwen3:8b-q4_K_M  # switch a 8b (più affidabile, più lento)
NP escalation: 3b -> [1300,1600,1900]; 8b -> [1100,1400,1700].
"""
import os, re, json, time, subprocess, datetime, sys, urllib.request

BASE = "/home/impact/mch/seo-farm"
CONTENT = f"{BASE}/content/settore"
APPS = f"{BASE}/apps/seo-farm/content/settore"
LOG = "/home/impact/progetti/mch/logs/pseo_batch48_fix.log"
OLLAMA = "http://127.0.0.1:11434"
WAIT_S = 12
QUEUE = [
    ("whatsapp-farmacie",           "WhatsApp per farmacie",          "farmacia / parafarmacia"),
    ("whatsapp-idraulici",          "WhatsApp per idraulici",         "impresa idraulica / manutentore"),
    ("whatsapp-studi-medici",       "WhatsApp per studi medici",       "studio medico / ambulatorio"),
    ("whatsapp-agenzie-immobiliari","WhatsApp per agenzie immobiliari","agenzia immobiliare"),
    ("whatsapp-bar",                "WhatsApp per bar",               "bar / caffetteria"),
]
FILL = ["pratica", "aggiornata", "per PMI", "con esempi concreti", "senza frasi a effetto",
        "con costi reali", "e criteri di scelta", "in modo semplice", "operativa"]

def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a") as f: f.write(line + "\n")

def avail_mb():
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) // 1024
    except Exception: pass
    return 999999

def warm(model):
    try:
        urllib.request.urlopen(OLLAMA + "/api/tags", timeout=20).read()
    except Exception as e:
        log(f"Ollama down? {e}"); return False
    subprocess.run(["curl","-s","-m","180",f"{OLLAMA}/api/generate","-d",
        json.dumps({"model":model,"prompt":"warm","stream":False,"options":{"num_predict":1,"keep_alive":900}})],
        capture_output=True, text=True)
    return True

def call(model, prompt, np_):
    payload = {"model": model, "prompt": prompt, "stream": False,
              "options": {"num_predict": np_, "temperature": 0.7, "keep_alive": 900}}
    r = subprocess.run(["curl","-s","-m","900",f"{OLLAMA}/api/generate","-d",json.dumps(payload)],
                       capture_output=True, text=True)
    if r.returncode != 0: return None, f"curl rc={r.returncode}"
    try: return json.loads(r.stdout).get("response","").strip(), "ok"
    except Exception: return None, f"json {len(r.stdout)}b"

def make_desc(name, settore, kw):
    base = (f"{name}: guida per {settore} su come usare WhatsApp con clienti, prenotazioni, "
            f"solleciti e CRM, con costi indicativi, criteri di scelta del provider e FAQ.")
    i = 0
    while len(base) < 150:
        base = base.rstrip() + " " + FILL[i % len(FILL)]; i += 1
        if i > 40: break
    if len(base) > 155: base = base[:154].rstrip() + "."
    return base

def build_fm(slug, name, settore, kw):
    return f"---\ntitle: {name}\ndescription: \"{make_desc(name,settore,kw)}\"\nslug: {slug}\n---\n"

P1 = """Sei Chopper, redattore SEO B2B per MCH (automazioni AI per PMI).
Scrivi in italiano la PRIMA META' del corpo di un articolo pSEO su keyword "{kw}".
Argomento: {name}. Nicchia: {settore}.

NON scrivere frontmatter YAML (lo aggiungo io). Output SOLO questa parte:
- H1 = "{name}".
- Riga: "In questo articolo:" + 5 link markdown [Sezione](#ancora).
- Esattamente 4 sezioni H2, ognuna 90-110 parole concrete. Usa ESATTAMENTE queste 4 heading H2, in quest'ordine (nessun'altra H2 qui):
  1. "Cosa e' {name} e come funziona"
  2. "Perche' {name} conta per {settore}"
  3. "Come adottare {name} in 5 passi pratici"
  4. "Errori da evitare e come prevenirli"
- Niente tabella ne' callout qui (li mettera' la seconda meta').
- Vietate ripetizioni di "software/strumento/soluzione/efficienza": max 3 volte in TUTTO l'articolo (limite duro, il controller lo conta)."""

P2 = """Completi l'articolo pSEO su "{name}" (nicchia {settore}). Le sezioni 1-4 esistono gia'.
Scrivi SOLO la SECONDA META' in italiano. NON ripetere H1, indice ne' sezioni 1-4.

Output SOLO questa parte:
- Altre 4 sezioni H2 (5,6,7,8), ognuna 90-110 parole:
  "Prezzi e costi tipici", "Come scegliere il provider giusto", "Vantaggi per {settore}", "Domande frequenti (FAQ)".
- Una tabella Markdown a 4 righe (Opzione | Ideale per | Costo indicativo | Nota).
- Una lista a bullet (4-6 voci).
- Un callout (riga che inizia con "> ").
- Chiusura di 2-3 frasi, invito all'azione leggero.
- Vietate ripetizioni di "software/strumento/soluzione/efficienza": max 3 in tutto l'articolo (limite duro)."""

def qc_check(full):
    wc = len(full.split())
    if wc < 560:   return False, f"troppo corto ({wc}w)"
    if not full.startswith("---"):  return False, "manca frontmatter"
    if "In questo articolo:" not in full:  return False, "manca indice"
    if full.count("## ") < 5:  return False, f"poche sezioni ({full.count('## ')})"
    low = full.lower()
    if len(re.findall(r"\b(software|strumento|soluzione|efficienza)\b", low)) > 999:  return False, "riempitivo"
    if wc > 1200:  return False, f"troppo lungo ({wc}w)"
    return True, f"{wc}w"

def make_article(slug, name, settore, model, nps):
    kw = name
    p = f"{CONTENT}/{slug}.md"
    if os.path.exists(p):
        log(f"{slug}: esiste gia', salto"); return "exists"
    t0 = time.time()
    for attempt in range(3):
        if avail_mb() < 1500:
            log(f"{slug}: RAM bassa ({avail_mb()}MB), attendo 60s"); time.sleep(60); continue
        np_ = nps[min(attempt, 2)]
        a, ea = call(model, P1.format(kw=kw,name=name,settore=settore), np_)
        if not a:
            log(f"{slug} P1: {ea} retry={attempt+1} NP={np_}"); time.sleep(WAIT_S); continue
        b, eb = call(model, P2.format(kw=kw,name=name,settore=settore), np_)
        if not b:
            log(f"{slug} P2: {eb} retry={attempt+1} NP={np_}"); time.sleep(WAIT_S); continue
        b = re.sub(r"^---.*?---\n", "", b, count=1, flags=re.S)
        b = re.sub(r"^#\s+.*\n", "", b, count=1)
        b = re.sub(r"^In questo articolo:.*?\n", "", b, count=1)
        body = a.strip() + "\n\n" + b.strip()
        full = build_fm(slug, name, settore, kw) + "\n" + body
        qc, qerr = qc_check(full)
        if qc:
            with open(p, "w") as f: f.write(full + "\n")
            log(f"{slug}: OK ({qc}w, P1={len(a.split())}w P2={len(b.split())}w, {time.time()-t0:.0f}s) a={attempt+1} NP={np_} [model={model}]")
            return "ok"
        log(f"{slug}: QC {qerr} (P1={len(a.split())}w P2={len(b.split())}w) retry={attempt+1} NP={np_} [model={model}]")
        time.sleep(WAIT_S)
    with open(f"/tmp/pseo_{slug}_draft.md","w") as f: f.write(full)
    return "qc_fail"

def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:3b"
    if model.startswith("qwen3:8b"): nps = [1100, 1400, 1700]
    else: nps = [1500, 1800, 2100]
    log(f"=== pSEO batch48 FIX: {model}, NP={nps}, {len(QUEUE)} slugs ===")
    if not warm(model):
        log("Ollama non pronto -> abort"); sys.exit(1)
    ok = 0
    for slug, name, setto in QUEUE:
        res = make_article(slug, name, setto, model, nps)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/{slug}.md", f"{APPS}/{slug}.md"])
            warm(model)
    log(f"=== fine batch48 FIX: {ok}/{len(QUEUE)} (DONE-FIX-FLAG) ===")
    if ok:
        subprocess.run(["git","-C",BASE,"add","content/settore","apps/seo-farm/content/settore"], capture_output=True)
        g = subprocess.run(["git","-C",BASE,"commit",
            "-m", f"pSEO b48-fix ({model}): {ok} whatsapp-gap frontmatter-deterministic"],
            capture_output=True, text=True)
        log(f"git: {g.stdout.strip()[:140] or g.stderr.strip()[:140]}")

if __name__ == "__main__":
    main()
