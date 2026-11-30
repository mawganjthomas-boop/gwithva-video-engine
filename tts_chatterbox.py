"""Expressive voiceover with Chatterbox (Resemble AI, MIT licence, free, runs on the GitHub runner's CPU).
Runs in its own Python environment (/opt/cb, see the workflow) because its pinned libraries clash with Kokoro.

Why: Kokoro reads lines flatly. Chatterbox has an emotion dial ("exaggeration") and copies the accent and tone
of a short reference clip, so we feed it a clip of our British Kokoro voice and get the same English voice, with feeling.
This copies what ElevenLabs does to get emotion (Nov 2026 research):
  - an emotion per line (their audio tags like [excited] / [reassuring]) -> our "emotion" presets below
  - a stability slider (lower = more expressive) -> exaggeration up + cfg_weight down
  - non-speech sounds written in brackets: [sigh] [laugh] [chuckle] [gasp] -> the Chatterbox Turbo model reads these
  - punctuation and short sentences drive the pacing (the writer prompt asks for this)
  - generate again and keep a good take when a line comes out wrong -> length check + one retry below

Usage: /opt/cb/bin/python tts_chatterbox.py jobs.json
jobs.json: [{"text", "ref", "out", "exaggeration", "cfg", "speed", "turbo"}]. Writes each "out" as 24 kHz mono wav.
Prints one JSON line per job: {"out", "ok", "dur", "why"}."""
import json, re, sys

import numpy as np
import torch
import soundfile as sf

TAGS = re.compile(r'\[(sigh|sighs|laugh|laughs|chuckle|chuckles|gasp|gasps|cough|clears throat|breath|breathes|groan|hmm)\]', re.I)
torch.set_num_threads(max(1, torch.get_num_threads()))
_M = {}


def model(turbo):
    k = 'turbo' if turbo else 'std'
    if k not in _M:
        if turbo:
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            _M[k] = ChatterboxTurboTTS.from_pretrained(device='cpu')
        else:
            from chatterbox.tts import ChatterboxTTS
            _M[k] = ChatterboxTTS.from_pretrained(device='cpu')
    return _M[k]


def trim(x, sr, thr=.012):
    """Cut silence at both ends (keeps 60 ms either side so words aren't clipped)."""
    a = np.abs(x); idx = np.where(a > thr * max(1e-6, a.max()))[0]
    if not len(idx): return x
    pad = int(.06 * sr); return x[max(0, idx[0] - pad): idx[-1] + pad]


def expected(text):
    words = len(re.findall(r"[A-Za-z0-9']+", TAGS.sub('', text)))
    return max(.6, words / 2.6 + .25 * len(re.findall(r'[.,?…]|\.\.\.', text)))


def one(j):
    text = j['text']
    turbo = bool(j.get('turbo')) and bool(TAGS.search(text))
    if not turbo: text = TAGS.sub('', text)
    text = re.sub(r'\s+', ' ', text).strip()
    ex, cfg = float(j.get('exaggeration', .5)), float(j.get('cfg', .5))
    want = expected(j['text'])
    last = None
    for attempt in range(2):
        m = model(turbo)
        try:
            if turbo:
                torch.manual_seed(1234 + attempt)
                wav = m.generate(text, audio_prompt_path=j['ref'])
            else:
                torch.manual_seed(1234 + attempt)
                wav = m.generate(text, audio_prompt_path=j['ref'], exaggeration=ex, cfg_weight=cfg)
        except Exception as e:
            last = f'error: {e}'; turbo = False; text = TAGS.sub('', text); continue
        x = trim(wav.squeeze(0).numpy().astype(np.float32), m.sr)
        sp = float(j.get('speed') or 1.0)
        if abs(sp - 1) > .02:
            import librosa
            x = librosa.effects.time_stretch(x, rate=sp).astype(np.float32)
        dur = len(x) / m.sr
        # a take that is far too long (rambling / repeating) or far too short (words dropped) is redone once, calmer
        if .45 * want - .3 <= dur <= 2.0 * want + 1.0:
            sf.write(j['out'], x, m.sr); return {'out': j['out'], 'ok': True, 'dur': round(dur, 2), 'turbo': turbo, 'attempt': attempt + 1}
        last = f'bad length {dur:.1f}s (expected about {want:.1f}s)'
        ex, cfg = max(.35, ex - .2), .5
    return {'out': j['out'], 'ok': False, 'why': last}


if __name__ == '__main__':
    jobs = json.load(open(sys.argv[1]))
    for j in jobs:
        try: r = one(j)
        except Exception as e: r = {'out': j.get('out'), 'ok': False, 'why': f'crash: {e}'}
        print('CBJSON ' + json.dumps(r), flush=True)
