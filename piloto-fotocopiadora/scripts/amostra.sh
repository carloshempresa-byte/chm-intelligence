#!/bin/bash
cd "$(dirname "$0")/.."; rm -rf build/seq
node scripts/render.js build/seq --faixa 0 3.8 30 & node scripts/render.js build/seq --faixa 3.8 7.7 30 & node scripts/render.js build/seq --faixa 37.4 43 30 & (node scripts/render.js build/seq --faixa 43 48.2 30; true) & wait
node scripts/render.js build/seq --faixa 48.2 50.4 30
python3 scripts/amostra.py
