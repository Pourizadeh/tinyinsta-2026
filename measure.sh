#!/usr/bin/env bash
set -euo pipefail

# Run from the root of the TinyInsta repository.
mode=${1:?Usage: measure.sh part1|capacity N|after URL}
locust_bin=${LOCUST_BIN:-"$HOME/tinyinsta-venv/bin/locust"}
duration=45s
mkdir -p raw

run() {
  local prefix=$1 population=$2 concurrency=$3 file=$4 url=$5
  if [[ -e "$file" ]]; then
    echo "Existing file preserved: $file. Check its completeness before continuing."
    return
  fi
  # Write to a temporary file so an interrupted run can be retried safely.
  local temporary
  temporary=$(mktemp "${file%.csv}.XXXXXX.csv")
  echo "Running $prefix, C=$concurrency, $url"
  local result=0
  TINY_PREFIX="$prefix" TINY_USERS="$population" TINY_LOG="$temporary" TINY_LIMIT=20 \
    "$locust_bin" -f bench/locustfile.py --headless -u "$concurrency" -r "$concurrency" \
    -t "$duration" --only-summary --host "$url" || result=$?
  # Locust can return 1 for HTTP failures. Keep these measurements as evidence.
  if [[ $result -le 1 && $(wc -l < "$temporary") -gt 1 ]]; then
    mv -- "$temporary" "$file"
  else
    echo "Run incomplete. Temporary output: $temporary" >&2
    return 2
  fi
}

host='tinyinsta-2026-515715.ew.r.appspot.com'
case "$mode" in
  part1)
    url="https://fixed1-dot-$host"
    run u100 100 1 raw/part1_u100.csv "$url"
    run base 1000 1 raw/part1_base.csv "$url"
    run u10000 10000 1 raw/part1_u10000.csv "$url"
    for p in 10 100 1000; do
      run "p$p" 100 1 "raw/part1_p$p.csv" "$url"
    done
    for f in $(seq 5 5 100); do
      printf -v prefix 'f%02d' "$f"
      run "$prefix" 120 1 "raw/part1_$prefix.csv" "$url"
    done
    ;;
  capacity|after)
    if [[ $mode == capacity ]]; then
      n=${2:?Use capacity 1, 2 or 4}
      [[ $n == 1 || $n == 2 || $n == 4 ]] || exit 2
      url="https://fixed${n}-dot-$host"
      stem="part2_n$n"
    else
      url=${2:?Provide the URL of the modified one-instance version}
      stem=part3_after
    fi
    for c in 1 2 4 8 16 32 64; do
      run base 1000 "$c" "raw/${stem}_c$c.csv" "$url"
    done
    ;;
  *) echo "Unknown mode: $mode" >&2; exit 2 ;;
esac
