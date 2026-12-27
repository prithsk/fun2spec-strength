"""Mutation-test the postconditions Fun2spec generated on HumanEval C++.

For every postcondition that passed Fun2spec's own check, rewrite each
`return X;` so the function still returns X, but first checks the
postcondition against wrong outputs (mutants) of X. A mutant is "killed"
if the postcondition is false for it on at least one test call. A strong
spec kills most mutants. A weak spec lets wrong answers through.

Controls run on every function:
  ctrl_true  : postcondition `true`              -> should kill 0%
  ctrl_exact : postcondition `res_tmp == __orig` -> should kill 100%
  ctrl_named : the same, but written with the function's own variable name
               (`out == __orig` when it ends in `return out;`) -> should kill 100%

usage: python3 run.py <fun2spec>/data/humaneval <results.jsonl> <out.json>
"""
import ast, re, subprocess, tempfile, os, sys, json, pathlib, collections
from concurrent.futures import ThreadPoolExecutor
from names import point_at, cannot_test, own_name

REPO = pathlib.Path(sys.argv[1])
RESULTS = sys.argv[2]
OUT = sys.argv[3]
PRE = (pathlib.Path(__file__).parent / 'prelude.hpp').read_text()

STUB = ("{{{ret} __orig = {expr}; {{ int __mi = 0; for (auto& res_tmp : f2s_mutants(__orig)) "
        "{{ {alias} bool __ok = ({mpost}); f2s_log(__mi, __ok, !(res_tmp == __orig)); __mi++; }} }} "
        "{{ auto& res_tmp = __orig; f2s_log(-1, ({post}), 0); }} return __orig;}}")

MACROS = ('#define FORALL(a,b,i,e) ([&](){for(int i=(a);i<(int)(b);i++) if(!(e)) return false; return true;}())\n'
          '#define EXISTS(a,b,i,e) ([&](){for(int i=(a);i<(int)(b);i++) if(e) return true; return false;}())\n')

def program(cpp_file, post, name):
    src = cpp_file.read_text()
    fn, tests = src.split('#undef NDEBUG', 1)
    # declared return type of the target function, so `return "YES";` or
    # `return {a, b};` become the real type and not const char* or a brace list
    m = re.search(r'(?m)^([A-Za-z_][\w:<> ,*&]*?)\s+' + re.escape(name) + r'\s*\([^;{]*\)\s*\{', fn)
    ret = m.group(1).strip() if m else 'auto'
    # Fun2spec's tester uses `return(.*);`; non-greedy so two returns on one line stay separate
    fn = re.sub(r'\breturn\b(.*?);', lambda m: STUB.format(ret=ret, expr=m.group(1), post=post,
                **dict(zip(('alias', 'mpost'), point_at(m.group(1).strip(), post)))), fn)
    return PRE + MACROS + fn + '#undef NDEBUG' + tests

def evaluate(row, post):
    f = REPO / 'files' / pathlib.Path(row['file']).name
    with tempfile.TemporaryDirectory() as d:
        cpp = pathlib.Path(d, 'p.cpp'); cpp.write_text(program(f, post, row['function name']))
        exe = pathlib.Path(d, 'p'); log = pathlib.Path(d, 'log.txt')
        c = subprocess.run(['g++', '-std=c++17', '-O0', '-w', str(cpp), '-o', str(exe)],
                           capture_output=True, text=True, timeout=120)
        if c.returncode:
            return {'status': 'compile_error', 'err': c.stderr[-300:]}
        try:
            subprocess.run([str(exe)], env={**os.environ, 'F2S_OUT': str(log)},
                           capture_output=True, timeout=20)
        except subprocess.TimeoutExpired:
            return {'status': 'timeout'}
        if not log.exists():
            return {'status': 'no_calls'}
        lines = [tuple(map(int, l.split())) for l in log.read_text().split('\n') if l.strip()]
    orig_ok = all(ok for mi, ok, _ in lines if mi == -1)
    live = collections.defaultdict(lambda: [False, False])  # mi -> [ever differs, ever killed]
    for mi, ok, diff in lines:
        if mi < 0 or not diff:
            continue
        live[mi][0] = True
        if not ok:
            live[mi][1] = True
    n = sum(1 for v in live.values() if v[0])
    k = sum(1 for v in live.values() if v[0] and v[1])
    return {'status': 'ok', 'orig_holds': orig_ok, 'mutants': n, 'killed': k}

def unquote(post):
    # results files store C++ quotes as backticks: `a` is a char, `YES` a string
    return re.sub(r'`([^`]*)`', lambda m: "'%s'" % m.group(1) if len(m.group(1)) == 1 else '"%s"' % m.group(1), post)

def one(r):
    src = (REPO / 'files' / pathlib.Path(r['file']).name).read_text().split('#undef NDEBUG', 1)[0]
    head = re.search(re.escape(r['function name']) + r'\s*\(([^;{]*)\)\s*\{', src)
    params = re.findall(r'(\w+)\s*(?:,|$)', head.group(1)) if head else []
    name = own_name(src)
    return {'fn': r['function name'], 'post': r['postcondition'],
            'cannot_test': cannot_test(src, unquote(r['cpp_post']), params),
            'spec': evaluate(r, unquote(r['cpp_post'])),
            'ctrl_named': evaluate(r, f'{name} == __orig') if name else None,
            'ctrl_true': evaluate(r, 'true'),
            'ctrl_exact': evaluate(r, 'res_tmp == __orig')}

rows = [ast.literal_eval(l) for l in open(RESULTS) if l.strip()]
rows = [r for r in rows if r.get('result') is True]
with ThreadPoolExecutor(2) as ex:
    out = list(ex.map(one, rows))
json.dump(out, open(OUT, 'w'), indent=1)
print(len(out), 'specs tested ->', OUT)
