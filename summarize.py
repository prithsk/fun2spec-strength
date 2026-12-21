import json, collections, sys
for path in sys.argv[1:]:
    d = json.load(open(path))
    print('==', path, len(d), 'passing specs')
    for key in ['spec', 'ctrl_true', 'ctrl_exact']:
        st = collections.Counter(x[key]['status'] for x in d)
        ok = [x[key] for x in d if x[key]['status'] == 'ok' and x[key]['mutants'] > 0]
        m = sum(o['mutants'] for o in ok); k = sum(o['killed'] for o in ok)
        print(f"  {key:10s} {dict(st)} orig_holds {sum(o['orig_holds'] for o in ok)}/{len(ok)} killed {k}/{m}")
