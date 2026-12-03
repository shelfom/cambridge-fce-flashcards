"""Merge base list + card text into src/data/fce-course.json (PET course shape)."""
import json, glob, re, os
from collections import OrderedDict
SITE = os.path.expanduser("~/tb-tools-src/cambridge-fce-flashcards")
base = json.load(open("cards-base.json"))["cards"]
content = {}
for f in sorted(glob.glob("content-checkpoints/*.json")):
    for c in json.load(open(f))["cards"]: content[int(c["id"])] = c
reused = json.load(open("reused-images.json"))
STOP = {"sb", "sth", "somebody", "something", "someone", "etc", "or", "your", "one's", "sb's"}
IRREG = {"go": ["went", "gone", "goes"], "come": ["came"], "take": ["took", "taken"], "give": ["gave", "given"], "get": ["got", "gotten"],
         "make": ["made"], "run": ["ran"], "bring": ["brought"], "think": ["thought"], "catch": ["caught"], "keep": ["kept"],
         "hold": ["held"], "fall": ["fell", "fallen"], "break": ["broke", "broken"], "speak": ["spoke", "spoken"], "put": ["put"],
         "stand": ["stood"], "find": ["found"], "tell": ["told"], "sell": ["sold"], "lose": ["lost"], "pay": ["paid"], "lay": ["laid"],
         "lie": ["lay", "lain"], "see": ["saw", "seen"], "be": ["was", "were", "been", "is", "are", "am", "'m", "'re", "'s"],
         "have": ["had", "has", "'ve"], "do": ["did", "done", "does"], "draw": ["drew", "drawn"], "wear": ["wore", "worn"],
         "tear": ["tore", "torn"], "throw": ["threw", "thrown"], "grow": ["grew", "grown"], "blow": ["blew", "blown"],
         "show": ["showed", "shown"], "fight": ["fought"], "feel": ["felt"], "leave": ["left"], "mean": ["meant"], "meet": ["met"],
         "sit": ["sat"], "stick": ["stuck"], "hang": ["hung"], "dig": ["dug"], "shake": ["shook", "shaken"], "rise": ["rose", "risen"],
         "hide": ["hid", "hidden"], "bite": ["bit", "bitten"], "seek": ["sought"], "swing": ["swung"], "lead": ["led"], "feed": ["fed"],
         "bear": ["bore", "borne"], "strike": ["struck"], "deal": ["dealt"], "burn": ["burnt"], "kneel": ["knelt"], "your": ["my", "his", "her", "our", "their", "its"],
         "a": ["an", "the"], "an": ["a", "the"], "the": ["a", "an"], "sb's": ["my", "his", "her", "our", "their", "your"], "one's": ["my", "his", "her", "our", "their", "your"]}
SKIP = {"sb", "sth", "somebody", "something", "someone", "etc", "or", "doing", "that", "..."}
def tok_ok(t, o):
    t = t.lower().replace("’", "'"); o = o.lower()
    if t == o or t in IRREG.get(o, []): return True
    for k, forms in IRREG.items():
        if len(k) > 2 and o.endswith(k) and len(o) > len(k):
            pre = o[: -len(k)]
            if t.startswith(pre) and t[len(pre):] in forms + ["sank", "shrank", "shrunk"]: return True
    if o.endswith("ink") and t in (o[:-3] + "ank", o[:-3] + "unk"): return True
    stem = o[:-1] if o.endswith("e") and len(o) > 3 else o
    if len(o) >= 3 and t.startswith(stem) and len(t) - len(stem) <= 4: return True
    if o.endswith("y") and len(o) > 3 and t.startswith(o[:-1] + "i"): return True
    return False
def highlight(headword, example):
    h = re.sub(r"[()!?;:,]", " ", headword.lower())
    h = re.sub(r"\betc\.?", " ", h)
    hw = [w for w in re.split(r"[\s/]+", h) if w and w.strip(".") not in SKIP]
    hw = [w.strip(".") for w in hw if w.strip(".")]
    toks = list(re.finditer(r"[A-Za-z][A-Za-z'’-]*", example))
    best = None
    for i in range(len(toks)):
        pos, j, last, n = 0, i, None, 0
        while j < len(toks):
            hit = next((k for k in range(pos, len(hw)) if tok_ok(toks[j].group(), hw[k])), None)
            if hit is None:
                if last is not None and j - last <= 4 and n and j + 1 < len(toks): j += 1; continue  # allow a short filler (sb/sth)
                break
            pos, n = hit + 1, n + 1
            if toks[j].group().lower() not in ("a", "an", "the"): last = j
            j += 1
        if n and last is not None:
            content = sum(1 for k in range(i, last + 1) if toks[k].group().lower() not in ("a", "an", "the"))
            score = (n, -(last - i))
            if content and (best is None or score > best[0]): best = (score, toks[i].start(), toks[last].end())
    if not best: return None
    need = min(2, len([w for w in hw if w not in ("a", "an", "the")]))
    if best[0][0] < need: return None
    return example[best[1]:best[2]]

def display(head):
    """EVP lists word-order variants as 'set out sth or set sth out': show the first form only."""
    h = re.sub(r"\s+", " ", head).strip()
    if " or " in h:
        left, right = h.split(" or ", 1)
        key = lambda x: sorted(re.sub(r"[()]", "", x).split())
        if key(left) == key(right): return left.strip()
    return h

entries, missing = [], []
for c in base:
    t = content.get(c["id"])
    if not t: missing.append(c["headword"]); continue
    sense = c["senses"][t.get("sense", 0) if 0 <= t.get("sense", 0) < len(c["senses"]) else 0]
    letter = c["letter"]; folder = letter.lower()
    alt = reused.get(c["slug"], {}).get("imageAlt") or t["imageAlt"]
    entries.append({
        "id": len(entries) + 1, "letter": letter, "slug": c["slug"], "headword": display(c["headword"]), "headwordOfficial": c["headword"],
        "partOfSpeech": t["partOfSpeech"], "partOfSpeechOfficial": sense[3], "guidewordOfficial": sense[4],
        "evpId": sense[0], "topic": sense[7],
        "chineseGlosses": t["chineseGlosses"], "definition": t["definition"].rstrip(".") , "example": t["example"],
        "highlight": highlight(display(c["headword"]), t["example"]), "exampleSource": "authored",
        "spokenForm": t["spokenForm"], "imageAlt": alt,
        "ukAudio": f"/audio/uk/{folder}/{c['slug']}.mp3", "image": f"/images/{folder}/{c['slug']}.webp",
    })
for e in entries:
    if not os.path.exists(SITE + "/public" + e["image"]): e["image"] = None
OVR = json.load(open("overrides.json")) if os.path.exists("overrides.json") else {}
for e in entries:
    o = OVR.get(e["slug"])
    if o:
        if o.get("example"): e["example"] = o["example"]
        if o.get("highlight"): e["highlight"] = o["highlight"]
groups = OrderedDict()
for e in entries: groups.setdefault(e["letter"], []).append(e["id"])
topics = OrderedDict()
for e in entries:
    for name in [x.strip() for x in re.split(r",\s*(?=[a-z]+:|[a-z])", e["topic"] or "") if x.strip()]:
        topics.setdefault(name, []).append((e["id"], e["headword"]))
topic_lists = [{"id": re.sub(r"[^a-z]+", "-", k).strip("-"), "title": k[0].upper() + k[1:], "terms": [h for _, h in v], "ids": [i for i, _ in v]}
               for k, v in sorted(topics.items()) if len(v) >= 8]
course = {
    "title": "Cambridge FCE Flashcards", "edition": "English Vocabulary Profile, British English, B2",
    "sourceTitle": "English Vocabulary Profile Online (Cambridge University Press & Assessment), level B2, minus every KET and PET word",
    "totalEntries": len(entries),
    "groups": [{"id": g, "title": f"Group {g}", "count": len(ids), "firstEntryId": ids[0], "lastEntryId": ids[-1]} for g, ids in groups.items()],
    "entries": entries,
    "appendixes": {"wordSets": [], "topicLists": topic_lists, "topicAliases": {}},
}
json.dump(course, open(f"{SITE}/src/data/fce-course.json", "w"), ensure_ascii=False, indent=1)
print("entries", len(entries), "missing text", len(missing), "groups", len(groups), "topics", [(t["title"], len(t["terms"])) for t in topic_lists])
print("no highlight", sum(1 for e in entries if not e["highlight"]))
