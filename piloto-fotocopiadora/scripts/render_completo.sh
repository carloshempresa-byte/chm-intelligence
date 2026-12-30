#!/bin/bash
# 4 trechos em paralelo (o clímax precisa ficar inteiro num trecho só) + montagem
cd "$(dirname "$0")/.."; rm -rf build/seq
for f in "0 17" "17 33" "33 43.5" "43.5 57.4"; do node scripts/render.js build/seq --faixa $f 30 & done; wait
[ $(ls build/seq | wc -l) = 1722 ] && python3 scripts/montar.py && echo PRONTO
