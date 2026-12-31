#!/usr/bin/env bash
set -euo pipefail
# One writer under radar-prod. No reset or replay of an uncertain delivery.
failures=0
entry=radar.py
stable=6202ec5e8db0d2bf5e7a6025537ed15118c8d3e4
for (( i=0; i<55; i++ )); do
    if (( i )); then
        wait_for=$((next - SECONDS))
        if (( wait_for > 0 )); then sleep "$wait_for"; fi
    fi
    if (( SECONDS >= 8300 )); then break; fi
    for delay in 0 3 9 20; do
        sleep "$delay"
        if git fetch -q --no-tags origin main; then break; fi
        if (( delay == 20 )); then exit 1; fi
    done
    if [[ $(git rev-parse HEAD) != $(git rev-parse FETCH_HEAD) ]]; then
        echo "Ana dal değişti. Yeni sürüm sıradaki görevde çalışacak."
        exit 0
    fi
    next=$((SECONDS + 150))
    rm -f scan_wait
    before=$(git rev-parse HEAD)
    if ! timeout 380 python -u "$entry" --live --backup --loop; then
        echo "::warning::Tarama hatası. Teslim ve kayıt durumu kontrol ediliyor."
        failures=$((failures+1))
        if [[ "$before" != "$(git rev-parse HEAD)" ]] || ! git diff --quiet HEAD -- radar.enc; then
            echo "::error::Teslim kaydı değişti. Otomatik tekrar yapılmadı."
            exit 1
        fi
        if (( failures >= 3 )); then exit 1; fi
        next=$((SECONDS+failures*15))
        if (( failures == 2 )) && [[ ! -f telegram_panel.py ]]; then
            echo "::warning::İki tarama başarısız. Bu görevde doğrulanmış önceki sürüme geçiliyor."
            git fetch -q --depth=1 origin "$stable"
            fallback=$(mktemp -d)
            git archive "$stable" -- '*.py' | tar -x -C "$fallback"
            (cd "$fallback" && python -m unittest)
            entry="$fallback/radar.py"
        fi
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

