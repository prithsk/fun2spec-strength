"""Per-model table: how many specs pass Fun2spec's check, and how many
wrong answers those passing specs reject. Also checks the controls."""
import json, glob, ast, collections, pathlib, csv, sys
import os
H = pathlib.Path(os.environ.get('F2S_HUMANEVAL', 'fun2spec/data/humaneval'))
rows_out = []
for p in sorted(glob.glob('res_*.json')):
    model = p[4:-5]
    d = json.load(open(p))
    src = [f for f in H.glob(f'*/{model}/*.jsonl') if 'count:163_cot:True_ret:False' in f.name and 'quantifiers:True' in f.name][0]
    total = sum(1 for l in open(src) if l.strip())
    # only functions where both the spec and the controls ran
    ok = [x for x in d if all(x[k]['status'] == 'ok' for k in ('spec', 'ctrl_true', 'ctrl_exact')) and x['spec']['mutants'] > 0
          and not x['cannot_test']]
    m = sum(x['spec']['mutants'] for x in ok); k = sum(x['spec']['killed'] for x in ok)
    zero = sum(1 for x in ok if x['spec']['killed'] == 0)
    full = sum(1 for x in ok if x['spec']['killed'] == x['spec']['mutants'])
    ct = sum(x['ctrl_true']['killed'] for x in ok); ce = sum(x['ctrl_exact']['killed'] for x in ok)
    cm = sum(x['ctrl_exact']['mutants'] for x in ok)
    named = [x['ctrl_named'] for x in ok if x['ctrl_named'] and x['ctrl_named']['status'] == 'ok']
    nk = sum(x['killed'] for x in named); nm = sum(x['mutants'] for x in named)
    holds = all(x['spec']['orig_holds'] for x in ok)
    rows_out.append(dict(model=model, generated=total, passed=len(d), tested=len(ok),
                         wrong_answers=m, rejected=k, reject_rate=round(100*k/m, 1) if m else None,
                         specs_reject_none=zero, specs_reject_all=full,
                         ctrl_true=f'{ct}/{cm}', ctrl_exact=f'{ce}/{cm}', ctrl_named=f'{nk}/{nm}', spec_holds_on_correct=holds))
w = csv.DictWriter(sys.stdout, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)
