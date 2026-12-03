import json, re, unicodedata
d = json.load(open('evp-b2-filtered.json'))
cards = []
seen_decades = False
for c in d['cards']:
    base = re.sub(r'\s+', ' ', c['base']).strip()
    if re.match(r'^\(be\) in your \w+ties$', base):
        if seen_decades: continue
        seen_decades = True
        base = '(be) in your twenties/thirties, etc.'
    cards.append({'headword': base, 'senses': c['senses']})
def sortkey(h):
    k = re.sub(r'\([^)]*\)\s*', '', h.lower()).strip()
    k = unicodedata.normalize('NFKD', k)
    k = re.sub(r"[^a-z0-9 ]", '', k).strip()
    return k
for c in cards: c['sort'] = sortkey(c['headword'])
cards.sort(key=lambda c: (c['sort'], c['headword']))
slugs = set()
for i, c in enumerate(cards, 1):
    c['id'] = i
    c['letter'] = c['sort'][0].upper()
    if c['letter'] in 'XYZ': c['letter'] = 'XYZ'
    s = re.sub(r'\b(sb|sth)\b', '', c['headword'].lower())
    s = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', s)).strip('-')[:48].strip('-')
    base = s; n = 2
    while s in slugs: s = f'{base}-{n}'; n += 1
    slugs.add(s); c['slug'] = s
    del c['sort']
json.dump({'cards': cards}, open('cards-base.json', 'w'), ensure_ascii=False, indent=0)
from collections import Counter
print(len(cards), sorted(Counter(c['letter'] for c in cards).items()))
print([c['headword'] for c in cards[:12]])
