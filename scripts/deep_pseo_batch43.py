#!/usr/bin/env python3
"""Deep pSEO batch43 — notturna 18/12 22:00 — Ollama qwen3:8b-q4_K_M.

5 keyword a volume (famiglia POS + booking, gap di copertura):
1. pos-farmacie
2. pos-studi-dentistici
3. pos-concessionari-auto
4. pos-fisioterapisti
5. booking-corsi-e-scuole
Backup (QC fail): pos-fabbri, pos-idraulici

Pattern: slug in content/settore, QC 5 regole + retry, copy in apps/, log.
"""
import os, re, subprocess, json, time, urllib.request, datetime

OLLAMA = "http://127.0.0.1:11434"
CONTENT = "/home/impact/mch/seo-farm/content"
APPS = "/home/impact/mch/seo-farm/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/deep_pseo_batch43.log"
CANDS = [
    ("pos-farmacie", "POS farmacie",
     "Come funziona un POS in farmacia: addebito carta, bancomat, contactless e NFC, incasso e rimborsi."),
    ("pos-studi-dentistici", "POS studi dentistici",
     "Come funziona un POS per studi dentistici: pagamenti di trattamenti e visite, parcelle, rimborsi e incassi contactless."),
    ("pos-concessionari-auto", "POS concessionari auto",
     "Come funziona un POS per concessionari auto: pagamenti acconto, saldi e finanziamenti con carta e bancomat."),
    ("pos-fisioterapisti", "POS fisioterapisti",
     "Come funziona un POS per studi di fisioterapia: incasso sedute e pacchetti, prenotazioni e pagamenti contactless."),
    ("booking-corsi-e-scuole", "prenotazioni corsi e scuole",
     "Come funziona una piattaforma di prenotazioni per corsi e scuole: iscrizioni, disponibilità, pagamenti e avvisi automatici."),
]
BACKUP = [
    ("pos-fabbri", "POS fabbri",
     "Come funziona un POS per fabbri: pagamenti di interventi, serrature e chiavi con carta, bancomat e contactless."),
    ("pos-idraulici", "POS idraulici",
     "Come funziona un POS per idraulici: incasso lavori, richiami e interventi con carta, bancomat e contactless."),
]
MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:8b-q4_K_M")
NUM_PRED = int(os.environ.get("OLLAMA_NUM_PREDICT", "3000"))
WAIT_S = 20


def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def generate(slug, name, kw):
    p = f"{CONTENT}/settore/{slug}.md"
    if os.path.exists(p):
        log(f"{slug}: esiste già, salto")
        return "exists"
    prompt = f"""Sei un editore web italiano che scrive guide brevi per PMI.
Scrivi in italiano l'articolo con questo slug: {slug}.
Argomento: {kw}

REQUISITI:
- Frontmatter: title (contiene la keyword "{name}", max 60 char), description (150-155 char, con la keyword), slug: {slug}
- Corpo: 700-900 parole. H1 = title. 6-9 sezioni H2.
- Prima riga dopo il frontmatter: "In questo articolo: " + 4-6 link (markdown) che puntano alle sezioni (Ancore: [[Sezione]]).
- Prima sezione H2 spiega "Cosa è {name} e come funziona" (3-4 frasi).
- Includi: una tabella a 4 righe, 2 liste a bullet, una callout.
- Tono pratico, zero riempitivi, zero ripetizioni della keyword nel testo.
- Chiusura: 2-3 frasi di invito (no CTA marketing).
- Output: SOLO il markdown completo, nessun commento."""
    t0 = time.time()
    for attempt in range(2):
        payload = {"model": MODEL, "prompt": prompt, "stream": False,
                   "options": {"num_predict": NUM_PRED, "temperature": 0.55}}
        r = subprocess.run(
            ["curl", "-s", "-m", "900", f"{OLLAMA}/api/generate", "-d", json.dumps(payload)],
            capture_output=True, text=True)
        if r.returncode != 0:
            log(f"{slug}: curl rc={r.returncode}, riprovo"); time.sleep(WAIT_S); continue
        txt = ""
        try:
            txt = json.loads(r.stdout).get("response", "")
        except Exception:
            log(f"{slug}: JSON Ollama non valido, riprovo"); time.sleep(WAIT_S); continue
        txt = txt.strip()
        if txt.lower().startswith("```"):
            txt = re.sub(r"^```[a-z]*\n?", "", txt)
            txt = re.sub(r"\n?```$", "", txt).strip()
        qc, qerr = qc_check(txt)
        if qc:
            with open(p, "w") as f:
                f.write(txt)
            log(f"{slug}: OK ({len(txt.split())} parole, {time.time()-t0:.0f}s) attempt={attempt+1} wc={qerr}")
            return "ok"
        log(f"{slug}: QC fallito {qerr} — retry attempt={attempt+1}"); time.sleep(WAIT_S)
    return "qc_fail"


def qc_check(txt):
    if len(txt.split()) < 600:
        return False, "troppe parole"
    if not txt.startswith("---"):
        return False, "manca frontmatter"
    if "In questo articolo:" not in txt:
        return False, "manca indice"
    if txt.count("## ") < 5:
        return False, "poche sezioni"
    low = txt.lower()
    if len(re.findall(r"\b(software|strumento|soluzione|efficienza)\b", low)) > 4:
        return False, "riempitivo"
    return True, f"{len(txt.split())}w"


def main():
    log(f"=== batch43 via {MODEL} (num_predict={NUM_PRED}) ===")
    queue = list(CANDS) + list(BACKUP)
    ok = 0
    for slug, name, kw in queue:
        if ok >= 5:
            break
        res = generate(slug, name, kw)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
    log(f"=== fine batch43: {ok}/5 ===")


if __name__ == "__main__":
    main()
