#!/usr/bin/env bash
# Runs the strength test on every model's HumanEval results and builds table.csv.
# Usage (from this folder, in Linux or WSL):  bash run_all.sh
set -e
[ -d fun2spec ] || git clone --depth 1 https://github.com/bloomberg/fun2spec
H=fun2spec/data/humaneval
for d in Qwen/Qwen2.5-32B-Instruct Qwen/Qwen2.5-Coder-7B-Instruct Qwen/Qwen3-32B Qwen/QwQ-32B \
         google/gemma-2-9b-it meta-llama/Llama-3.1-8B-Instruct microsoft/Phi-4-mini-instruct; do
  f=$(ls "$H/$d" | grep 'count:163_cot:True_ret:False.*quantifiers:True.jsonl$')
  python3 run.py "$H" "$H/$d/$f" "res_$(basename $d).json"
done
F2S_HUMANEVAL=$H python3 table.py > table.csv
cat table.csv
