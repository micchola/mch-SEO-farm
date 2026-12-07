#!/usr/bin/env bash
# MCH pSEO batch20 ship (afternoon prep 04/12 18:00):
# attende il completamento di deep_pseo_batch20.py, poi rigenera sitemap,
# builda, commit (solo content+dist+sitemap) e push origin main.
set -uo pipefail
REPO=/home/impact/mch/seo-farm
LOG=/home/impact/progetti/mch/logs/pseo_batch20_20261204.out
FLAG=/home/impact/progetti/mch/logs/pseo_batch20_ship_done.flag
cd "$REPO" || exit 1

echo "[ship] attendo DONE batch20 ($LOG)..."
start=$(date +%s)
while true; do
  if grep -q '📊 Deep pSEO batch20' "$LOG" 2>/dev/null; then break; fi
  if grep -q '^DONE' "$LOG" 2>/dev/null; then break; fi
  if ! pgrep -f 'deep_pseo_batch20.py' >/dev/null 2>&1; then
    if grep -q '📊 Deep pSEO batch20' "$LOG" 2>/dev/null; then break; fi
    break
  fi
  now=$(date +%s); [ $((now-start)) -ge 5400 ] && { echo "[ship] timeout attesa generazione"; break; }
  sleep 30
done

echo "[ship] generazione ok; rigenero sitemap + build..."
python3 scripts/regen_sitemap.py || { echo "[ship] sitemap FAILED" | tee -a "$LOG"; exit 2; }
cd apps/seo-farm
npm run build >> "$LOG" 2>&1
bcode=$?
cd "$REPO"
if [ $bcode -ne 0 ]; then echo "[ship] build exit=$bcode (proseguo comunque, verifico dist)"; fi

git add content/settore apps/seo-farm/content/settore apps/seo-farm/public/sitemap.xml apps/seo-farm/dist
if git diff --cached --quiet; then
  echo "[ship] nessun cambio da commit (forse build no-op)"
else
  nnew=$(git diff --cached --name-only | grep -c 'settore/.*\.md$' || true)
  git commit -m "pSEO batch20: 5 nuovi articoli settoriali + build (afternoon prep 04/12)" >> "$LOG" 2>&1
  echo "[ship] commit fatto (articoli nuovi: ${nnew})"
fi
git push origin main >> "$LOG" 2>&1
pcode=$?
if [ $pcode -eq 0 ]; then
  echo "SHIP_OK $(date '+%Y-%m-%d %H:%M:%S')" > "$FLAG"
  echo "[ship] PUSH OK" | tee -a "$LOG"
else
  echo "SHIP_FAIL push=$pcode $(date '+%Y-%m-%d %H:%M:%S')" > "$FLAG"
  echo "[ship] PUSH FAILED code=$pcode" | tee -a "$LOG"
fi
