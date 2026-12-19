#!/usr/bin/env python3
"""pSEO batch39 — Deep 16/12 22:00. 5 nuovi articoli su famiglie ad alto volume (Ollama qwen3:8b-q4_K_M).

Strategia: le famiglie piú piene (crm/marketing 24, software/gestionale/fatturazione/ecommerce 23)
sono completate dal batch38 di stasera. Qui copriamo le famiglie TRANSACTIONALI piú sottili,
con keyword ad alto volume commerciale:
- POS (9 slugs): 'pos per pmi brescia' = keyword top, nessun articolo generico
- Email marketing (21): MCH vende email marketing -> 'email per ristoranti/pmi/parrucchieri'
  = funnel diretto (il lead legge l'articolo -> si iscrive alla newsletter)
- Booking (17): 'prenotazioni concessionari auto' = B2B ad alto valore (test drive)
Candidati (5, tutti slugs liberi verificati stasera):
  pos-pmi, email-ristoranti, email-pmi, email-parrucchieri, booking-concessionari-auto
Backup (QC-fail, in ordine): email-bar, email-estetisti, pos-barbieri, email-farmacie, booking-artigiani
Sync locale: /home/impact/mch/seo-farm/content/settore + apps/seo-farm/content/settore
Deploy Vercel: notturno 02:00 (mch-pseo-nightly.sh: regen_sitemap + build + push).
"""
import json, os, re, shutil, time, urllib.request

BASE = "/home/impact/mch/seo-farm/content/settore"
SYNC = "/home/impact/mch/seo-farm/apps/seo-farm/content/settore"

PROMPT = """Sei un copywriter SEO italiano esperto in argomenti per PMI (software gestionale, CRM, booking, email marketing, POS, fidelizzazione).
Scrivi un articolo in markdown, tono pratico, rivolto a chi gestisce l'attività.
Regole rigide:
- Nessuna lista a puntini, nessuna tabella, nessun link, nessuna menzione del brand MCH.
- Struttura: H1 con la keyword, 2-3 paragrafi di apertura che descrivono il problema concreto, poi 4-5 sezioni H2, ognuna con 2 paragrafi fitti.
- Includi 1-2 frasi con numeri plausibili (es. tempi risparmiati, % di clienti che torna) senza citare fonti.
- Lunghezza: 750-950 parole.
Rispondi SOLO con il markdown, niente prefazione, niente recite del prompt."""

CANDS = [
    ("pos-pmi",                    "pos per PMI",              "piccola media impresa, negozio, punto vendita"),
    ("email-ristoranti",          "email marketing per ristoranti", "ristorante, pizzeria, bistrot"),
    ("email-pmi",                 "email marketing per PMI",   "piccola media impresa, negozio, studio professionale"),
    ("email-parrucchieri",        "email marketing per parrucchieri", "parrucchiere, salone, barbieria"),
    ("booking-concessionari-auto","prenotazioni per concessionari auto", "concessionaria auto, test drive, showroom"),
]
# Backup (scelti in ordine se uno dei 5 fallisce QC)
BACKUP = [
    ("email-bar",                 "email marketing per bar",   "bar, caffè, gastronomia"),
    ("email-estetisti",           "email marketing per estetisti", "centro estetico, estetista"),
    ("pos-barbieri",              "pos per barbieri",           "barbiere, barbieria"),
    ("email-farmacie",            "email marketing per farmacie","farmacia, parafarmacia"),
    ("booking-artigiani",         "prenotazioni per artigiani", "artigiano, falegname, officina"),
]

def ollama(prompt: str, model: str, timeout: int = 1200) -> tuple:
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "options": {"num_predict": 3500, "temperature": 0.6, "num_ctx": 4096},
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
        prompt = (f"{PROMPT}\n\nKeyword principale: '{kw}'. "
                  f"Contesto settore: {ctx}. Usa la keyword principale nel titolo H1 "
                  f"(es. 'Come [beneficio] con {kw}') e distribuiscila in modo naturale nelle sezioni H2.")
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
    print(f"\n=== BATCH39 DONE: {ok}/5 nuovi generati ===")
    json.dump(results, open("/home/impact/mch/seo-farm/logs/pseo_batch39_qc.json", "w"),
              indent=2)
    print(f"QC → /home/impact/mch/seo-farm/logs/pseo_batch39_qc.json")

if __name__ == "__main__":
    main()
