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
postcondition under test also held on every correct output in the runs that
finish, which matches Fun2spec's own result.

## Results (Bloomberg's published HumanEval runs, `ret:False`, quantifiers on)

Correction: an earlier version of this table counted seven postconditions that
crash partway through the test calls, using whatever was logged before the
crash. They are left out below, which moves Qwen2.5-Coder-7B from 26.4% to 27.5%.
`table.csv` is the old output and still includes them. `table_fuzz.csv` has the
corrected numbers.

| Model | Passed Fun2spec check | Wrong answers rejected | Passing specs that reject none |
|---|---|---|---|
| Qwen2.5-32B-Instruct | 103 / 129 | 52.9% | 19 / 77 |
| Qwen3-32B | 91 / 127 | 45.7% | 28 / 69 |
| Qwen2.5-Coder-7B-Instruct | 85 / 142 | 27.5% | 53 / 77 |
| gemma-2-9b-it | 59 / 130 | 69.4% | 10 / 51 |
| Phi-4-mini-instruct | 41 / 141 | 55.5% | 11 / 33 |
| Llama-3.1-8B-Instruct | 28 / 151 | 27.6% | 15 / 24 |
| QwQ-32B (small sample) | 10 / 22 | 80.0% | 0 / 8 |

The pass rate and the strength do not line up. Qwen2.5-Coder-7B passes 60% of
its contracts, but those contracts reject only 28% of wrong answers, and 53 of
the 77 that ran cleanly reject no wrong answer at all. gemma-2-9b passes fewer
(45%), but its passing contracts reject 69%.

The paper notes that its correct / strongest labels involve subjective
judgment. This gives an automatic number for the same question.

## Does more input help? Fuzzed inputs

`fuzz.py` makes up to 1000 new inputs per function by editing the arguments the
tests already pass. It stays inside their ranges, lengths and characters, and
keeps simple relations such as equal lengths. The untouched reference solution,
built with AddressSanitizer and UBSan, runs each input first, and inputs that
crash or hang it are dropped. A fuzzed input where the postcondition is false on
the correct output counts as a counterexample and never as a rejection.

This is random in-domain testing. It is not coverage-guided like libFuzzer.

Across 339 passing specs and 1,293 wrong answers, the rejection rate moved from
47.3% to 47.9%. Only 8 specs rejected anything new, and all 136 specs that
rejected nothing still rejected nothing. So for these specs, weak wording limits
strength far more than the number of inputs does.

| Model | Specs | Broken by a fuzzed input | Rejected, tests only | Rejected, with fuzzing |
|---|---|---|---|---|
| Qwen2.5-32B-Instruct | 77 | 1 | 52.9% | 54.3% |
| Qwen3-32B | 69 | 2 | 45.7% | 46.1% |
| Qwen2.5-Coder-7B-Instruct | 77 | 5 | 27.5% | 27.5% |
| gemma-2-9b-it | 51 | 8 | 69.4% | 69.9% |
| Phi-4-mini-instruct | 33 | 4 | 55.5% | 57.0% |
| Llama-3.1-8B-Instruct | 24 | 2 | 27.6% | 27.6% |
| QwQ-32B (small sample) | 8 | 0 | 80.0% | 80.0% |

### The 22 broken specs, read by hand

12 are wrong specs. 7 come from my fuzzer making inputs outside the function's
domain. 1 is unclear. 2 exposed a bug in a reference solution. `verdicts.py`
lists the reason for each.

The reference bug is `can_arrange` (`cpp135.cpp`). The docstring asks for the
last index whose element is smaller than the one before it. The C++ solution
tests `arr[i] <= i`, so it returns 4 for `{5,3,2,1,4}` where the answer is 3. It
passes all of its tests. The original Python HumanEval solution is correct.

Run it after `run_all.sh`:

```
bash run_fuzz.sh
python3 table_fuzz.py > table_fuzz.csv
python3 verdicts.py > verdicts.csv
```

Tested with g++ 13. Some functions have small input spaces or strict
preconditions, so they get fewer than 1000 inputs.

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
