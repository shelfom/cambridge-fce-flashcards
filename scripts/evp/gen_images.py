"""Storybook clue pictures for every FCE card with Seedream 4.0 on Ark. Resumable; 4 scenes per call."""
import base64, glob, io, json, os, re, subprocess, sys, time, urllib.request, concurrent.futures as cf
from PIL import Image
KEY = subprocess.run(["security","find-generic-password","-s","shelfom.api.volcengine-ark","-w"],capture_output=True,text=True).stdout.strip()
MODEL = "doubao-seedream-4-0-20260415"
SITE = os.path.expanduser("~/tb-tools-src/cambridge-fce-flashcards/public")
# Style references: rotate through the storybook clues of the earlier FCE course so no single room gets copied.
import random
REUSED = json.load(open("reused-images.json"))
REF_POOL = []
for c in json.load(open("cards-base.json"))["cards"]:
    if c["slug"] in REUSED:
        REF_POOL.append(f"{SITE}/images/{c['letter'].lower()}/{c['slug']}.webp")
_ref_cache = {}
def ref(p):
    if p not in _ref_cache:
        im = Image.open(p).convert('RGB'); b = io.BytesIO(); im.save(b, 'JPEG', quality=85)
        _ref_cache[p] = 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
    return _ref_cache[p]
def refs_for(batch):
    rnd = random.Random(batch[0]["slug"])
    return [ref(p) for p in rnd.sample(REF_POOL, 2)]
base = {c["id"]: c for c in json.load(open("cards-base.json"))["cards"]}
content = {}
for f in sorted(glob.glob("content-checkpoints/*.json")):
    for c in json.load(open(f))["cards"]: content[int(c["id"])] = c
def target(c): return f"{SITE}/images/{c['letter'].lower()}/{c['slug']}.webp"
jobs = []
for i, c in base.items():
    if i not in content: continue
    if os.path.exists(target(c)): continue
    jobs.append(dict(c, **{k: content[i][k] for k in ("definition", "example", "imageAlt")}))
only = sys.argv[1:]
if only: jobs = [j for j in jobs if j["slug"] in only]
def prompt(batch):
    clean = lambda h: re.sub(r"\b(sb|sth)\b", "", h).strip()
    if os.environ.get("NO_HEADWORD"):
        scenes = "\n".join("%d. Meaning to show: %s. Visible scene: %s" % (n + 1, c["definition"], c["imageAlt"]) for n, c in enumerate(batch))
    else:
        scenes = "\n".join("%d. Vocabulary idea: %s (%s). Visible scene: %s" % (n + 1, clean(c["headword"]), c["definition"], c["imageAlt"]) for n, c in enumerate(batch))
    return f"""Create exactly {len(batch)} separate new 16:10 landscape vocabulary clue illustrations for teenagers, one output per numbered scene, in order. Each output is one full-bleed continuous scene, never a panel, collage, book page or frame. Make the meaning readable at small size through a concrete action, object or relationship.

SCENES:
{scenes}

The supplied images are binding references for painting style only. Never reuse their rooms, furniture, windows, characters or composition: invent a fresh setting that suits each idea (for example a kitchen, classroom, market, garden, forest, riverbank, seaside, mountain path, workshop, library, train, street or meadow), and vary the time of day.
Style: rich dark-whimsical European picture-book painting; original softly modelled rounded, pear-shaped or animal-like fictional creatures; tiny expressive eyes; delicate pencil and charcoal contours; matte gouache and oil-like surfaces; aged-paper grain; gentle odd humour; warm, lovely and collectable, never an icon or diagram.
Composition: one medium-wide scene, one unmistakable focal meaning, clear foreground, middle ground and background, generous margins, all important subjects fully visible, perfectly level.
Light and palette: dim tender window, lamp or dusk light; dusty olive and blue-green, soot charcoal, parchment cream, tobacco brown, muted rust, faded rose and dull gold; low saturation, soft deep shadows, cosy.
Constraints: absolutely no readable text, words, letters or numbers anywhere, never on walls, boards, signs, paper or sky; any paper, sign, screen or book must be blank. No flags, logos, watermark, border, split panels, photorealism, flat vector icons, emoji or glossy 3D. No violence, blood, weapons, smoking, alcohol, romance, politics or religion."""
def finish(raw, path):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size; ix, iy = round(w * .03), round(h * .03)
    im = im.crop((ix, iy, w - ix, h - iy))
    tw, th = 640, 400
    s = max(tw / im.width, th / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - tw) // 2, (im.height - th) // 2
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.crop((l, t, l + tw, t + th)).save(path, "WEBP", quality=82, method=5)
def call(batch):
    body = {"model": MODEL, "prompt": prompt(batch), "image": refs_for(batch), "size": "1600x1000", "watermark": False, "response_format": "b64_json"}
    if len(batch) > 1: body.update({"sequential_image_generation": "auto", "sequential_image_generation_options": {"max_images": len(batch)}})
    else: body["sequential_image_generation"] = "disabled"
    req = urllib.request.Request("https://ark.cn-beijing.volces.com/api/v3/images/generations", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "authorization": "Bearer " + KEY})
    d = json.load(urllib.request.urlopen(req, timeout=600))
    return [base64.b64decode(x["b64_json"]) for x in d["data"] if x.get("b64_json")]
def run(batch):
    err = None
    for attempt in range(3):
        try:
            imgs = call(batch)
            if len(imgs) != len(batch):
                if len(batch) > 1 and attempt >= 1:  # fall back to one scene per call
                    return sum((run([c]) for c in batch), [])
                raise RuntimeError(f"got {len(imgs)} of {len(batch)}")
            for c, raw in zip(batch, imgs): finish(raw, target(c))
            return []
        except Exception as e:
            err = e; time.sleep(6 * (attempt + 1))
    return [f"{c['slug']}: {err}" for c in batch]
B = int(os.environ.get("IMG_BATCH", 4)); batches = [jobs[i:i+B] for i in range(0, len(jobs), B)]
print("images to make", len(jobs), "calls", len(batches), flush=True)
fails, done = [], 0
with cf.ThreadPoolExecutor(int(os.environ.get("IMG_CONC", 6))) as ex:
    for r, b in zip(ex.map(run, batches), batches):
        fails += r; done += len(b)
        if done % 50 < B: print(f"{done}/{len(jobs)} fails {len(fails)}", flush=True)
print("done", done, "fails", len(fails)); print("\n".join(fails))
