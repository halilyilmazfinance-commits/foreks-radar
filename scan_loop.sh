#!/usr/bin/env bash
set -euo pipefail
# One writer under radar-prod. Exit when main has changed, never reset the state.
failures=0
for (( i=0; i<15; i++ )); do
    if (( i )); then
        wait_for=$((next - SECONDS))
        if (( wait_for > 0 )); then sleep "$wait_for"; fi
    fi
    git fetch -q --no-tags origin main || { sleep 10; git fetch -q --no-tags origin main; }
    if [[ $(git rev-parse HEAD) != $(git rev-parse FETCH_HEAD) ]]; then
        echo "Ana dal değişti. Yeni sürüm sıradaki görevde çalışacak."
        exit 0
    fi
    next=$((SECONDS + 600))
    # A failed scan must not prevent the next slot. A pending delivery stays pending.
    rm -f scan_wait
    if ! timeout 420 python -u radar.py --live --backup --loop; then
        echo "::warning::Tarama tamamlanamadı. Sonraki tur kayıtları yeniden denetleyecek."
        failures=$((failures+1))
        if (( failures >= 3 )); then exit 1; fi
    else
        failures=0
        if [[ -s scan_wait ]]; then
            delay=$(cat scan_wait)
            if [[ "$delay" =~ ^[1-9][0-9]{0,2}$ && "$delay" -le 600 ]]; then
                next=$((SECONDS+delay))
            fi
        fi
    fi
done
