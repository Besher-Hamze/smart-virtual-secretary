#!/usr/bin/env bash
# تنزيل متين مع الاستئناف وإعادة المحاولة (للاتصالات البطيئة/المتقطعة)
# usage: fetch.sh URL OUTFILE
url="$1"; out="$2"
for i in $(seq 1 200); do
  curl -sL -C - --connect-timeout 20 --speed-limit 1024 --speed-time 40 -o "$out" "$url" && { echo "done $out"; exit 0; }
  rc=$?; [ $rc -eq 33 ] && { rm -f "$out"; }   # range not supported -> restart
  sleep 3
done
echo "FAILED $out"; exit 1
