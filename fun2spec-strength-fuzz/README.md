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

Every function also runs control postconditions:

- `true` must reject 0% of wrong answers
- `res_tmp == <real output>` must reject 100%
- the same check written with the function's own variable name, like
  `out == <real output>`, must reject 100%. This one runs where every return uses
  one plain variable. The old harness scored 0% on it.

All controls came out exactly right for every model (see `table.csv`). The
postcondition under test also held on every correct output in the runs that
finish, which matches Fun2spec's own result.

## Results (Bloomberg's published HumanEval runs, `ret:False`, quantifiers on)

| Model | Passed Fun2spec check | Wrong answers rejected | Passing specs that reject none |
|---|---|---|---|
| Qwen2.5-32B-Instruct | 103 / 129 | 59.0% | 14 / 77 |
| Qwen3-32B | 91 / 127 | 59.2% | 13 / 66 |
| Qwen2.5-Coder-7B-Instruct | 85 / 142 | 54.3% | 17 / 73 |
| gemma-2-9b-it | 59 / 130 | 69.4% | 10 / 51 |
| Phi-4-mini-instruct | 41 / 141 | 66.1% | 6 / 32 |
| Llama-3.1-8B-Instruct | 28 / 151 | 33.7% | 11 / 23 |
| QwQ-32B (small sample) | 10 / 22 | 80.0% | 0 / 8 |
| **All** | | **59.1%** | **71 / 330** |

### Correction, December 27, 2026

Earlier versions of this table were wrong, and they made many specs look weaker
than they are. A spec can name the function's own variable, like `count >= 0`,
and Fun2spec accepts that because it runs the spec inside the function. My
harness only put wrong answers into `res_tmp`, so those specs only ever saw the
correct output and scored zero.

`names.py` now points that name at the wrong answers too. The specs that reject
nothing went from 136 of 339 to 71 of 330, and Qwen2.5-Coder-7B went from 27.5%
to 54.3%.

The pass rate and the strength do not line up. Qwen2.5-Coder-7B passes 60% of
its contracts, and those contracts reject 54% of wrong answers. gemma-2-9b passes
fewer (45%), but its passing contracts reject 69%.

Example: for `get_positive`, three models wrote that each number in the output is
above 0. An empty list passes that spec, and so does the right list in reverse.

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

Across 330 passing specs and 1,258 wrong answers, the rejection rate moved from
59.1% to 60.5%. Only 14 specs rejected anything new, and 70 of the 71 specs that
rejected nothing still rejected nothing. So for these specs, weak wording limits
strength far more than the number of inputs does.

| Model | Specs | Broken by a fuzzed input | Rejected, tests only | Rejected, with fuzzing |
|---|---|---|---|---|
| Qwen2.5-32B-Instruct | 77 | 1 | 59.0% | 60.4% |
| Qwen3-32B | 66 | 2 | 59.2% | 60.0% |
| Qwen2.5-Coder-7B-Instruct | 73 | 4 | 54.3% | 55.4% |
| gemma-2-9b-it | 51 | 8 | 69.4% | 69.9% |
| Phi-4-mini-instruct | 32 | 4 | 66.1% | 71.8% |
| Llama-3.1-8B-Instruct | 23 | 2 | 33.7% | 33.7% |
| QwQ-32B (small sample) | 8 | 0 | 80.0% | 80.0% |

### The 21 broken specs, read by hand

12 are wrong specs. 7 come from my fuzzer making inputs outside the function's
domain. 1 is unclear. 1 exposed a bug in a reference solution. `verdicts.py`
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
  where the spec and the controls ran.
- Six specs are left out because they only name a piece of the output, like `n1`
  in `return {n2,n1};`, and the harness cannot swap that piece.
- Three specs that index into the output crash on an empty wrong answer before
  they give any result, so they are left out too.
- `table.csv` still counts five specs that crash partway through the test calls.
  The results table above leaves them out.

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
