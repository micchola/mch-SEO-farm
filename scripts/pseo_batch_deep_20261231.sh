#!/bin/bash
# MCH deep pSEO batch 2026-12-31: 5 articoli nuovi (gap matrix OSS/CONFRONTI su verticali ad alto volume)
cd /home/impact/mch/seo-farm/scripts
LOG=/home/impact/progetti/mch/logs/pseo_batch_deep_20261231.out
exec > >(tee "$LOG") 2>&1
echo "=== MCH pSEO deep batch 31/12 (qwen2.5:3b, NP=1300, PSEO_TIMEOUT=700) ==="
for spec in \
  "oss-fabbri|Software open source per fabbri (OSS)|fabbri" \
  "confronti-estetisti|Confronto software per estetisti|estetisti" \
  "confronti-veterinari|Confronto software per veterinari|veterinari" \
  "oss-agenzie-immobiliari|Software open source per agenzie immobiliari (OSS)|agenzie-immobiliari" \
  "confronti-farmacie|Confronto software per farmacie|farmacie"; do
  slug="${spec%%|*}"; rest="${spec#*|}"; name="${rest%%|*}"; sett="${rest#*|}"
  PSEO_TIMEOUT=700 python3 pseo_one.py "$slug" "$name" "$sett"
  rc=$?
  if [ $rc -ne 0 ]; then
    echo "--- retry 1: $slug (rc=$rc)"
    sleep 5
    PSEO_TIMEOUT=700 python3 pseo_one.py "$slug" "$name" "$sett"
    rc=$?
  fi
  echo "== $slug rc=$rc"
done
echo BATCH_DONE
