#!/usr/bin/env python3
"""Deep pSEO batch44 — Prep 19/12 18:00 — Ollama qwen3:8b-q4_K_M.

Ripete i QC-fail di batch43 (notturna 18/12) e chiude la famiglia pizzerie
con ortografia corretta (b42 usava "pizzere"/"veterinarie" errate).
Candidati (5):
  pos-idraulici (b43 qc_fail x2, file assente), pos-fisioterapisti (b43 qc_fail),
  email-pizzerie, email-pasticcerie, email-veterinari (b42 backup, mai scritte)
Backup (QC fail): gestionale-pizzerie, email-barbieri

Nota: pos-studi-dentistici b43 è sul disco e PASSA QC (775w, fm, indice, 7 H2,
riempitivo=1) → non riproposto.
Pattern: slug in content/settore, QC 5 regole + retry, sync in apps/, git commit.
Deploy Vercel: notturno 02:00 (mch-pseo-nightly.sh: regen_sitemap + build + push).
"""
import os, re, subprocess, json, time, datetime

OLLAMA = "http://127.0.0.1:11434"
CONTENT = "/home/impact/mch/seo-farm/content"
APPS = "/home/impact/mch/seo-farm/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/deep_pseo_batch44.log"
CANDS = [
    ("pos-idraulici", "POS idraulici",
     "Come funziona un POS per idraulici: incasso lavori, richiami e interventi con carta, bancomat e contactless."),
    ("pos-fisioterapisti", "POS fisioterapisti",
     "Come funziona un POS per studi di fisioterapia: incasso sedute e pacchetti, prenotazioni e pagamenti contactless."),
    ("email-pizzerie", "email marketing per pizzerie",
     "Come l'email marketing aiuta una pizzeria: promozioni, menù stagionali, recupero clienti e liste di fidelizzazione."),
    ("email-pasticcerie", "email marketing per pasticcerie",
     "Come l'email marketing aiuta una pasticceria: torte su ordinazione, ricorrenze, fedeltà e promozioni di stagione."),
    ("email-veterinari", "email marketing per cliniche veterinarie",
     "Come l'email marketing aiuta una clinica veterinaria: richiami visite, promemoria vaccinazioni e fidelizzazione del proprietario del pet."),
]
BACKUP = [
    ("gestionale-pizzerie", "gestionale per pizzerie",
     "Come funziona un gestionale per pizzerie: gestione comande, forni, magazzino e fatturazione."),
    ("email-barbieri", "email marketing per barbieri",
     "Come l'email marketing aiuta una barberia: ricompatti il cliente, promozioni stagionali e fidelizzazione."),
]
MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:8b-q4_K_M")
NUM_PRED = int(os.environ.get("OLLAMA_NUM_PREDICT", "3000"))
WAIT_S = 20


def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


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


def main():
    log(f"=== batch44 via {MODEL} (num_predict={NUM_PRED}) ===")
    queue = list(CANDS) + list(BACKUP)
    ok = 0
    for slug, name, kw in queue:
        if ok >= 5:
            break
        res = generate(slug, name, kw)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
    log(f"=== fine batch44: {ok}/5 ===")
    if ok:
        subprocess.run(["git", "-C", "/home/impact/mch/seo-farm", "add", "content/settore", "apps/seo-farm/content/settore"],
                       capture_output=True)
        g = subprocess.run(["git", "-C", "/home/impact/mch/seo-farm", "commit",
                           "-m", f"deep pSEO b44: {ok} nuovi (idraulici, fisioterapisti, pizzerie, pasticcerie, veterinarie)"],
                          capture_output=True, text=True)
        log(f"git commit: {g.stdout.strip()[:80] or g.stderr.strip()[:80]}")


if __name__ == "__main__":
    main()
