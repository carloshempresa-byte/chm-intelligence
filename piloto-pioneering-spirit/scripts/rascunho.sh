#!/bin/bash
# rascunho: rascunho.sh <pasta> <amostras> <res> quadro...  (dois processos em paralelo)
cd "$(dirname "$0")/.."; B=${BLENDER:-/opt/blender/blender-3.6.19-linux-x64/blender}; O=$1; A=$2; R=$3; shift 3; q=("$@"); m=$(( (${#q[@]}+1)/2 ))
for g in "${q[*]:0:m}" "${q[*]:m}"; do [ -n "$g" ] && xvfb-run -a $B -b --factory-startup -P scripts/cena_ps_testes.py -- $O $A $R $g > "build/log_${g:0:2}.txt" 2>&1 & done; wait
for g in "${q[@]:0:1}" "${q[@]:m:1}"; do grep -hE "QUADRO|modelos|Error|line " "build/log_$g.txt"; done; python3 scripts/folha.py $O build/v.jpg 1000
