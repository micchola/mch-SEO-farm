#!/bin/bash
# MCH deep pSEO batch 2026-12-30: 5 articoli nuovi (gap matrix OSS/CONFRONTI su verticali ad alto volume)
cd /home/impact/mch/seo-farm/scripts
LOG=/home/impact/progetti/mch/logs/pseo_batch_deep_20261230.out
exec > >(tee "$LOG") 2>&1
echo "=== MCH pSEO deep batch 30/12 (qwen2.5:3b, NP=1300, PSEO_TIMEOUT=700) ==="
for spec in \
  "oss-commercialisti|Software open source per commercialisti (OSS)|commercialisti" \
  "oss-dentisti|Software open source per dentisti (OSS)|dentisti" \
  "confronti-dentisti|Confronto software per studi dentistici|dentisti" \
  "confronti-agenzie-immobiliari|Confronto software per agenzie immobiliari|agenzie-immobiliari" \
  "confronti-pizzerie|Confronto software per pizzerie|pizzerie"; do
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
