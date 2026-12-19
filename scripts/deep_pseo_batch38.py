#!/usr/bin/env python3
"""pSEO batch38 — Deep 16/12 18:00. 5 nuovi articoli software-* (Ollama qwen3:8b-q4_K_M).

Strategia (decisione 13/12: 'batch36/37 a continuare: completare il buco software-*'):
a fine batch37 software-* = 18 slugs vs 21-24 degli altri cluster. Resteranno ESATTAMENTE
5 buchi: artigiani, corsi-e-scuole, fabbri, officine-auto, studi-legali → li copriamo
tutti qui → software-* a 23 (in linea con crm/fatturazione).
Candidati (5):
  software-artigiani, software-corsi-e-scuole, software-fabbri,
  software-officine-auto, software-studi-legali
Backup (QC-fail): software-pmi, email-marketing-fabbri (gap email 21), pos-farmacie (gap pos 9).
Sync locale: /home/impact/mch/seo-farm/content/settore + apps/seo-farm/content/settore
Deploy Vercel: notturno 02:00 (mch-pseo-nightly.sh: regen_sitemap + build + push).
"""
import json, os, re, shutil, time, urllib.request

PROMPT_SECTOR_V2 = os.environ.get(
    "PROMPT_SECTOR_V2",
    "Sei un copywriter SEO italiano esperto in software gestionale/CRM/booking/fidelizzazione per PMI. Scrivi un articolo in markdown, tono pratico, senza liste puntate, senza tabulazioni, senza link, senza menzione del brand MCH. Struttura: H1 con keyword, 2-3 paragrafi di apertura che descrivono il problema, poi 4-5 sezioni H2 (funzionalità, come scegliere, errori da evitare, benefici concreti, conclusione), ogni sezione 2 paragrafi fitti. Includi 1-2 frasi con numeri plausibili (es. tempi risparmiati, % di clienti fidelizzati) senza fonte falsa. Lunghezza: 750-950 parole. Rispondi SOLO con il markdown, niente prefazione."
)

BASE = "/home/impact/mch/seo-farm/content/settore"
SYNC = "/home/impact/mch/seo-farm/apps/seo-farm/content/settore"

CANDS = [
    ("software-artigiani",           "software per artigiani",       "impresa artigiana, falegnameria, officina meccanica"),
    ("software-corsi-e-scuole",     "software per corsi e scuole",  "scuola, centro corsi, formazione"),
    ("software-fabbri",             "software per fabbri",          "fabbro, serramenti, antitaccheggio"),
    ("software-officine-auto",      "software per officine auto",   "officina meccanica, carrozzeria, autoricambi"),
    ("software-studi-legali",       "software per studi legali",    "avvocato, studio legale, cancelleria"),
]
# Backup (scelti in ordine se uno dei 5 fallisce QC)
BACKUP = [
    ("software-pmi",                "software per PMI",             "piccola media impresa, PMI"),
    ("email-marketing-fabbri",      "email marketing per fabbri",   "fabbro, serramenti, manutenzione"),
    ("pos-farmacie",                "pos per farmacie",             "farmacia, parafarmacia, cassa"),
]

def ollama(prompt: str, model: str, timeout: int = 1200) -> tuple:
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"num_predict": 3000, "temperature": 0.6, "num_ctx": 4096},
    }).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)["response"].strip()
    dt = time.time() - t0
    return out, dt

def qc(md: str, slug: str):
    issues = []
    words = len(md.split())
    if words < 400:
        issues.append(f"too_short({words})")
    if "\t" in md:
        issues.append("tab_found")
    for bad in ["MCH", "https://mch", "http://mch"]:
        if bad in md:
            issues.append(f"brand_leak({bad})")
    if "[LINK" in md or "](" in md:
        issues.append("placeholder_link")
    return words, issues

def main():
    model = os.environ.get("OLLAMA_MODEL", "qwen3:8b-q4_K_M")
    os.makedirs(SYNC, exist_ok=True)
    queue = list(CANDS) + list(BACKUP)
    results = []
    ok = 0
    for slug, kw, ctx in queue:
        target = f"{BASE}/{slug}.md"
        if ok >= 5:
            break
        if os.path.exists(target):
            results.append({"slug": slug, "status": "exists", "overwrote": False})
            print(f"[skip] {slug} esiste già")
            continue
        print(f"[gen ] {slug} ({kw}) ...", flush=True)
        prompt = f"{PROMPT_SECTOR_V2}\n\nKeyword principale: '{kw}'. Contesto settore: {ctx}. Scrivi il titolo H1 come 'Come [beneficio] con {kw} per [tipo di attività]'."
        try:
            md, dt = ollama(prompt, model)
            md = re.sub(r"^```(?:markdown|md)?\s*\n?", "", md).removesuffix("```").strip() + "\n"
            words, issues = qc(md, slug)
            fatal = [i for i in issues if i.startswith(("too_short", "tab_found", "brand_leak"))]
            if fatal:
                print(f"  QC FAIL {slug}: {fatal} → provo backup")
                results.append({"slug": slug, "status": "qc_fail", "issues": issues, "overwrote": False})
                continue
            existed = os.path.exists(target)
            with open(target, "w") as f:
                f.write(md)
            shutil.copyfile(target, f"{SYNC}/{slug}.md")
            ok += 1
            status = "ok" if not issues else "ok_warn"
            results.append({"slug": slug, "status": status, "words": words,
                            "seconds": round(dt), "issues": issues, "overwrote": existed})
            print(f"  ok: {words} parole, {round(dt)}s, issues={issues}, overwrote={existed}", flush=True)
        except Exception as e:
            print(f"  ERROR {slug}: {e}")
            results.append({"slug": slug, "status": "error", "error": str(e), "overwrote": False})
    print(f"\n=== BATCH38 DONE: {ok}/5 nuovi generati ===")
    json.dump(results, open("/home/impact/mch/seo-farm/logs/pseo_batch38_qc.json", "w"),
              indent=2)
    print(f"QC → /home/impact/mch/seo-farm/logs/pseo_batch38_qc.json")

if __name__ == "__main__":
    main()
