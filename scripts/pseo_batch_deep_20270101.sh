#!/bin/bash
# MCH deep pSEO batch 2027-01-01: 5 articoli nuovi (gap matrix OSS/CONFRONTI su verticali ad alto volume)
cd /home/impact/mch/seo-farm/scripts
LOG=/home/impact/progetti/mch/logs/pseo_batch_deep_20270101.out
exec > >(tee "$LOG") 2>&1
echo "=== MCH pSEO deep batch 01/01 (qwen2.5:3b, NP=1300, PSEO_TIMEOUT=700) ==="
for spec in \
  "oss-carrozzerie|Software open source per carrozzerie (OSS)|carrozzerie" \
  "oss-officine-auto|Software open source per officine auto (OSS)|officine-auto" \
  "oss-artigiani|Software open source per artigiani (OSS)|artigiani" \
  "confronti-parrucchieri|Confronto software per parrucchieri|parrucchieri" \
  "confronti-pasticcerie|Confronto software per pasticcerie|pasticcerie"; do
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
