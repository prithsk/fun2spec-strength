"""Before and after fuzzing, per model. Writes CSV to stdout.

all_*       every spec that runs cleanly on the test inputs; a fuzzed input
            counts only if the spec still holds on the correct output there
survivors_* only the specs that no fuzzed input broke
"""
import csv, glob, json, sys

def rate(xs, key):
    m = sum(x['mutants'] for x in xs)
    return round(100 * sum(x[key] for x in xs) / m, 1) if m else None

rows = []
for p in sorted(glob.glob('fuzz_*.json')):
    d = json.load(open(p))
    ok = [x for x in d if x['status'] == 'ok']
    live = [x for x in ok if x['fuzz_broke'] == 0]
    rows.append(dict(
        model=p[5:-5], old_specs=len(d),
        crash_on_tests=sum(x['status'] == 'crashes_on_tests' for x in d),
        other_skips=sum(x['status'] not in ('ok', 'crashes_on_tests') for x in d),
        call_themselves=sum(x['calls_itself'] for x in ok),
        specs=len(ok), broke=len(ok) - len(live),
        wrong_answers=sum(x['mutants'] for x in ok),
        all_before=rate(ok, 'killed_before'), all_after_10=rate(ok, 'killed_at_10'),
        all_after_100=rate(ok, 'killed_at_100'), all_after=rate(ok, 'killed_after'),
        all_none_before=sum(x['killed_before'] == 0 for x in ok), all_none_after=sum(x['killed_after'] == 0 for x in ok),
        survivors=len(live), survivors_before=rate(live, 'killed_before'), survivors_after=rate(live, 'killed_after'),
        survivors_none_before=sum(x['killed_before'] == 0 for x in live),
        survivors_none_after=sum(x['killed_after'] == 0 for x in live)))
w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
