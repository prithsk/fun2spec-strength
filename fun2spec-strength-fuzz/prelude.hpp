// Mutation operators for spec-strength testing. Each returns wrong outputs
// so we can check whether a postcondition rejects them.
#include <vector>
#include <string>
#include <algorithm>
#include <type_traits>
#include <cstdio>
#include <cstdlib>
template<class T> std::vector<T> f2s_mutants(const T& x) {
  if constexpr (std::is_same_v<T,bool>) return {!x};
  else if constexpr (std::is_arithmetic_v<T>) return {T(x+1), T(x-1), T(0), T(-x)};
  else if constexpr (std::is_same_v<T,std::string>) {
    std::vector<T> m{x+"a", std::string("")};
    if (!x.empty()) m.push_back(x.substr(1));
    return m;
  } else {
    std::vector<T> m{T{}};
    if (!x.empty()) { T a=x; a.pop_back(); m.push_back(a); T b=x; b.push_back(x.front()); m.push_back(b);
                      T c=x; std::reverse(c.begin(), c.end()); m.push_back(c); }
    return m;
  }
}
static FILE* f2s_out = nullptr;
static void f2s_log(int mi, bool ok, bool differs) {
  if (!f2s_out) f2s_out = fopen(getenv("F2S_OUT"), "a");
  fprintf(f2s_out, "%d %d %d\n", mi, (int)ok, (int)differs); fflush(f2s_out);
}
