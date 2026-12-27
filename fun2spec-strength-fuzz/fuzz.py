"""Add fuzzed inputs to the strength test.

For each function:
  1. validator: the untouched reference solution, built with sanitizers, runs
     every fuzzed input. Inputs that crash or hang it are dropped.
  2. scorer: the same code as run.py builds (same compiler flags), with the
     postcondition and mutants at every return. It scores the test inputs
     first, then the accepted fuzzed inputs.

A fuzzed input where the postcondition is false on the CORRECT output is a
counterexample. It never counts as a rejection.

usage: python3 fuzz.py <fun2spec>/data/humaneval <results.jsonl> <res_model.json> <out.json> [--post true|exact]
"""
import ast, json, os, pathlib, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from names import point_at

REPO, RESULTS, BASE, OUT = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
FORCE = {'true': 'true', 'exact': 'res_tmp == __orig'}.get(sys.argv[6]) if '--post' in sys.argv else None
HERE = pathlib.Path(__file__).resolve().parent
PRE = (HERE / 'prelude.hpp').read_text()
FUZZ = (HERE / 'fuzz.hpp').read_text()
N = int(os.environ.get('F2S_N', 1000))
CACHE = HERE / 'cache'; CACHE.mkdir(exist_ok=True)

MACROS = ('#define FORALL(a,b,i,e) ([&](){for(int i=(a);i<(int)(b);i++) if(!(e)) return false; return true;}())\n'
          '#define EXISTS(a,b,i,e) ([&](){for(int i=(a);i<(int)(b);i++) if(e) return true; return false;}())\n')

# what one call collected: did the spec hold on the correct output, which
# wrong answers differed, and which were rejected
ACC = r'''
static bool f2s_ok = true; static unsigned f2s_diff = 0, f2s_kill = 0; static int f2s_fd = -1;
static void f2s_mut(int mi, bool ok, bool differs) { if (differs) { f2s_diff |= 1u << mi; if (!ok) f2s_kill |= 1u << mi; } }
static void f2s_orig(bool ok) { f2s_ok = f2s_ok && ok; }
static void f2s_begin() { f2s_ok = true; f2s_diff = 0; f2s_kill = 0; }
static void f2s_end(char kind, size_t id) {
  if (f2s_fd < 0) f2s_fd = open(getenv("F2S_OUT"), O_WRONLY | O_APPEND | O_CREAT, 0600);
  char b[96]; int n = snprintf(b, sizeof b, "%c %zu %d %u %u\n", kind, id, (int)f2s_ok, f2s_diff, f2s_kill);
  if (write(f2s_fd, b, n) != n) _exit(3);
}
'''

STUB = ("{{{ret} __orig = {expr}; {{ int __mi = 0; for (auto& res_tmp : f2s_mutants(__orig)) "
        "{{ {alias} bool __ok = ({mpost}); f2s_mut(__mi, __ok, !(res_tmp == __orig)); __mi++; }} }} "
        "{{ auto& res_tmp = __orig; f2s_orig(({post})); }} return __orig;}}")

def split_params(s):
    out, depth, cur = [], 0, ''
    for c in s:
        depth += c in '<('
        depth -= c in '>)'
        if c == ',' and depth == 0:
            out.append(cur); cur = ''
        else:
            cur += c
    if cur.strip():
        out.append(cur)
    return [re.match(r'(?s)^\s*(.*?)\s*\b(\w+)\s*$', p).groups() for p in out]

def program(cpp_file, name, post):
    """post=None builds the validator (reference code untouched)."""
    src = cpp_file.read_text()
    fn, tests = src.split('#undef NDEBUG', 1)
    m = re.search(r'(?m)^([A-Za-z_][\w:<> ,*&]*?)\s+' + re.escape(name) + r'\s*\(([^;{]*)\)\s*\{', fn)
    ret, params = m.group(1).strip(), split_params(m.group(2))
    decl = ', '.join(f'{t} {n}' for t, n in params)
    types = ', '.join(f'std::decay_t<{t}>' for t, n in params)
    names = ', '.join(n for t, n in params)
    header = fn[m.start():m.end()].replace(name, name + '__impl', 1)
    fn = fn[:m.start()] + f'{ret} {name}({decl});\n' + header + fn[m.end():]
    if post is not None:
        fn = re.sub(r'\breturn\b(.*?);', lambda x: STUB.format(ret=ret, expr=x.group(1), post=post,
                    **dict(zip(('alias', 'mpost'), point_at(x.group(1).strip(), post)))), fn)
    tests = re.sub(r'\bint\s+main\s*\(\s*\)', 'void f2s_test_main()', tests)
    tests = re.sub(r'\breturn\s+0\s*;', 'return;', tests)
    wrapper = f'''
static int f2s_depth = 0;
static std::vector<std::tuple<{types}>> f2s_seeds;
{ret} {name}({decl}) {{
  bool top = f2s_depth == 0;
  if (top) {{ f2s_seeds.emplace_back({names}); f2s_begin(); }}
  ++f2s_depth; {ret} r = {name}__impl({names}); --f2s_depth;
  if (top) f2s_end('S', f2s_seeds.size() - 1);
  return r;
}}
'''
    if post is None:
        main = f'''
int main() {{
  f2s_test_main();
  auto inputs = f2s_generate(f2s_seeds, {N});
  FILE* f = fopen(getenv("F2S_VALID"), "w");
  int hangs = 0;
  for (size_t i = 0; i < inputs.size() && hangs < 40; ++i) {{
    fflush(f);
    int rc = f2s_isolated([&] {{ auto t = inputs[i]; f2s_depth = 1; std::apply([](auto&... a) {{ {name}__impl(a...); }}, t); }});
    if (rc == 2) ++hangs;
    if (rc == 0) fprintf(f, "%zu\\t%s\\n", i, f2s_show_args(inputs[i], std::make_index_sequence<{len(params)}>{{}}).c_str());
  }}
  fclose(f);
  return 0;
}}
'''
    else:
        main = f'''
int main() {{
  f2s_test_main();
  auto inputs = f2s_generate(f2s_seeds, {N});
  std::vector<size_t> ok; {{ FILE* f = fopen(getenv("F2S_VALID"), "r"); size_t i; while (f && fscanf(f, "%zu%*[^\\n]", &i) == 1) ok.push_back(i); }}
  for (size_t i : ok) {{
    int rc = f2s_isolated([&] {{ auto t = inputs[i]; f2s_depth = 1; f2s_begin(); std::apply([](auto&... a) {{ {name}__impl(a...); }}, t); f2s_end('F', i); }});
    if (rc) {{ FILE* f = fopen(getenv("F2S_OUT"), "a"); fprintf(f, "X %zu 0 0 0\\n", i); fclose(f); }}
  }}
  return 0;
}}
'''
    return PRE + FUZZ + ACC + MACROS + fn + wrapper + '#undef NDEBUG' + tests + main

def build(code, exe, flags):
    cpp = str(exe) + '.cpp'
    pathlib.Path(cpp).write_text(code)
    c = subprocess.run(['g++', '-std=c++20', '-w', *flags, cpp, '-o', str(exe)], capture_output=True, text=True, timeout=300)
    return c.returncode == 0, c.stderr[-600:]

def validate(row):
    """One validator run per source file; all models share it."""
    f = REPO / 'files' / pathlib.Path(row['file']).name
    out = CACHE / (f.stem + '.valid')
    if out.exists():
        return out
    with tempfile.TemporaryDirectory() as d:
        exe = pathlib.Path(d, 'v')
        ok, err = build(program(f, row['function name'], None), exe,
                        ['-O0', '-D_GLIBCXX_ASSERTIONS', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])
        if not ok:
            (CACHE / (f.stem + '.err')).write_text(err)
            return None
        tmp = str(out) + '.tmp'
        try:
            subprocess.run([str(exe)], env={**os.environ, 'F2S_VALID': tmp, 'F2S_OUT': os.devnull,
                                            'ASAN_OPTIONS': 'detect_leaks=0:handle_abort=0'},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
        except subprocess.TimeoutExpired:
            return None
        if not os.path.exists(tmp):
            return None
        os.replace(tmp, out)
    return out

def score(job):
    row, base = job
    f = REPO / 'files' / pathlib.Path(row['file']).name
    res = {'fn': row['function name'], 'post': row['postcondition'], 'file': f.name,
           'calls_itself': bool(re.search(r'\b' + re.escape(row['function name']) + r'\s*\(', row['cpp_post'])),
           'base_killed': base['spec']['killed'], 'base_mutants': base['spec']['mutants']}
    if base['cannot_test']:
        return {**res, 'status': 'cannot_test'}
    valid = validate(row)
    if valid is None:
        return {**res, 'status': 'validator_failed'}
    post = FORCE or re.sub(r'`([^`]*)`', lambda m: "'%s'" % m.group(1) if len(m.group(1)) == 1 else '"%s"' % m.group(1), row['cpp_post'])
    with tempfile.TemporaryDirectory() as d:
        exe, log = pathlib.Path(d, 's'), pathlib.Path(d, 'log.txt')
        ok, err = build(program(f, row['function name'], post), exe, ['-O0'])
        if not ok:
            return {**res, 'status': 'compile_error', 'err': err}
        try:
            run = subprocess.run([str(exe)], env={**os.environ, 'F2S_OUT': str(log), 'F2S_VALID': str(valid)},
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
        except subprocess.TimeoutExpired:
            return {**res, 'status': 'timeout'}
        lines = [l.split() for l in log.read_text().split('\n') if l.strip()] if log.exists() else []
    inputs = dict(l.split('\t', 1) for l in valid.read_text().split('\n') if '\t' in l)
    seeds = [(int(a), int(b), int(c), int(d)) for k, a, b, c, d in lines if k == 'S']
    diff = kill = 0
    for _, okk, dm, km in seeds:
        diff |= dm; kill |= km
    seed_kill = kill
    fuzz = [l for l in lines if l[0] == 'F']
    bad, curve, used = [], {}, 0
    for n, (_, i, okk, dm, km) in enumerate(fuzz, 1):
        if okk == '1':
            kill |= int(km); used += 1
        else:
            bad.append(int(i))
        if n in (10, 100):
            curve[n] = bin(kill & diff).count('1')
    count = lambda x: bin(x & diff).count('1')
    if run.returncode != 0:   # the spec crashes on the test inputs themselves
        return {**res, 'status': 'crashes_on_tests', 'mutants': bin(diff).count('1'), 'killed_before': count(seed_kill)}
    return {**res, 'status': 'ok', 'run_ok': run.returncode == 0,
            'seed_holds': all(s[1] for s in seeds), 'mutants': bin(diff).count('1'),
            'killed_before': count(seed_kill), 'killed_after': count(kill),
            'killed_at_10': curve.get(10, count(kill)), 'killed_at_100': curve.get(100, count(kill)),
            'fuzz_inputs': len(fuzz), 'fuzz_held': used, 'fuzz_broke': len(bad),
            'spec_crashed_on': sum(1 for l in lines if l[0] == 'X'),
            'counterexample': inputs.get(str(bad[0])) if bad else None}

rows = [ast.literal_eval(l) for l in open(RESULTS) if l.strip()]
rows = [r for r in rows if r.get('result') is True]
base = json.load(open(BASE))
assert [r['function name'] for r in rows] == [b['fn'] for b in base]
jobs = [(r, b) for r, b in zip(rows, base)
        if all(b[k]['status'] == 'ok' for k in ('spec', 'ctrl_true', 'ctrl_exact')) and b['spec']['mutants'] > 0]
with ThreadPoolExecutor(1) as ex:          # one validator per file before scoring
    list(ex.map(validate, [j[0] for j in jobs]))
with ThreadPoolExecutor(2) as ex:
    out = list(ex.map(score, jobs))
json.dump(out, open(OUT, 'w'), indent=1)
print(len(out), 'specs ->', OUT)
