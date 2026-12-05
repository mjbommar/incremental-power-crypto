"""Build the narrated reading of the paper on bc-modules.

Run with the bc-modules environment and the provider keys loaded:

    set -a; . ~/.config/bc/research-providers.env; set +a
    PY=~/projects/bc/bc-modules/.venv/bin/python
    $PY narration/build.py --stage check      # free
    $PY narration/build.py --stage speech     # paid on a cache miss
    $PY narration/build.py --stage assemble   # one transcription per new clip

Stages:

- `pin`: record the hashes of the paper sources this script was reviewed against.
- `check`: refuse a script whose sources changed, or whose lines are too short or long.
- `speech`: `bc_gen.narrate` draws every line on Gemini 3.8 TTS, verifies it (ASR
  round trip plus an uncorrected listener), and evens pace across the programme.
- `assemble`: trims and levels each clip, times every word, places the clips with
  pauses, and masters the podcast MP3 with captions and chapters.

Everything lands under `narration/output/`, which is ignored. `--only s05 s12`
regenerates named lines after a script edit; a cache hit costs nothing.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "narration"
OUT = HERE / "output"
SCRIPT = HERE / "script.yaml"
LEAD, TAIL = 0.8, 1.2
GAP, CHAPTER_GAP = 0.6, 1.3
MIN_WORDS, MAX_WORDS = 30, 250


def digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load() -> dict:
    spec = yaml.safe_load(SCRIPT.read_text())
    for i, seg in enumerate(spec["segments"]):
        seg["id"] = f"s{i + 1:02d}"
        seg["say"] = " ".join(seg["say"].split())
        seg["direction"] = " ".join((seg.get("direction") or "").split()) or None
    return spec


def pin() -> None:
    """Write the current source hashes into script.yaml, keeping its comments."""
    text = SCRIPT.read_text()
    spec = yaml.safe_load(text)
    for name in spec["source_sha256"]:
        old = spec["source_sha256"][name]
        line = f"  {name}: '{old}'" if not old else f"  {name}: {old}"
        if text.count(line) != 1:
            raise SystemExit(f"cannot find the hash line for {name}")
        text = text.replace(line, f"  {name}: {digest(ROOT / name)}")
    SCRIPT.write_text(text)
    print("Pinned", len(spec["source_sha256"]), "sources")


def check(spec: dict) -> None:
    stale = [n for n, h in spec["source_sha256"].items() if digest(ROOT / n) != h]
    if stale:
        raise SystemExit(
            "paper sources changed since the script was reviewed: "
            + ", ".join(stale)
            + "\nreview narration/script.yaml against them, then run --stage pin"
        )
    for seg in spec["segments"]:
        n = len(seg["say"].split())
        if not MIN_WORDS <= n <= MAX_WORDS:
            raise SystemExit(f"{seg['id']}: {n} words; keep lines to {MIN_WORDS}-{MAX_WORDS}")
    words = sum(len(s["say"].split()) for s in spec["segments"])
    print(f"{len(spec['segments'])} lines, {words} words, "
          f"about {words / spec['voice']['wpm']:.0f} minutes")


def request_for(spec: dict, seg: dict):
    from bc_gen import SpeechRequest

    voice = spec["voice"]
    style = " ".join(voice["style"].split())
    if seg["direction"]:
        style = f"{style} For this line: {seg['direction']}"
    return SpeechRequest(text=seg["say"], voice=voice["voice"], instructions=style, format="wav")


def clip_path(seg: dict) -> Path:
    return OUT / "clips" / f"{seg['id']}.wav"


# --- speech -------------------------------------------------------------------


async def speech(spec: dict, only: set[str] | None, gate: str) -> None:
    from bc_gen import (
        AllOf,
        GeminiListen,
        GenCache,
        ListenVerifier,
        OpenAITranscribe,
        SpeechVerifier,
        narrate,
    )
    from bc_video.speech import GeminiStyledSpeech

    chosen = [s for s in spec["segments"] if not only or s["id"] in only]
    requests = [request_for(spec, s) for s in chosen]
    store = GenCache(OUT / "cache")
    backend = GeminiStyledSpeech(spec["voice"]["model"])
    listener = GeminiListen()
    # The listener (an audio model writing what it hears, uncorrected) refuses some
    # lines of a cryptography paper as unsafe and abbreviates units on its own, so a
    # line it cannot judge may be drawn again under the ASR round trip alone. Each
    # line's record names the gate it passed.
    asr = SpeechVerifier(OpenAITranscribe())
    verifier = asr if gate == "asr" else AllOf(
        asr, ListenVerifier(listener, passes=2, tolerate=1))
    record = OUT / "generation-speech.json"
    before = json.loads(record.read_text())["segments"] if record.exists() else []
    gates = {r["key"]: r.get("gate", "asr+listen") for r in before}
    try:
        run = await narrate(
            backend, requests, cache=store, verifier=verifier,
            takes=2, rerolls=3, concurrency=6, stage="narrate:paper",
        )
    finally:
        await backend.aclose()
        await listener.aclose()
    rows = []
    for line in run.lines:
        seg = chosen[line.index]
        target = clip_path(seg)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(line.result.path, target)
        receipts = OUT / "receipts"
        receipts.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(store.receipt_path(line.result.key), receipts / f"speech-{seg['id']}.json")
        rows.append({
            "id": seg["id"], "key": line.result.key, "sha256": digest(target),
            "say": seg["say"], "direction": seg["direction"],
            "gate": gates.get(line.result.key, gate),
            "cached": line.result.cached, "take": line.take,
            "takes_tried": line.takes_tried, "within_prosody": line.within,
            "pace": line.deviation.pace,
        })
    failed = {chosen[i]["id"]: reason for i, reason in run.failures.items()}
    previous = before if only else []
    done = {r["id"] for r in rows}
    merged = sorted([r for r in previous if r["id"] not in done] + rows, key=lambda r: r["id"])
    summary = {
        "model": spec["voice"]["model"], "voice": spec["voice"]["voice"],
        "segments": merged, "failures": failed, "stopped_by": run.stopped_by,
        "retaken": [chosen[x.index]["id"] for x in run.retaken],
        "outside_tolerance": [chosen[x.index]["id"] for x in run.outside],
        "cost_usd": run.cost_usd,
    }
    record.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in (
        "failures", "retaken", "outside_tolerance", "stopped_by", "cost_usd")}, indent=2))
    if failed or run.stopped_by:
        raise SystemExit(f"narration incomplete: {sorted(failed)} {run.stopped_by or ''}")


# --- assemble -----------------------------------------------------------------


def _fill(aligned: list, seconds: float) -> list[tuple[float, float]]:
    """A word the recogniser dropped takes the gap between its neighbours."""
    out = list(aligned)
    n, i = len(out), 0
    while i < n:
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < n and out[j] is None:
            j += 1
        lo = out[i - 1][1] if i > 0 else 0.0
        hi = out[j][0] if j < n else seconds
        step = max(hi - lo, 0.01) / (j - i)
        for k in range(i, j):
            out[k] = (lo + (k - i) * step, lo + (k - i + 1) * step)
        i = j
    return out


async def _prepare_one(seg: dict, record: dict, sem) -> dict:
    from bc_audio import ffmpeg as ff
    from bc_audio.master import Profile, master
    from bc_content.align import align_words_to_times
    from bc_gen import OpenAITranscribe

    clip = Profile(
        name="paper-reading-clip", integrated_lufs=-18, true_peak_dbtp=-3,
        loudness_range_lu=9, channels=1, sample_rate_hz=48000,
        highpass_hz=65, lowpass_hz=11000, loudness_tolerance_lu=2.0,
    )
    async with sem:
        source = clip_path(seg)
        if (record.get("sha256") != digest(source) or record.get("say") != seg["say"]
                or record.get("direction") != seg["direction"]):
            raise SystemExit(f"{seg['id']}: script differs from the verified clip; rerun speech")
        work = OUT / "prepared"
        work.mkdir(parents=True, exist_ok=True)
        key = digest(source)[:16]
        ready = work / f"{seg['id']}-{key}.wav"
        if not ready.exists():
            trimmed = work / f"{seg['id']}-{key}-trim.wav"
            graph = ff.FilterGraph().then(ff.Filter(name="silenceremove", args={
                "start_periods": 1, "start_threshold": "-45dB", "stop_periods": -1,
                "stop_duration": 0.9, "stop_threshold": "-40dB", "stop_silence": 0.6,
            }))
            ff.apply(source, trimmed, graph, rate=48000, channels=1)
            master(trimmed, ready, clip)
            trimmed.unlink()
        seconds = ff.probe(ready).seconds
        saved = work / f"{seg['id']}-{key}-words.json"
        if not saved.exists():
            ear = OpenAITranscribe("whisper-1")
            try:
                heard = await ear.transcribe(ready, words=True)
            finally:
                await ear.aclose()
            raw = seg["say"].split()
            aligned = align_words_to_times(raw, heard.word_tuples(), duration=seconds)
            filled = _fill(aligned, seconds)
            saved.write_text(json.dumps({
                "words": [{"word": w, "start": a, "end": b}
                          for w, (a, b) in zip(raw, filled, strict=True)],
                "unaligned": sum(p is None for p in aligned),
            }, indent=2) + "\n")
        return {"path": ready, "seconds": seconds, **json.loads(saved.read_text())}


def assemble(spec: dict) -> None:
    from bc_audio import ffmpeg as ff
    from bc_audio.master import APPLE_PODCAST, master
    from bc_audio.placement import AudioEvent, mix
    from bc_motion import captions
    from bc_motion.events import TimedWord, caption_cues

    records = {r["id"]: r for r in json.loads(
        (OUT / "generation-speech.json").read_text())["segments"]}
    segments = spec["segments"]
    missing = [s["id"] for s in segments if s["id"] not in records]
    if missing:
        raise SystemExit(f"no verified speech for {missing}; run --stage speech")

    async def run():
        sem = asyncio.Semaphore(6)
        return await asyncio.gather(*(_prepare_one(s, records[s["id"]], sem) for s in segments))

    rows = asyncio.run(run())
    at, events, cues, chapters = LEAD, [], [], []
    for i, (seg, row) in enumerate(zip(segments, rows, strict=True)):
        if i > 0:
            at += CHAPTER_GAP if seg.get("chapter") else GAP
        if seg.get("chapter"):
            chapters.append({"title": seg["chapter"], "start": 0.0 if i == 0 else round(at - 0.3, 2)})
        events.append(AudioEvent(path=row["path"], at=at))
        words = [TimedWord(word=w["word"], start=w["start"], end=w["end"]) for w in row["words"]]
        cues.extend(caption_cues(words, offset=at))
        at += row["seconds"]
    total = at + TAIL
    slug = spec["slug"]
    source = mix(events, total, OUT / "mix.wav")
    mono = OUT / "podcast-source.wav"
    ff.encode(ff.decode(source, rate=44100, channels=1), 44100, mono, ff.Codec(name="pcm"))
    # MP3 encoding overshoots the limiter by a varying amount, so the loudnorm peak
    # target steps down until the encoded file itself is under the -1 dBTP ceiling.
    from bc_audio.master import MasteringError

    for peak in (-2.0, -2.5, -3.0, -3.5):
        profile = APPLE_PODCAST.model_copy(update={"true_peak_dbtp": peak, "bitrate": "96k"})
        try:
            result = master(mono, OUT / f"{slug}.mp3", profile)
            break
        except MasteringError as exc:
            print(f"peak target {peak} dBTP: {exc}")
    else:
        raise SystemExit("the podcast master missed its contract at every peak target")
    (OUT / "podcast-check.json").write_text(result.model_dump_json(indent=2) + "\n")
    (OUT / f"{slug}.vtt").write_text(captions.render_vtt(cues, title=spec["title"]))
    lines = [f"{int(c['start'] // 60):02d}:{int(c['start'] % 60):02d} {c['title']}" for c in chapters]
    (OUT / "chapters.txt").write_text("\n".join(lines) + "\n")
    (OUT / "timeline.json").write_text(json.dumps({
        "seconds": total, "chapters": chapters,
        "unaligned_words": sum(r["unaligned"] for r in rows),
    }, indent=2) + "\n")
    for scratch in (OUT / "mix.wav", mono):
        scratch.unlink(missing_ok=True)
    print(f"{OUT / f'{slug}.mp3'}: {total / 60:.1f} min, "
          f"{sum(r['unaligned'] for r in rows)} caption words filled")
    print(result)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", required=True, choices=["pin", "check", "speech", "assemble"])
    ap.add_argument("--only", nargs="*", help="line ids to regenerate, such as s05 s12")
    ap.add_argument("--gate", default="asr+listen", choices=["asr+listen", "asr"],
                    help="speech verification; cached lines keep the gate they passed")
    args = ap.parse_args()
    if args.stage == "pin":
        return pin()
    spec = load()
    check(spec)
    if args.stage == "speech":
        asyncio.run(speech(spec, set(args.only) if args.only else None, args.gate))
    elif args.stage == "assemble":
        assemble(spec)


if __name__ == "__main__":
    main()
