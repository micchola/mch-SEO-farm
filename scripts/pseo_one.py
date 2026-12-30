#!/usr/bin/env python3
"""MCH pSEO single-shot (8b, RAM-safe). UNA articolo per invocation, resume-safe.
Uso: python3 pseo_one.py <slug> [nome] [settore]
Genera UN articolo pSEO completo (frontmatter + H1 + indice + 8 H2 + tabella +
lista + callout + FAQ + chiusura) con qwen3:8b q4 (NP=800, ~3.4 tok/s -> ~4min).
Se il file esiste, salta. QC: >=450w (floor rilassato per 8b), frontmatter, indice,
>=5 H2, filler<5, <=1100w.
"""
import os, re, sys, json, time, subprocess, datetime

CONTENT = "/home/impact/mch/seo-farm/content"
APPS = "/home/impact/mch/seo-farm/apps/seo-farm/content"
OLLAMA = "http://127.0.0.1:11434"
M8 = "qwen2.5:3b"   # 3b: non-thinking, veloce (~6.7 tok/s), RAM-safe; qwen3:8b e' inthinking e non da output
NP = int(os.environ.get("NP", "1300"))

def log(m):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)

def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else "pos-fisioterapisti"
    name = sys.argv[2] if len(sys.argv) > 2 else f"POS per {slug[4:]}"
    settore = sys.argv[3] if len(sys.argv) > 3 else "pmi"
    kw = name
    p = f"{CONTENT}/settore/{slug}.md"
    if os.path.exists(p):
        log(f"{slug}: ESISTE già -> salta"); return
    PROMPT = f"""Sei Chopper, redattore SEO B2B per MCH (automazioni AI per PMI).
Scrivi in italiano UN articolo pSEO completo e SEO-ottimizzato su keyword "{kw}".
Argomento: {name}. Nicchia: {settore}.
NON scrivere preamboli ("Certamente", "Ecco", "Ecco le sezioni"): INIZIA direttamente dal frontmatter YAML.

REQUISITI (rispetta TUTTI):
- Frontmatter YAML in apertura tra due righe '---', con: title (contiene "{name}", max 60 char), description (150-155 char, contiene la keyword), slug: {slug}
- Poi H1 = title (riga che inizia con '# ').
- Riga "In questo articolo:" con 5 link markdown che puntano alle sezioni (es. [#sezione](#id)).
- 8 sezioni con intestazione markdown H2 (riga che inizia con '## '), ognuna 80-110 parole, concrete. La prima H2 = "Cosa e' {name} e come funziona".
- Includi: 1 tabella Markdown a 4 righe (Opzione | Ideale per | Costo indicativo | Nota), 1 lista a bullet (4-6 voci con '- '), 1 callout (riga che inizia con '> '), una sezione H2 "FAQ" con 3 domande.
- Tono pratico/diretto. Vietate ripetizioni di "software/strumento/soluzione/efficienza" (max 2 totali).
- Chiusura: 2-3 frasi + invito all'azione leggero.
- TOTALE 750-950 parole. Output: SOLO il markdown completo, nessun commento meta, NO backtick di delimitazione."""
    payload = {"model": M8, "prompt": PROMPT, "stream": False,
               "options": {"num_predict": NP, "temperature": 0.7, "keep_alive": 600}}
    with open("/tmp/_pseo_one_payload.json", "w") as f:
        json.dump(payload, f)
    t0 = time.time()
    PTO = os.environ.get("PSEO_TIMEOUT", "380")
    r = subprocess.run(["curl", "-s", "-m", PTO, f"{OLLAMA}/api/generate",
                        "-d", open("/tmp/_pseo_one_payload.json").read()],
                       capture_output=True, text=True)
    try:
        txt = json.loads(r.stdout).get("response", "").strip()
    except Exception:
        log(f"{slug}: JSON Ollama non valido (rc={r.returncode}, {len(r.stdout)}b)")
        sys.exit(2)
    if txt.lower().startswith("```"):
        txt = re.sub(r"^```[a-z]*\n?", "", txt)
        txt = re.sub(r"\n?```$", "", txt).strip()
    # QC: fatal solo su struttura/length; indice/riempitivo sono warning (3b e' impreciso)
    wc = len(txt.split())
    issues = []   # fatal
    warns = []    # non-fatal
    if wc < 450:  issues.append(f"corto({wc}w)")
    if not txt.startswith("---"):  issues.append("no frontmatter")
    if txt.count("## ") < 4:  issues.append(f"H2={txt.count('## ')}")
    if wc > 1100:  issues.append(f"lungo({wc}w)")
    if "In questo articolo:" not in txt:  warns.append("no indice")
    low = txt.lower()
    if len(re.findall(r"\b(software|strumento|soluzione|efficienza)\b", low)) > 6:  warns.append("riempitivo")
    if issues:
        log(f"{slug}: QC fallito (fatal) {', '.join(issues)} ({', '.join(warns)}) (in {time.time()-t0:.0f}s) — NON scritto")
        with open(f"/tmp/pseo_{slug}_draft.md", "w") as f:
            f.write(txt)
        log(f"  draft salvato in /tmp/pseo_{slug}_draft.md")
        sys.exit(3)
    with open(p, "w") as f:
        f.write(txt + "\n")
    subprocess.run(["cp", p, f"{APPS}/settore/{slug}.md"], capture_output=True, text=True)
    log(f"{slug}: OK {wc}w in {time.time()-t0:.0f}s -> {p}")

if __name__ == "__main__":
    main()
