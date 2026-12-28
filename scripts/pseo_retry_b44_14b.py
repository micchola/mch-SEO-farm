#!/usr/bin/env python3
"""Retry batch44 con qwen3:14b — gli slug con QC-fail cronico "troppe parole"
su qwen3:8b (pos-fisioterapisti x2 cicli, email-pizzerie x1).
Prompt rinforzato: 9 sezioni H2 obbligatorie, minimo 750 parole.
"""
import os, re, subprocess, json, time, datetime

OLLAMA = "http://127.0.0.1:11434"
CONTENT = "/home/impact/mch/seo-farm/content"
APPS = "/home/impact/mch/seo-farm/apps/seo-farm/content"
LOG = "/home/impact/progetti/mch/logs/pseo_retry_b44_14b.log"
MODEL = "qwen3:14b"
NUM_PRED = 3200
SLUGS = [
    ("pos-fisioterapisti", "POS fisioterapisti",
     "Come funziona un POS per studi di fisioterapia: incasso sedute e pacchetti, prenotazioni e pagamenti contactless."),
    ("email-pizzerie", "email marketing per pizzerie",
     "Come l'email marketing aiuta una pizzeria: promozioni, menù stagionali, recupero clienti e liste di fidelizzazione."),
]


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

REQUISITI (obbligatori):
- Frontmatter: title (contiene la keyword "{name}", max 60 char), description (150-155 char, con la keyword), slug: {slug}
- Corpo: minimo 750 parole. H1 = title. ESATTAMENTE 9 sezioni H2.
- Prima riga dopo il frontmatter: "In questo articolo: " + link (markdown) alle sezioni ([[Sezione]]).
- Ogni sezione H2: almeno 2 paragrafi di 40-55 parole ciascuno.
- Includi: una tabella a 4 righe, 2 liste a bullet, una callout.
- Tono pratico, zero riempitivi, zero ripetizioni della keyword nel testo.
- Chiusura: 2-3 frasi di invito (no CTA marketing).
- Output: SOLO il markdown completo, nessun commento."""
    t0 = time.time()
    for attempt in range(2):
        payload = {"model": MODEL, "prompt": prompt, "stream": False,
                   "options": {"num_predict": NUM_PRED, "temperature": 0.5}}
        r = subprocess.run(
            ["curl", "-s", "-m", "1500", f"{OLLAMA}/api/generate", "-d", json.dumps(payload)],
            capture_output=True, text=True)
        if r.returncode != 0:
            log(f"{slug}: curl rc={r.returncode}, riprovo"); time.sleep(20); continue
        txt = ""
        try:
            txt = json.loads(r.stdout).get("response", "")
        except Exception:
            log(f"{slug}: JSON Ollama non valido, riprovo"); time.sleep(20); continue
        txt = txt.strip()
        if txt.lower().startswith("```"):
            txt = re.sub(r"^```[a-z]*\n?", "", txt)
            txt = re.sub(r"\n?```$", "", txt).strip()
        qc, qerr = qc_check(txt)
        if qc:
            with open(p, "w") as f:
                f.write(txt)
            log(f"{slug}: OK ({len(txt.split())} parole, {time.time()-t0:.0f}s) attempt={attempt+1}")
            return "ok"
        log(f"{slug}: QC fallito {qerr} — retry attempt={attempt+1}"); time.sleep(20)
    return "qc_fail"


def main():
    log(f"=== retry b44 via {MODEL} (num_predict={NUM_PRED}) ===")
    ok = 0
    for slug, name, kw in SLUGS:
        res = generate(slug, name, kw)
        if res in ("ok", "exists"):
            ok += 1
            subprocess.run(["cp", f"{CONTENT}/settore/{slug}.md", f"{APPS}/settore/{slug}.md"])
    log(f"=== fine retry: {ok}/{len(SLUGS)} ===")
    if ok:
        subprocess.run(["git", "-C", "/home/impact/mch/seo-farm", "add", "content/settore", "apps/seo-farm/content/settore"],
                       capture_output=True)
        g = subprocess.run(["git", "-C", "/home/impact/mch/seo-farm", "commit",
                           "-m", "pSEO: retry 14b fisioterapisti/pizzerie (QC troppe parole su 8b)"],
                          capture_output=True, text=True)
        log(f"git commit: {g.stdout.strip()[:80] or g.stderr.strip()[:80]}")


if __name__ == "__main__":
    main()
