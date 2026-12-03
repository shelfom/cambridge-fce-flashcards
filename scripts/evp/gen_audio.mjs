// British female (Sonia) recordings for every card, trimmed and loudness-matched. Resumable.
import { access, copyFile, mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawn } from "node:child_process";
const [, , coursePath, publicRoot] = process.argv;
const data = JSON.parse(await readFile(coursePath, "utf8"));
const temp = await mkdtemp(join(tmpdir(), "fce-audio-"));
const VOICE = "en-GB-SoniaNeural";
function run(cmd, args) {
  return new Promise((resolve, reject) => {
    const c = spawn(cmd, args, { stdio: ["ignore", "pipe", "pipe"] });
    let out = "", err = "";
    c.stdout.on("data", (d) => (out += d)); c.stderr.on("data", (d) => (err += d));
    c.on("error", reject);
    c.on("close", (code) => (code === 0 ? resolve({ out, err }) : reject(new Error(`${cmd} ${code}\n${err}`))));
  });
}
const jobs = [];
for (const e of data.entries) {
  const target = join(publicRoot, e.ukAudio.replace(/^\//, ""));
  try { await access(target); continue; } catch {}
  jobs.push({ e, target });
}
let done = 0;
async function make({ e, target }) {
  const raw = join(temp, `${e.id}-raw.mp3`), ready = join(temp, `${e.id}.mp3`);
  const spoken = (e.spokenForm || e.headword).replace(/\bsb\b/gi, "somebody").replace(/\bsth\b/gi, "something").trim();
  for (let a = 0; a < 4; a++) {
    try { await run("uvx", ["--from", "edge-tts", "edge-tts", "--voice", VOICE, "--rate=-4%", "--pitch=+2Hz", "--text", `${spoken}.`, "--write-media", raw]); break; }
    catch (err) { if (a === 3) throw err; await new Promise((r) => setTimeout(r, 3000 * (a + 1))); }
  }
  const trim = "silenceremove=start_periods=1:start_duration=0.02:start_silence=0.10:start_threshold=-52dB,areverse,silenceremove=start_periods=1:start_duration=0.03:start_silence=0.18:start_threshold=-52dB,areverse";
  const first = await run("ffmpeg", ["-hide_banner", "-nostats", "-i", raw, "-af", `${trim},loudnorm=I=-12:TP=-1.5:LRA=5:print_format=json`, "-f", "null", "-"]);
  const m = JSON.parse(first.err.match(/\{\s*"input_i"[\s\S]*?\}/)[0]);
  const ln = `loudnorm=I=-12:TP=-1.5:LRA=5:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true`;
  await run("ffmpeg", ["-y", "-loglevel", "error", "-i", raw, "-af", `${trim},${ln}`, "-ac", "1", "-ar", "44100", "-b:a", "96k", ready]);
  await mkdir(join(target, ".."), { recursive: true });
  await copyFile(ready, target);
  done++;
  if (done % 50 === 0) console.log(`audio ${done}/${jobs.length}`);
}
const queue = [...jobs];
const failures = [];
await Promise.all(Array.from({ length: 6 }, async () => { while (queue.length) { const j = queue.shift(); try { await make(j); } catch (err) { failures.push(`${j.e.slug}: ${err.message.slice(0, 200)}`); } } }));
await rm(temp, { recursive: true, force: true });
console.log(`audio done ${done}/${jobs.length}; failures ${failures.length}`);
if (failures.length) console.log(failures.join("\n"));
