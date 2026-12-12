#!/usr/bin/env python3
"""
MCH pSEO Batch27 — 5 articoli NUOVI cluster marketing (gap P3 report 08-12):
  parrucchieri, studi-dentistici, farmacie, veterinari, concessionari-auto.
Uso: python3 deep_pseo_batch27.py
Genera con Ollama (qwen3:8b-q4_K_M), push locale in content/settore/.
"""
import os, sys, time, re, json, hashlib, urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
BASE = Path("/home/impact/mch/seo-farm")
CONTENT_SETTORE = BASE / "content" / "settore"
LOG = Path("/home/impact/progetti/mch/logs/deep_pseo_batch27.log")
CONTENT_SETTORE.mkdir(parents=True, exist_ok=True)

# 5 candidati batch27 (gap cluster marketing, vol alto, non ancora coperti)
CANDIDATES = [
    ("marketing-parrucchieri", "software marketing per parrucchieri"),
    ("marketing-studi-dentistici", "software marketing per studi dentistici"),
    ("marketing-farmacie", "software marketing per farmacie"),
    ("marketing-veterinari", "software marketing per studi veterinari"),
    ("marketing-concessionari-auto", "software marketing per concessionari auto"),
]

# --- Ollama ---
OLLM_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen3:8b-q4_K_M"

def ollama(prompt: str, system: str = "", num_predict: int = 2400, num_ctx: int = 4096, timeout: int = 900) -> str:
    payload = json.dumps({
        "model": MODEL, "prompt": prompt, "system": system, "stream": False,
        "options": {"num_predict": num_predict, "num_ctx": num_ctx, "temperature": 0.5, "top_p": 0.95},
    })
    req = urllib.request.Request(OLLM_URL, data=payload.encode(),
                                headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read()).get("response", "").strip()

PROMPT = """Sei un autore pSEO B2B senior per MCH (software di automazione e CRM per PMI italiane).
Scrivi UN articolo in italiano, 550-650 parole, SEO, su questa keyword:
KEYWORD: {kw}

Struttura obbligatoria:
- H1 = keyword (o molto vicino)
- 2 H2 interni, 1 H3 FAQ
- 5-8 bullet concreti (con numeri/effetti plausibili)
- CTA finale a MCH (niente "la nostra azienda", usa MCH)
- Nessuna menzione di competitor specifici.

Rispondi SOLO con il markdown dell'articolo (niente chiacchiere, niente prefazione)."""

# --- QC gate (come batch24) ---
def wc(md: str) -> int:
    return len([w for w in md.split() if w.strip()])

def has_h1(md: str) -> bool:
    return bool(re.search(r"^#\s+\S", md, re.MULTILINE))

def has_h2(md: str) -> bool:
    return bool(re.search(r"^##\s+\S", md, re.MULTILINE))

def valid(slug: str, md: str) -> list:
    errs = []
    n = wc(md)
    if n < 450:
        errs.append(f"parole={n} (<450)")
    if not has_h1(md):
        errs.append("niente H1")
    if not has_h2(md):
        errs.append("niente H2")
    if "TODO" in md:
        errs.append("contiene TODO")
    if len(md) > 4000:
        errs.append(f"lunghezza={len(md)} (>4000, possibile rigenerazione non-stop)")
    return errs

def generate(slug: str, kw: str) -> tuple[bool, str]:
    """Genera 1 articolo, retry 1x se QC fallisce. Ritorna (ok, detail)."""
    path = CONTENT_SETTORE / f"{slug}.md"
    for attempt in (1, 2):
        t0 = time.time()
        sys.stderr.write(f"  [{slug}] Ollama gen (attempt {attempt})...\n"); sys.stderr.flush()
        md = ollama(PROMPT.format(kw=kw))
        dt = time.time() - t0
        errs = valid(slug, md)
        if not errs:
            path.write_text(md, encoding="utf-8")
            sys.stderr.write(f"  [{slug}] OK {wc(md)} parole in {dt/60:.1f} min → {path.name}\n"); sys.stderr.flush()
            return True, f"{wc(md)} parole, {dt/60:.1f} min (att {attempt})"
        # retry
        sys.stderr.write(f"  [{slug}] QC fallito att {attempt}: {'; '.join(errs)} → retry\n"); sys.stderr.flush()
    # fallita
    errs = valid(slug, md)
    return False, f"QC fallito 2x: {'; '.join(errs)}"

def main():
    results = []
    for slug, kw in CANDIDATES:
        path = CONTENT_SETTORE / f"{slug}.md"
        if path.exists():
            # già presente (non dovrebbe succedere per batch27, ma safety)
            w = wc(path.read_text())
            results.append((slug, "SKIPPED (già esiste)", w))
            sys.stderr.write(f"  [{slug}] SKIPPED già esiste\n"); sys.stderr.flush()
            continue
        ok, detail = generate(slug, kw)
        w = wc((CONTENT_SETTORE / f"{slug}.md").read_text()) if (CONTENT_SETTORE / f"{slug}.md").exists() else 0
        results.append((slug, "OK" if ok else "FAIL", detail))
    # summary
    ok_n = sum(1 for r in results if r[1] == "OK")
    fail_n = sum(1 for r in results if r[1] == "FAIL")
    sys.stderr.write(f"\n=== BATCH27: {ok_n} OK, {fail_n} FAIL ===\n"); sys.stderr.flush()
    for slug, st, det in results:
        sys.stderr.write(f"  {st:10s} {slug} — {det}\n"); sys.stderr.flush()
    # also print to stdout for the log
    print(f"pSEO batch27: {ok_n} OK, {fail_n} FAIL")
    for slug, st, det in results:
        print(f"  {st:10s} {slug} — {det}")
    LOG.write_text("\n".join([f"{st} {slug} — {det}" for slug, st, det in results]) + "\n")

if __name__ == "__main__":
    main()
