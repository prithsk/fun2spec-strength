"""Specs often name the function's own variable (`count >= 0`) and not res_tmp.
Fun2spec runs them inside the function, so both names mean the output. These
helpers make the wrong answers visible under that name too."""
import re

WORD = r'[A-Za-z_]\w*'

def plain(expr):
    return bool(re.fullmatch(WORD, expr)) and expr not in ('true', 'false')

def point_at(expr, post):
    """For one `return expr;`: (code that renames, postcondition for the wrong answers)."""
    if 'res_tmp' in post:            # here the variable is the code's own correct value
        return '', post
    if plain(expr):
        return f'auto& {expr} = res_tmp;', post
    if re.fullmatch(WORD + r'\[[^\[\]]*\]', expr):       # return ff[n];
        return '', re.sub(r'(?<![\w.])' + re.escape(expr), 'res_tmp', post)
    return '', post

def cannot_test(fn_src, post, params):
    """True if the spec only names a piece of the output, like n1 in `return {n2,n1};`."""
    if 'res_tmp' in post:
        return False
    rets = [r.strip() for r in re.findall(r'\breturn\b(.*?);', re.sub(r'(?s)/\*.*?\*/|//[^\n]*', '', fn_src))]
    words = set(re.findall(WORD, post)) - {'true', 'false'} - set(params)
    if any(plain(r) and r in words for r in rets) or any(point_at(r, post)[1] != post for r in rets):
        return False
    return any(words & set(re.findall(WORD, r)) for r in rets)

def own_name(fn_src):
    """The variable every return uses, if there is exactly one."""
    rets = {r.strip() for r in re.findall(r'\breturn\b(.*?);', re.sub(r'(?s)/\*.*?\*/|//[^\n]*', '', fn_src))}
    return rets.pop() if len(rets) == 1 and plain(min(rets)) else None
