// Small in-domain fuzzer. It starts from the arguments the HumanEval tests pass,
// then makes small random edits that stay inside the ranges, lengths and
// characters those tests already use.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <map>
#include <set>
#include <tuple>
#include <utility>
#include <algorithm>
#include <type_traits>
#include <cmath>
#include <unistd.h>
#include <signal.h>
#include <sys/wait.h>
#include <sys/time.h>
#include <fcntl.h>

static uint64_t f2s_state = 0x9E3779B97F4A7C15ull;
static uint64_t f2s_rand() { f2s_state ^= f2s_state << 13; f2s_state ^= f2s_state >> 7; f2s_state ^= f2s_state << 17; return f2s_state; }
static size_t f2s_below(size_t n) { return n ? f2s_rand() % n : 0; }

// fallback for any other type: only reuse values the tests already pass
template<class T, class = void> struct Dom {
  std::vector<T> seen;
  void add(const T& x) { seen.push_back(x); }
  T edit(const T& x) { return seen.empty() ? x : seen[f2s_below(seen.size())]; }
};

template<> struct Dom<bool> {
  void add(bool) {}
  bool edit(bool) { return f2s_below(2); }
};

template<> struct Dom<char> {
  std::set<char> alpha;
  void add(char c) { alpha.insert(c); }
  char edit(char c) { if (alpha.empty()) return c; auto it = alpha.begin(); std::advance(it, f2s_below(alpha.size())); return *it; }
};

template<class T> struct Dom<T, std::enable_if_t<std::is_integral_v<T> && !std::is_same_v<T,bool> && !std::is_same_v<T,char>>> {
  bool any = false; T lo{}, hi{}; std::vector<T> seen;
  void add(const T& x) { if (!any) { lo = hi = x; any = true; } lo = std::min(lo, x); hi = std::max(hi, x); seen.push_back(x); }
  T edit(const T& x) {
    if (!any) return x;
    long long v = (long long)x, L = (long long)lo, H = (long long)hi;
    switch (f2s_below(4)) {
      case 0: v += (long long)f2s_below(3) - 1; break;
      case 1: v += (long long)f2s_below(21) - 10; break;
      case 2: v = L + (long long)(f2s_rand() % ((unsigned long long)(H - L) + 1)); break;
      default: v = (long long)seen[f2s_below(seen.size())];
    }
    return (T)std::max(L, std::min(H, v));
  }
};

template<class T> struct Dom<T, std::enable_if_t<std::is_floating_point_v<T>>> {
  bool any = false; T lo{}, hi{}; std::vector<T> seen;
  void add(const T& x) { if (!any) { lo = hi = x; any = true; } lo = std::min(lo, x); hi = std::max(hi, x); seen.push_back(x); }
  T edit(const T& x) {
    if (!any) return x;
    T v = x;
    switch (f2s_below(3)) {
      case 0: v += (T)(((int)f2s_below(21) - 10) / 10.0); break;
      case 1: v = lo + (hi - lo) * (T)(f2s_below(10001) / 10000.0); v = (T)(std::round(v * 100) / 100); break;
      default: v = seen[f2s_below(seen.size())];
    }
    return std::max(lo, std::min(hi, v));
  }
};

template<> struct Dom<std::string> {
  std::string alpha; std::vector<std::string> seen; size_t lo = SIZE_MAX, hi = 0;
  void add(const std::string& s) {
    seen.push_back(s); lo = std::min(lo, s.size()); hi = std::max(hi, s.size());
    for (char c : s) if (alpha.find(c) == std::string::npos) alpha += c;
  }
  std::string edit(const std::string& x) {
    std::string s = x;
    if (alpha.empty()) return s;
    char c = alpha[f2s_below(alpha.size())];
    switch (f2s_below(7)) {
      case 0: if (!s.empty()) s[f2s_below(s.size())] = c; break;
      case 1: s.insert(s.begin() + f2s_below(s.size() + 1), c); break;
      case 2: if (!s.empty()) s.erase(s.begin() + f2s_below(s.size())); break;
      case 3: if (s.size() > 1) std::swap(s[f2s_below(s.size())], s[f2s_below(s.size())]); break;
      case 4: if (!s.empty()) { size_t a = f2s_below(s.size()); s.insert(f2s_below(s.size() + 1), s.substr(a, 1 + f2s_below(3))); } break;
      case 5: { const std::string& o = seen[f2s_below(seen.size())]; s = s.substr(0, f2s_below(s.size() + 1)) + o.substr(f2s_below(o.size() + 1)); } break;
      default: s = seen[f2s_below(seen.size())];
    }
    if (s.size() > hi) s.resize(hi);
    while (s.size() < lo) s += alpha[f2s_below(alpha.size())];
    return s;
  }
};

template<class E> struct Dom<std::vector<E>> {
  Dom<E> elem; std::vector<std::vector<E>> seen; std::vector<E> pool; size_t lo = SIZE_MAX, hi = 0;
  void add(const std::vector<E>& v) {
    seen.push_back(v); lo = std::min(lo, v.size()); hi = std::max(hi, v.size());
    for (const E& e : v) { elem.add(e); pool.push_back(e); }
  }
  std::vector<E> edit(const std::vector<E>& x) {
    std::vector<E> v = x;
    switch (f2s_below(8)) {
      case 0: case 1: if (!v.empty()) { size_t i = f2s_below(v.size()); E e = v[i]; v[i] = elem.edit(e); } break;
      case 2: if (!pool.empty()) { E e = pool[f2s_below(pool.size())]; if (f2s_below(2)) e = elem.edit(e); v.insert(v.begin() + f2s_below(v.size() + 1), e); } break;
      case 3: if (!v.empty()) v.erase(v.begin() + f2s_below(v.size())); break;
      case 4: if (v.size() > 1) { size_t i = f2s_below(v.size()), j = f2s_below(v.size()); E a = v[i], b = v[j]; v[i] = b; v[j] = a; } break;
      case 5: if (!v.empty()) { E e = v[f2s_below(v.size())]; v.insert(v.begin() + f2s_below(v.size() + 1), e); } break;
      case 6: for (size_t i = v.size(); i > 1; --i) { size_t j = f2s_below(i); E a = v[i-1], b = v[j]; v[i-1] = b; v[j] = a; } break;
      default: v = seen[f2s_below(seen.size())];
    }
    if (v.size() > hi) v.resize(hi);
    while (v.size() < lo && !pool.empty()) v.push_back(pool[f2s_below(pool.size())]);
    return v;
  }
};

template<class K, class V> struct Dom<std::map<K,V>> {
  Dom<V> val; std::vector<std::map<K,V>> seen; std::vector<std::pair<K,V>> pool; size_t lo = SIZE_MAX, hi = 0;
  void add(const std::map<K,V>& m) {
    seen.push_back(m); lo = std::min(lo, m.size()); hi = std::max(hi, m.size());
    for (auto& kv : m) { val.add(kv.second); pool.push_back(kv); }
  }
  std::map<K,V> edit(const std::map<K,V>& x) {
    std::map<K,V> m = x;
    switch (f2s_below(4)) {
      case 0: if (!m.empty()) { auto it = m.begin(); std::advance(it, f2s_below(m.size())); it->second = val.edit(it->second); } break;
      case 1: if (!pool.empty()) m.insert(pool[f2s_below(pool.size())]); break;
      case 2: if (m.size() > lo && !m.empty()) { auto it = m.begin(); std::advance(it, f2s_below(m.size())); m.erase(it); } break;
      default: m = seen[f2s_below(seen.size())];
    }
    while (m.size() > hi) m.erase(std::prev(m.end()));
    return m;
  }
};

// printable form of an input, used to skip repeats and to report counterexamples
static std::string f2s_show(const std::string& s);
static std::string f2s_show(bool b) { return b ? "true" : "false"; }
static std::string f2s_show(char c) { return std::string("'") + c + "'"; }
template<class T> static std::enable_if_t<std::is_arithmetic_v<T> && !std::is_same_v<T,bool> && !std::is_same_v<T,char>, std::string> f2s_show(T x) {
  char b[64]; snprintf(b, sizeof b, std::is_floating_point_v<T> ? "%.10g" : "%.0f", (double)x); return b; }
template<class T> static std::string f2s_show(const std::vector<T>& v);
template<class K, class V> static std::string f2s_show(const std::map<K,V>& m);
template<class T> static std::enable_if_t<!std::is_arithmetic_v<T>, std::string> f2s_show(const T&) { return "?"; }
static std::string f2s_show(const std::string& s) {
  std::string o = "\""; for (char c : s) { if (c == '\n') o += "\\n"; else if (c == '\t') o += "\\t"; else { if (c == '"' || c == '\\') o += '\\'; o += c; } } return o + "\""; }
template<class T> static std::string f2s_show(const std::vector<T>& v) {
  std::string o = "{"; for (size_t i = 0; i < v.size(); ++i) { if (i) o += ", "; o += f2s_show((T)v[i]); } return o + "}"; }
template<class K, class V> static std::string f2s_show(const std::map<K,V>& m) {
  std::string o = "{"; for (auto& kv : m) o += "[" + f2s_show(kv.first) + "]=" + f2s_show(kv.second) + " "; return o + "}"; }

template<class Tup, size_t... I> static std::string f2s_show_args(const Tup& t, std::index_sequence<I...>) {
  std::string o; ((o += (I ? ", " : "") + f2s_show(std::get<I>(t))), ...); return o; }

// Relations every test call obeys, kept for new inputs: equal lengths, a <= b
// between numbers, square or rectangular grids.
template<class T> struct is_grid : std::false_type {};
template<class E> struct is_grid<std::vector<std::vector<E>>> : std::true_type {};
template<class T, class = void> struct has_size : std::false_type {};
template<class T> struct has_size<T, std::void_t<decltype(std::declval<const T&>().size())>> : std::true_type {};

template<class T> static int f2s_shape(const T& x) {   // bit 1: rectangular, bit 2: square
  if constexpr (is_grid<T>::value) {
    int bits = 3;
    for (auto& row : x) { if (row.size() != x[0].size()) bits &= ~1; if (row.size() != x.size()) bits &= ~2; }
    return bits;
  } else return 0;
}

template<class Tup, size_t I, size_t J> static bool f2s_pair_rel(const Tup& t, int rel) {
  using A = std::tuple_element_t<I, Tup>; using B = std::tuple_element_t<J, Tup>;
  if constexpr (has_size<A>::value && has_size<B>::value) return rel == 0 && std::get<I>(t).size() == std::get<J>(t).size();
  else if constexpr (std::is_arithmetic_v<A> && std::is_same_v<A, B> && !std::is_same_v<A, bool>) return rel == 1 && std::get<I>(t) <= std::get<J>(t);
  else return false;
}

template<class Tup, size_t... K> static std::vector<bool> f2s_relations(const Tup& t, std::index_sequence<K...>) {
  constexpr size_t n = std::tuple_size_v<Tup>;
  std::vector<bool> r;
  auto pair = [&]<size_t P>(std::integral_constant<size_t, P>) {
    constexpr size_t i = P / n, j = P % n;
    bool eq = false, le = false;
    if constexpr (i != j) { eq = f2s_pair_rel<Tup, i, j>(t, 0); le = f2s_pair_rel<Tup, i, j>(t, 1); }
    r.push_back(eq); r.push_back(le);
  };
  (pair(std::integral_constant<size_t, K>{}), ...);
  auto shape = [&]<size_t I>(std::integral_constant<size_t, I>) { int b = f2s_shape(std::get<I>(t)); r.push_back(b & 1); r.push_back(b & 2); };
  [&]<size_t... I>(std::index_sequence<I...>) { (shape(std::integral_constant<size_t, I>{}), ...); }(std::make_index_sequence<n>{});
  return r;
}

// deterministic: the same seed calls always give the same list of new inputs
template<class... A> static std::vector<std::tuple<A...>> f2s_generate(const std::vector<std::tuple<A...>>& seeds, size_t n) {
  std::vector<std::tuple<A...>> out;
  if (seeds.empty()) return out;
  std::tuple<Dom<A>...> dom;
  auto idx = std::index_sequence_for<A...>{};
  auto add = [&]<size_t... I>(const std::tuple<A...>& s, std::index_sequence<I...>) { (std::get<I>(dom).add(std::get<I>(s)), ...); };
  std::set<std::string> used;
  for (auto& s : seeds) { add(s, idx); used.insert(f2s_show_args(s, idx)); }
  f2s_state = 0x9E3779B97F4A7C15ull;
  constexpr size_t na = sizeof...(A);
  auto pairs = std::make_index_sequence<na * na>{};
  std::vector<bool> must = f2s_relations(seeds[0], pairs);
  for (auto& sd : seeds) { auto r = f2s_relations(sd, pairs); for (size_t i = 0; i < must.size(); ++i) must[i] = must[i] && r[i]; }
  for (size_t tries = 0; out.size() < n && tries < n * 40; ++tries) {
    std::tuple<A...> t = seeds[f2s_below(seeds.size())];
    auto change = [&]<size_t... I>(std::index_sequence<I...>) {
      size_t edits = 1 + f2s_below(3);
      for (size_t e = 0; e < edits; ++e) {
        size_t which = f2s_below(sizeof...(I));
        ((which == I ? (void)(std::get<I>(t) = std::get<I>(dom).edit(std::get<I>(t))) : (void)0), ...);
      }
    };
    change(idx);
    auto have = f2s_relations(t, pairs);
    bool keeps = true; for (size_t i = 0; i < must.size(); ++i) if (must[i] && !have[i]) keeps = false;
    if (!keeps) continue;
    if (used.insert(f2s_show_args(t, idx)).second) out.push_back(std::move(t));
  }
  return out;
}

// run `body` in a child process so a crash or a hang only drops that input
template<class F> static int f2s_isolated(F body) {
  pid_t p = fork();
  if (p == 0) {
    struct itimerval it{}; it.it_value.tv_usec = 300000; setitimer(ITIMER_REAL, &it, nullptr);
    body();
    _exit(0);
  }
  int st = 0; waitpid(p, &st, 0);
  if (WIFEXITED(st) && WEXITSTATUS(st) == 0) return 0;
  if (WIFSIGNALED(st) && WTERMSIG(st) == SIGALRM) return 2;
  return 1;
}
