"""Build the FCE (EVP B2) word list minus KET and PET words."""
import json, re, sys
from collections import OrderedDict, Counter
SRC = '/Users/shelfom/tb-tools-src'
evp = json.load(open(sys.argv[1]))
# row: id, base, hw, pos, guideword, definition, example, topic, pron, cefr

def norm(s):
    s = s.lower().replace('’', "'").replace('‘', "'")
    s = re.sub(r'\s+', ' ', s).strip(' .')
    return s

def forms(head):
    """All surface forms a list headword stands for."""
    h = norm(head)
    out = set()
    h2 = re.sub(r'\((?:adj|adv|n|v|prep|pron|det|conj|exclam|phr v|n & v|[A-Z ]+)\)', '', h)
    for base in {h, h2, re.sub(r'\([^)]*\)', '', h2), h2.replace('(', '').replace(')', '')}:
        for part in re.split(r'\s*/\s*', base):
            p = re.sub(r'\b(sb|sth|someone|something|somebody)\b', '', part)
            p = re.sub(r'\s+', ' ', p).strip(" ,.;")
            if p: out.add(p)
    return out

exclude = set()
for course in ['cambridge-ket-flashcards/src/data/ket-course.json', 'cambridge-pet-flashcards/src/data/pet-course.json']:
    d = json.load(open(f'{SRC}/{course}'))
    for e in d['entries']:
        exclude |= forms(e['headword'])
    for t in d['appendixes']['topicLists']:
        for term in t['terms']:
            exclude |= forms(term)
    for k, v in (d['appendixes'].get('topicAliases') or {}).items():
        for term in [k, *v]: exclude |= forms(term)
# Appendix word sets (numbers, days, months, countries...) are KET/PET too.
extra = """one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion first second third fourth fifth sixth seventh eighth ninth tenth
monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december spring summer autumn winter""".split()
exclude |= set(extra)

import itertools
def evp_forms(base):
    """Phrase-aware: a slash offers alternatives for one word, not a split of the whole phrase."""
    h = norm(base)
    h = re.sub(r',?\s*etc\.?', '', h)
    h = re.sub(r'\b(sb|sth|someone|something|somebody|sb\'s|your|one\'s)\b', ' ', h)
    variants = {re.sub(r'\([^)]*\)', ' ', h), h.replace('(', ' ').replace(')', ' ')}
    out = set()
    for v in variants:
        toks = v.split()
        alts = [t.split('/') for t in toks]
        for combo in itertools.product(*alts):
            f = re.sub(r'\s+', ' ', ' '.join(combo)).strip(" ,.;")
            if f:
                out.add(f)
                out.add(re.sub(r'^(a|an|the) (?=[a-z-]+$)', '', f))
    return out

kept, dropped = [], []
for r in evp:
    rid, base, hw, pos, gw, defin, ex, topic, pron, cefr = r
    if cefr != 'B2':
        continue
    fs = evp_forms(base)
    if fs & exclude:
        dropped.append(r)
    else:
        kept.append(r)

# One card per base word: group senses
cards = OrderedDict()
for r in kept:
    key = norm(r[1])
    cards.setdefault(key, []).append(r)
print('B2 senses', sum(1 for r in evp if r[9]=='B2'), 'kept senses', len(kept), 'dropped senses', len(dropped), 'cards', len(cards))
json.dump({'cards': [{'base': v[0][1], 'senses': v} for v in cards.values()], 'dropped': dropped}, open('evp-b2-filtered.json', 'w'), ensure_ascii=False, indent=0)
c = Counter(norm(k)[0] for k in cards); print(sorted(c.items()))
