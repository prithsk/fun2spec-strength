#!/usr/bin/env bash
# Fuzzed-input version of run_all.sh. Run run_all.sh first. Linux or WSL, g++ 13+.
set -e
[ -d fun2spec ] || git clone --depth 1 https://github.com/bloomberg/fun2spec
H=fun2spec/data/humaneval
for d in Qwen/Qwen2.5-32B-Instruct Qwen/Qwen2.5-Coder-7B-Instruct Qwen/Qwen3-32B Qwen/QwQ-32B \
         google/gemma-2-9b-it meta-llama/Llama-3.1-8B-Instruct microsoft/Phi-4-mini-instruct; do
  f=$(ls "$H/$d" | grep 'count:163_cot:True_ret:False.*quantifiers:True.jsonl$')
  m=$(basename $d)
  python3 fuzz.py "$H" "$H/$d/$f" "res_$m.json" "fuzz_$m.json"
done
