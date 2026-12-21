# How strong are Fun2spec's passing contracts?

Fun2spec counts a postcondition as good if it holds on every test call. That
check says the contract is true. It does not say the contract is strong: a
postcondition like `res_tmp >= 0` for `strlen` holds on every test and also
holds for almost every wrong answer.

This harness measures strength automatically with mutation testing. For every
postcondition that passed Fun2spec's own check on HumanEval C++, it rewrites each
`return X;` so the function still returns `X`, but first evaluates the
postcondition on wrong outputs made from `X`:

- numbers: `x+1`, `x-1`, `0`, `-x`
- bools: `!x`
- strings: append a char, empty string, drop the first char
- vectors: empty, drop last, append a copy of the first, reverse

A wrong answer counts as rejected if the postcondition is false for it on at least
one test call. Wrong answers equal to the real output on every call are skipped.

## Checks that the harness works

Every function also runs two control postconditions:

- `true` must reject 0% of wrong answers
- `res_tmp == <real output>` must reject 100%

Both controls came out exactly right for every model (see `table.csv`). The
postcondition under test also held on every correct output, which matches
Fun2spec's own result.

## Results (Bloomberg's published HumanEval runs, `ret:False`, quantifiers on)

| Model | Passed Fun2spec check | Wrong answers rejected | Passing specs that reject none |
|---|---|---|---|
| Qwen2.5-32B-Instruct | 103 / 129 | 53.1% | 19 / 78 |
| Qwen3-32B | 91 / 127 | 45.7% | 28 / 69 |
| Qwen2.5-Coder-7B-Instruct | 85 / 142 | 26.4% | 56 / 80 |
| gemma-2-9b-it | 59 / 130 | 69.4% | 10 / 51 |
| Phi-4-mini-instruct | 41 / 141 | 56.0% | 11 / 35 |
| Llama-3.1-8B-Instruct | 28 / 151 | 26.4% | 16 / 25 |
| QwQ-32B (small sample) | 10 / 22 | 80.0% | 0 / 8 |

The pass rate and the strength do not line up. Qwen2.5-Coder-7B passes 60% of
its contracts, but those contracts reject only 26% of wrong answers, and 56 of
the 80 that ran reject no wrong answer at all. gemma-2-9b passes fewer (45%), but
its passing contracts reject 69%.

The paper notes that its correct / strongest labels involve subjective
judgment. This gives an automatic number for the same question.

## Limits

- The wrong answers are simple edits, not every possible wrong output.
- A partial contract can be correct and still reject few edits. Low strength is
  not the same as wrong.
- A few functions are skipped where the rewrite does not compile (for example
  `return` inside a nested lambda). `tested` in `table.csv` counts only functions
  where the spec and both controls ran.

## Run it

Needs Linux or WSL with g++ (C++17) and Python 3. No GPU and no model calls: it
reuses the results files in the fun2spec repo.

```
git clone https://github.com/bloomberg/fun2spec
H=fun2spec/data/humaneval
python3 run.py $H "$H/Qwen/Qwen2.5-Coder-7B-Instruct/<the count:163 ret:False results .jsonl>" res_Qwen2.5-Coder-7B-Instruct.json
python3 table.py > table.csv
```

`table.py` reads the repo path from `F2S_HUMANEVAL` (default `fun2spec/data/humaneval`).

The quickest way to rerun everything is `bash run_all.sh`. It clones the
fun2spec repo, runs all seven models and rewrites `table.csv`.

## Credit

The HumanEval C++ files and the generated postconditions come from Bloomberg's
[fun2spec](https://github.com/bloomberg/fun2spec) repo (MIT License,
Copyright (c) 2024 Bloomberg Finance L.P.). This repo adds only the
mutation-testing harness and the results.

Note: rerunning on another g++ version can move a few rows by under half a percent, because some postconditions read past the end of an empty wrong-answer list, which is undefined behavior in C++. table.csv is the latest run; the README table is the first run.
