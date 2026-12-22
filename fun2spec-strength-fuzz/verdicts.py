"""My hand verdict for every spec that a fuzzed input broke. Prints the split per model."""
import json, glob, collections, csv, sys
V = {  # function: (verdict, reason)
 'truncate_number':('spec wrong','says result > 0, but 3 is a positive input with result 0'),
 'mean_absolute_deviation':('spec wrong','assumes the first and last numbers are the extremes'),
 'remove_duplicates':('spec wrong','compares an output index with an input index'),
 'sort_third':('spec wrong','breaks when values repeat'),
 'sort_even':('spec wrong','breaks when values repeat'),
 'median':('spec wrong','says the median is never negative'),
 'modp':('spec wrong','2^100 mod 16 is 0, the spec says at least 1'),
 'next_smallest':('spec wrong','breaks on repeated smallest values'),
 'count_up_to':('spec wrong','needs a second element when only one prime exists'),
 'intersection':('spec wrong','a length of 4 is above 1 but not prime'),
 'generate_integers':('spec wrong','the quantifier stops before b'),
 'can_arrange':('reference code wrong','C++ solution tests arr[i] <= i, the spec is right'),
 'parse_nested_parens':('input out of domain','unbalanced parentheses'),
 'rescale_to_unit':('input out of domain','all values equal, so the output is NaN'),
 'skjkasdkd':('input out of domain','no prime in the list'),
 'do_algebra':('input out of domain','operator list is not one shorter than operands'),
 'split_words':('unclear','input is a single space'),
}
rows, tot = [], collections.Counter()
for p in sorted(glob.glob('fuzz_*.json')):
    c = collections.Counter()
    for x in json.load(open(p)):
        if x['status'] == 'ok' and x['fuzz_broke']:
            c[V[x['fn']][0]] += 1
    tot += c
    rows.append([p[5:-5], c['spec wrong'], c['reference code wrong'], c['input out of domain'], c['unclear']])
w = csv.writer(sys.stdout); w.writerow(['model','spec_wrong','reference_wrong','input_out_of_domain','unclear'])
w.writerows(rows); w.writerow(['total', tot['spec wrong'], tot['reference code wrong'], tot['input out of domain'], tot['unclear']])
