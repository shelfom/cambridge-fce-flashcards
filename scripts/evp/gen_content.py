"""Write learner-facing card text for each FCE card with DeepSeek. Resumable."""
import json, os, re, subprocess, sys, time, urllib.request, concurrent.futures as cf
KEY = subprocess.run(["security","find-generic-password","-s","shelfom.api.deepseek","-w"],capture_output=True,text=True).stdout.strip()
MODEL = os.environ.get("DS_MODEL", "deepseek-flash")
src = json.load(open("cards-base.json"))
OUT = "content-checkpoints"; os.makedirs(OUT, exist_ok=True)
RULES = """You write vocabulary flashcards for Chinese teenagers (age 12-17) preparing for Cambridge B2 First (FCE). Return strict JSON only: {"cards":[...]} with one object per input card, same order.

Each input card has id, headword, and one or more official English Vocabulary Profile B2 senses (pos, guideword, definition). Use the FIRST sense unless another listed sense is clearly more common for teenagers; record the sense you used in "sense" (0-based index).

For each card return exactly these fields:
- id: unchanged.
- sense: index of the sense used.
- partOfSpeech: noun, verb, adjective, adverb, phrasal verb, phrase, idiom, preposition, conjunction, determiner, pronoun or exclamation.
- chineseGlosses: one or two natural Simplified Chinese equivalents for THAT sense, each 1-6 Chinese characters, everyday words a Chinese teenager uses. No pinyin, no English, no brackets.
- definition: your own plain-English explanation in 4-12 words, simpler than the official one, never circular (do not use the headword or its root), no grammar jargon. Do NOT copy the official wording.
- example: one natural sentence of 6-14 words that a teenager would actually say or read, using the headword (or a natural inflected form; fill sb/sth) in exactly that sense. Concrete, warm, school/family/sport/travel/friends contexts. No names of real people or brands.
- spokenForm: the single natural British form to read aloud: expand sb to somebody, sth to something; pick one variant instead of slashes, brackets or "or".
- imageAlt: one concrete 12-28 word picture scene that makes the meaning obvious with rounded fictional storybook creatures doing something in a safe setting. Describe action, objects and relationships. No written text, signs, labels, screens with words, clocks, flags, maps, violence, blood, weapons, romance, smoking, alcohol, politics or religion. For abstract words, show a clear situation that shows the idea.
"""
def call(batch, extra=""):
    payload = [{"id": c["id"], "headword": c["headword"], "senses": [{"pos": s[3], "guideword": s[4], "definition": s[5]} for s in c["senses"][:4]]} for c in batch]
    body = {"model": MODEL, "temperature": 0.3, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": extra + json.dumps(payload, ensure_ascii=False)}]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "authorization": "Bearer " + KEY})
    d = json.load(urllib.request.urlopen(req, timeout=300))
    return json.loads(d["choices"][0]["message"]["content"])["cards"]

def check(card, orig):
    p = []
    g = card.get("chineseGlosses") or []
    if not (1 <= len(g) <= 2): p.append("gloss count")
    for x in g:
        n = len(re.findall(r"[㐀-鿿]", x))
        if not n or n > 6 or re.search(r"[A-Za-z()（）]", x): p.append(f"bad gloss {x}")
    dw = len(re.findall(r"[A-Za-z']+", card.get("definition", "")))
    ew = len(re.findall(r"[A-Za-z']+", card.get("example", "")))
    if not 3 <= dw <= 14: p.append(f"definition {dw} words")
    if not 5 <= ew <= 16: p.append(f"example {ew} words")
    if re.search(r"\b(sb|sth)\b|[/()\[\]]", card.get("spokenForm", "")): p.append("spokenForm")
    if not card.get("imageAlt") or not card.get("partOfSpeech"): p.append("missing")
    if not isinstance(card.get("sense"), int) or not 0 <= card["sense"] < len(orig["senses"]): card["sense"] = 0
    return p

def run(i, batch):
    path = f"{OUT}/b{i:03d}.json"
    if os.path.exists(path): return i, "cached"
    extra = ""
    for attempt in range(4):
        try:
            res = call(batch, extra)
            byid = {int(c["id"]): c for c in res}
            probs = []
            for o in batch:
                c = byid.get(o["id"])
                if not c: probs.append(f'{o["id"]} missing'); continue
                for q in check(c, o): probs.append(f'{o["id"]} {o["headword"]}: {q}')
            if not probs or attempt == 3:
                out = [dict(byid[o["id"]], id=o["id"]) for o in batch if o["id"] in byid]
                json.dump({"cards": out, "problems": probs}, open(path, "w"), ensure_ascii=False, indent=1)
                return i, f"ok ({len(probs)} problems)"
            extra = "Fix these problems from your last attempt:\n" + "\n".join(probs) + "\n\n"
        except Exception as e:
            extra = ""; time.sleep(5 * (attempt + 1)); err = e
    return i, f"failed {err}"

cards = src["cards"]
batches = [cards[i:i+20] for i in range(0, len(cards), 20)]
with cf.ThreadPoolExecutor(8) as ex:
    for i, status in ex.map(lambda a: run(*a), enumerate(batches)):
        print(i, status, flush=True)
