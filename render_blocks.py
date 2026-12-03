"""Gwithva video engine v2 (building blocks): storyboard JSON in -> finished MP4s out.
Called by render.py when the storyboard has "engine": "blocks".
Writes: video.mp4 (9:16), plus video_4x5.mp4 / video_1x1.mp4 crops and video_hook2.mp4 ... when asked,
cover.jpg, sheet.jpg (contact sheet for QC), report.json.

Voiceover: free Piper voices (they run inside GitHub Actions, see voices/). Each line is spoken in a scene,
characters' mouths move with the voice, and captions are burned in. Music is ducked under the voice."""
import json, os, re, shutil, subprocess, sys, pathlib, urllib.request, wave, hashlib
import numpy as np
from playwright.sync_api import sync_playwright
from validate import validate_blocks, normalise_blocks
from audio import render_audio, SR

HERE = pathlib.Path(__file__).resolve().parent
FPS = 30
TR = .35
VOICE_DIR = HERE / 'voices'
# Piper voice per character (all free, UK English). The narrator defaults to Jenny.
# Jenny was dropped (25 Nov 2026): Mawgan heard it as slightly Irish. Narrator is now Cori (southern English, high quality).
# 'semaine:<name>' picks one speaker from the four-speaker English Semaine voice.
VOICES = {'cori': 'en_GB-cori-high', 'cori2': 'en_GB-cori-medium', 'alba': 'en_GB-alba-medium', 'alan': 'en_GB-alan-medium',
          'northern': 'en_GB-northern_english_male-medium', 'semaine': 'en_GB-semaine-medium'}
# Kokoro (free, Apache 2.0, runs in GitHub Actions) sounds far more natural than Piper, so it is the default (25 Nov 2026).
# British voices: bf_emma, bf_isabella, bf_alice, bf_lily, bm_george, bm_lewis, bm_daniel, bm_fable. Piper stays as a fallback.
CAST_VOICE = {'kerra': 'kokoro:bf_isabella', 'amira': 'kokoro:bf_alice', 'tamsin': 'kokoro:bf_lily', 'grace': 'kokoro:bf_alice',
              'jago': 'kokoro:bm_george', 'dev': 'kokoro:bm_lewis', 'ollie': 'kokoro:bm_daniel'}
PIPER_FALLBACK = {'kokoro:bf_isabella': 'semaine:prudence', 'kokoro:bf_alice': 'alba', 'kokoro:bf_lily': 'cori2', 'kokoro:bf_emma': 'cori',
                  'kokoro:bm_george': 'northern', 'kokoro:bm_lewis': 'semaine:obadiah', 'kokoro:bm_daniel': 'alan', 'kokoro:bm_fable': 'alan'}
# Exact sounds for Kokoro, written in phonemes (IPA). Change here and every video follows.
PHONEMES = {r'\bgwithva\.app\b': '[Gwithva](/ɡwˈɪðvɑː/) dot app', r'\bgwithva dot app\b': '[Gwithva](/ɡwˈɪðvɑː/) dot app',
            r'\bGwithva\b': '[Gwithva](/ɡwˈɪðvɑː/)'}
_KP = {}


def synth_kokoro(text, voice, path, speed=1.0):
    try:
        from kokoro import KPipeline
    except Exception:
        return None
    if '](/' not in text:  # the writer already gave exact phonemes
        for pat, rep in PHONEMES.items(): text = re.sub(pat, rep, text, flags=re.I)
    for pat, rep in list(PRONOUNCE.items())[3:]: text = re.sub(pat, rep, text, flags=re.I)  # Airbnb, DBS, 10pm
    if 'b' not in _KP: _KP['b'] = KPipeline(lang_code='b')
    parts = [r.audio.numpy() if hasattr(r.audio, 'numpy') else np.asarray(r.audio) for r in _KP['b'](text, voice=voice, speed=speed) if r.audio is not None]
    if not parts: return None
    x = np.concatenate(parts).astype(np.float32)
    x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / 24000)), np.arange(len(x)), x).astype(np.float32)
    return x, len(x) / SR
# How to say words the voices get wrong. Spelled the way it sounds; change here and every video follows.
PRONOUNCE = {r'\bgwithva\.app\b': 'Gwith vah dot app', r'\bgwithva dot app\b': 'Gwith vah dot app', r'\bGwithva\b': 'Gwith vah',
             r'\bAirbnb\b': 'Air B and B', r'\bDBS\b': 'D B S', r'\b10pm\b': 'ten P M'}


def say(text):
    for pat, rep in PRONOUNCE.items(): text = re.sub(pat, rep, text, flags=re.I)
    return text


def scene_starts(spec):
    t, out = 0.0, []
    for i, s in enumerate(spec['scenes']):
        tr = 'cut' if i == 0 else s.get('transition', 'slide')
        start = 0.0 if i == 0 else (t if tr == 'cut' else t - TR)
        out.append(start); t = start + float(s.get('dur') or 2.5)
    return out


def fetch_media(spec, work):
    """Download photos and clips; turn clips into numbered JPEG frames (headless Chromium can't play H.264)."""
    os.makedirs(work, exist_ok=True); probs = []
    for i, s in enumerate(spec['scenes']):
        for b in s.get('blocks') or []:
            if b.get('kind') != 'image': continue
            src = b.get('src') or ''
            if not src or src.startswith('screen:'): continue
            ext = (re.search(r'\.(jpe?g|png|webp|mp4|mov|m4v|webm)(\?|$)', src, re.I) or [None, 'jpg'])[1].lower()
            local = os.path.abspath(os.path.join(work, hashlib.md5(src.encode()).hexdigest()[:10] + '.' + ext))
            try:
                if src.startswith('http'):
                    if not os.path.exists(local):
                        req = urllib.request.Request(src, headers={'User-Agent': 'gwithva-video-engine'})
                        open(local, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
                else: local = str((HERE / src).resolve())
            except Exception as e:
                probs.append(f'scene {i + 1}: could not download {src[:80]} ({e})'); continue
            b['_local'] = local; b['_scene'] = i
            if ext in ('mp4', 'mov', 'm4v', 'webm') or b.get('clip'):
                d = local + '_frames'; os.makedirs(d, exist_ok=True)
                ss = float((b.get('clip') or {}).get('start') or 0); du = float(s.get('dur') or 3) + 1
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(ss), '-t', str(du), '-i', local, '-vf',
                                f'fps={FPS},scale=1080:-2', '-q:v', '3', f'{d}/f_%04d.jpg'], check=True)
                b['frames'] = {'dir': pathlib.Path(d).resolve().as_uri(), 'n': len(os.listdir(d))}
            else:
                b['src'] = pathlib.Path(local).resolve().as_uri()
    return probs


def synth(text, voice, path, speed=1.0):
    """Piper TTS to a wav file. Returns (samples at SR mono float32, duration) or None if Piper isn't available."""
    if voice.startswith('kokoro:'):
        r = synth_kokoro(text, voice.split(':', 1)[1], path, speed)
        if r is not None: return r
        voice = PIPER_FALLBACK.get(voice, 'cori')
    base, _, spk = voice.partition(':')
    model = VOICE_DIR / f'{VOICES.get(base, VOICES["cori"])}.onnx'
    if not model.exists(): return None
    text = say(text)
    sid = None
    if spk:
        try: sid = json.load(open(str(model) + '.json')).get('speaker_id_map', {}).get(spk)
        except Exception: sid = None
    try:
        from piper import PiperVoice
        v = PiperVoice.load(str(model))
        with wave.open(path, 'wb') as wf:
            if hasattr(v, 'synthesize_wav'):
                try:
                    from piper import SynthesisConfig
                    v.synthesize_wav(text, wf, syn_config=SynthesisConfig(speaker_id=sid, length_scale=1.0, noise_scale=.6, noise_w_scale=.7))
                except ImportError: v.synthesize_wav(text, wf)
            else: v.synthesize(text, wf, speaker_id=sid)
    except Exception:
        args = [sys.executable, '-m', 'piper', '-m', str(model), '-f', path] + (['--speaker', str(sid)] if sid is not None else [])
        r = subprocess.run(args, input=text.encode(), capture_output=True)
        if r.returncode: return None
    w = wave.open(path); n = w.getnframes(); sr = w.getframerate()
    x = np.frombuffer(w.readframes(n), dtype='<i2').astype(np.float32) / 32768; w.close()
    if w.getnchannels() == 2: x = x.reshape(-1, 2).mean(1)
    if sr != SR: x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x).astype(np.float32)
    return x, len(x) / SR


def envelope(x):
    hop = SR // FPS; n = len(x) // hop
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)]) if n else np.zeros(0)
    if e.size and e.max() > 0: e = np.clip(e / (np.percentile(e, 95) + 1e-6), 0, 1)
    return [round(float(v), 3) for v in e]


# ---------------- expressive voice (Chatterbox), 30 Nov 2026 ----------------
# Mawgan: the Kokoro voice had no emotion. Chatterbox (free, MIT) copies our British Kokoro voice from a short clip and
# adds feeling. Each voice line can carry an "emotion" (or start with an ElevenLabs-style tag such as "[warm] ...").
# exaggeration = how much feeling (0.25 calm to 0.9 very animated); cfg = how tightly it sticks to the reference pace
# (lower is looser and more expressive, like ElevenLabs' low stability). Kokoro stays as the automatic fallback.
EMOTIONS = {
    'neutral': (.45, .5), 'calm': (.4, .5), 'warm': (.55, .45), 'friendly': (.6, .45), 'reassuring': (.5, .4),
    'curious': (.6, .4), 'confident': (.6, .5), 'upbeat': (.7, .4), 'excited': (.8, .35), 'playful': (.72, .38),
    'surprised': (.78, .35), 'relieved': (.62, .38), 'proud': (.65, .45), 'happy': (.7, .4), 'sympathetic': (.55, .38),
    'frustrated': (.75, .35), 'stressed': (.8, .32), 'tired': (.55, .32), 'annoyed': (.72, .35), 'thoughtful': (.45, .38),
}
EMO_TAG = re.compile(r'^\s*\[(' + '|'.join(EMOTIONS) + r')\]\s*', re.I)
SOUND_TAG = re.compile(r'\[(sigh|sighs|laugh|laughs|chuckle|chuckles|gasp|gasps|cough|clears throat|breath|breathes|groan|hmm)\]\s*', re.I)
CB_PY = os.environ.get('CHATTERBOX_PY', '/opt/cb/bin/python')
REF_TEXT = ("Hiya, I'm really glad you're here. Honestly, it's so simple, you'll be sorted in no time. "
            "Right, let me show you how it all works, step by step.")
_VCACHE = {}


def clean_caption(t):
    t = re.sub(r'\[([^\]]+)\]\(/[^)]*\)', r'\1', t)       # [Gwithva](/ipa/) -> Gwithva
    t = SOUND_TAG.sub('', EMO_TAG.sub('', t))
    return re.sub(r'\s+', ' ', t).strip()


def cb_text(t):
    """How Chatterbox should read a line (it has no phoneme input, so tricky words are spelled how they sound)."""
    t = re.sub(r'\[([^\]]+)\]\(/[^)]*\)', r'\1', EMO_TAG.sub('', t))
    t = re.sub(r'\bgwithva(\.| dot )app\b', 'Gwith-vah dot app', t, flags=re.I)
    t = re.sub(r'\bGwithva\b', 'Gwith-vah', t, flags=re.I)
    for pat, rep in list(PRONOUNCE.items())[3:]: t = re.sub(pat, rep, t, flags=re.I)
    return t


def ref_clip(voice, work):
    """A 10-second clip of the British Kokoro voice for Chatterbox to copy (made once per voice, kept in voices/)."""
    name = voice.split(':', 1)[-1]
    os.makedirs(VOICE_DIR, exist_ok=True)
    path = VOICE_DIR / f'ref_{name}.wav'
    if path.exists(): return str(path)
    r = synth_kokoro(REF_TEXT, name, None, .95) if voice.startswith('kokoro:') else None
    if r is None: return None
    x = (np.clip(r[0], -1, 1) * 32767).astype('<i2')
    w = wave.open(str(path), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes()); w.close()
    return str(path)


def read_wav(path):
    w = wave.open(path); n = w.getnframes(); sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth()
    raw = w.readframes(n); w.close()
    x = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768 if sw == 2 else np.frombuffer(raw, dtype='<f4').astype(np.float32)
    if ch == 2: x = x.reshape(-1, 2).mean(1)
    if sr != SR: x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x).astype(np.float32)
    return x


def level(x):
    """Every line at the same loudness, whichever voice engine made it."""
    rms = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0
    if rms > 1e-5: x = x * (.11 / rms)
    pk = float(np.abs(x).max()) if len(x) else 0
    return (x / pk * .95).astype(np.float32) if pk > .95 else x.astype(np.float32)


def line_style(ln):
    emo = (ln.get('emotion') or '').lower().strip()
    m = EMO_TAG.match(ln.get('text') or '')
    if m and not emo: emo = m.group(1).lower()
    return emo if emo in EMOTIONS else 'warm'


def chatterbox_batch(jobs, work, probs):
    """Synthesise all lines in one Chatterbox run (the model loads once). Returns {out_path: True/False}."""
    if not jobs or not os.path.exists(CB_PY): return {}
    jp = os.path.join(work, 'cb_jobs.json'); json.dump(jobs, open(jp, 'w'))
    try:
        r = subprocess.run([CB_PY, str(HERE / 'tts_chatterbox.py'), jp], capture_output=True, text=True, timeout=1200)
    except Exception as e:
        probs.append(f'note: expressive voice did not run ({e}); used the standard voice'); return {}
    done = {}
    for l in r.stdout.splitlines():
        if l.startswith('CBJSON '):
            try: d = json.loads(l[7:]); done[d['out']] = bool(d.get('ok'))
            except Exception: pass
            if not d.get('ok'): probs.append(f'note: expressive voice skipped a line ({d.get("why")}); used the standard voice for it')
    if not done: probs.append('note: expressive voice failed (' + (r.stderr or '')[-300:].replace('\n', ' ') + '); used the standard voice')
    return done


def build_voice(spec, work, probs):
    """Synthesise every voice line, stretch scenes that are too short for their lines, and return the timing."""
    vs = spec.get('voice') or {}
    lines = vs.get('lines') or []
    if not lines: return None, None
    os.makedirs(work, exist_ok=True)
    narrator = vs.get('narrator', 'kokoro:bf_emma')
    expressive = vs.get('engine', 'chatterbox') != 'kokoro'
    speakers = {b.get('id'): b.get('who') for s in spec['scenes'] for b in s.get('blocks') or [] if b.get('kind') == 'character' and b.get('id')}
    plan = []
    for k, ln in enumerate(lines):
        sp = ln.get('speaker', 'narrator')
        voice = ln.get('voice') or (CAST_VOICE.get(speakers.get(sp), 'kokoro:bf_isabella') if sp != 'narrator' else narrator)
        emo = line_style(ln)
        speed = max(.8, min(1.2, float(ln.get('speed') or 1.0)))
        key = hashlib.md5(json.dumps([ln['text'], voice, emo, speed, expressive]).encode()).hexdigest()[:12]
        plan.append((ln, voice, emo, speed, key))
    # 1. expressive voice for every line not already made (hook versions and the short cut reuse the same takes)
    if expressive:
        jobs = []
        for ln, voice, emo, speed, key in plan:
            if key in _VCACHE: continue
            ref = ref_clip(voice, work)
            if not ref: continue
            ex, cfg = EMOTIONS[emo]
            jobs.append({'text': cb_text(ln['text']), 'ref': ref, 'out': os.path.join(work, f'cb_{key}.wav'),
                         'exaggeration': ex, 'cfg': cfg, 'speed': speed, 'turbo': True, 'key': key})
        ok = chatterbox_batch(jobs, work, probs)
        for j in jobs:
            if ok.get(j['out']) and os.path.exists(j['out']):
                x = level(read_wav(j['out'])); _VCACHE[j['key']] = (x, len(x) / SR)
    # 2. anything left: the standard Kokoro voice (tags and emotion words removed)
    audio, real = [], True
    for k, (ln, voice, emo, speed, key) in enumerate(plan):
        if key not in _VCACHE:
            r = synth(clean_caption(ln['text']), voice, os.path.join(work, f'line_{key}.wav'), speed)
            if r is None:  # no voice models here (e.g. a local test): timed placeholder so captions and lip-sync still work
                real = False; dur = max(.8, len(clean_caption(ln['text']).split()) * .36)
                tt = np.arange(int(dur * SR)) / SR; audio.append(((np.sin(2 * np.pi * 3.2 * tt) ** 2 * .3).astype(np.float32), dur)); continue
            x = level(r[0]); _VCACHE[key] = (x, len(x) / SR)
        audio.append(_VCACHE[key])
    # make each scene long enough for the lines spoken in it, and never let two lines run into each other:
    # each line starts at least GAP seconds after the previous one ends (fixes overlapping speech and rushed delivery)
    GAP = float(vs.get('gap') or .55)
    order = sorted(range(len(lines)), key=lambda k: (lines[k]['scene'], float(lines[k].get('at') or 0)))
    prev_end = None
    for k in order:  # one forward pass; a push only lengthens this line's scene, so later starts are recomputed each time
        ln = lines[k]; s = spec['scenes'][ln['scene'] - 1]
        st = scene_starts(spec)[ln['scene'] - 1] + float(ln.get('at') or 0)
        if prev_end is not None and st < prev_end + GAP:
            ln['at'] = round(float(ln.get('at') or 0) + (prev_end + GAP - st), 2); st = prev_end + GAP
        need = float(ln.get('at') or 0) + audio[k][1] + .25
        if need > float(s.get('dur') or 2.5): s['dur'] = round(need, 2)
        prev_end = st + audio[k][1]
    for _ in range(3):
        starts = scene_starts(spec); changed = False
        for k, ln in enumerate(lines):
            si = ln['scene'] - 1; s = spec['scenes'][si]
            need = float(ln.get('at') or 0) + audio[k][1] + .25
            if need > float(s.get('dur') or 2.5): s['dur'] = round(need, 2); changed = True
        if not changed: break
    starts = scene_starts(spec); out = []
    for k, ln in enumerate(lines):
        st = starts[ln['scene'] - 1] + float(ln.get('at') or 0)
        out.append({'text': clean_caption(ln['text']), 'speaker': ln.get('speaker', 'narrator'), 'start': round(st, 3), 'end': round(st + audio[k][1], 3),
                    'env': envelope(audio[k][0]), 'caption': ln.get('caption', True)})
    if not real: probs.append('note: voice models not installed here, so the voiceover is a silent placeholder (fine for a layout test)')
    return {'lines': out}, (audio, real)


def mix_voice(base_wav, voice, audio, out_wav, total, track=None, clips=None):
    """base_wav: sound effects (and the engine's own music when no library track). track: library music, ducked under the voice."""
    w = wave.open(base_wav); n = w.getnframes(); m = np.frombuffer(w.readframes(n), dtype='<i2').astype(np.float32).reshape(-1, 2) / 32768; w.close()
    v = np.zeros(len(m), np.float32)
    if voice and audio and audio[1]:
        for ln, (x, _) in zip(voice['lines'], audio[0]):
            i = int(ln['start'] * SR); j = min(len(v), i + len(x)); v[i:j] += x[:j - i]
    duck = np.ones(len(m), np.float32)
    if np.abs(v).max() > 0:
        env = np.convolve(np.abs(v), np.ones(int(.12 * SR)) / int(.12 * SR), 'same')
        duck = 1 - .55 * np.clip(env / (env.max() * .25 + 1e-6), 0, 1)
        v = v / np.abs(v).max() * .9
    for start, x in clips or []:  # a clip's own sound (e.g. the hook clip), played as it is
        i = int(start * SR); j = min(len(m), i + len(x))
        if j > i: m[i:j] += x[:j - i] * 2.2  # the sfx bed is mixed at .45 below, so this lands near full level
    if track is not None:
        mus = np.zeros_like(m); k = min(len(track), len(m)); mus[:k] = track[:k]
        mix = m * .45 + mus * .42 * duck[:, None] + v[:, None]
    else:
        mix = m * duck[:, None] + v[:, None]
    mix *= .95 / max(1e-6, np.abs(mix).max())
    w = wave.open(out_wav, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes()); w.close()


def render_one(pg, spec, voice, out, name, want_sheet):
    meta = pg.evaluate('([s, v]) => init(s, v)', [spec, voice])
    if meta['problems']: return meta, meta['problems']
    n = int(meta['total'] * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
                           f'{out}/{name}_silent.mp4'], stdin=subprocess.PIPE)
    sheet_ts = []
    if want_sheet:  # QC frames: one late frame per scene (fully built), first second only once
        for x in meta['timeline']: sheet_ts.append(round(x['start'] + max(.6, x['dur'] * .8), 2))
        sheet_ts = sorted(set(sheet_ts))[:12]
        while len(sheet_ts) < 12: sheet_ts.append(round(meta['total'] * (len(sheet_ts) + .5) / 13, 2)); sheet_ts = sorted(set(sheet_ts))
    cover_t = min(meta['total'] - 1, 1.6)
    for i in range(n):
        t = i / FPS
        pg.evaluate(f'setTime({t})')
        jpg = pg.screenshot(type='jpeg', quality=94)
        ff.stdin.write(jpg)
        if want_sheet:
            if abs(t - cover_t) < .5 / FPS: open(f'{out}/cover.jpg', 'wb').write(jpg)
            for k, st in enumerate(sheet_ts):
                if abs(t - st) < .5 / FPS: open(f'{out}/sheet_{k:02d}.jpg', 'wb').write(jpg)
    ff.stdin.close(); ff.wait()
    return meta, []


def finish_audio(meta, spec, voice, vaudio, out, name):
    import music_lib
    mu = spec.get('music') or {}
    t = None if mu.get('source') == 'engine' else music_lib.pick(mu.get('mood', 'bright'), int(spec.get('seed', 7)), mu.get('track'))
    sp = json.loads(json.dumps(spec))
    if t: sp.setdefault('music', {})['sfx_only'] = True
    info = render_audio(meta, sp, f'{out}/{name}_music.wav')
    # music.start_at: the music only comes in at that second (for example on the hard cut after a hook clip)
    st = float(mu.get('start_at') or 0)
    track = music_lib.lay(t, max(1, meta['total'] - st)) if t else None
    if track is not None and st > 0: track = np.concatenate([np.zeros((int(st * SR), 2), np.float32), track])
    clips = []
    for s in spec.get('scenes') or []:
        for b in s.get('blocks') or []:
            if b.get('kind') == 'image' and b.get('audio') and b.get('_local'):
                try:
                    tl = meta['timeline'][b['_scene']]; ss = float((b.get('clip') or {}).get('start') or 0)
                    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', str(ss), '-t', str(tl['dur']), '-i', b['_local'], '-vn', '-ac', '2',
                                          '-ar', str(SR), '-f', 's16le', '-'], capture_output=True, check=True).stdout
                    x = np.frombuffer(raw, dtype='<i2').astype(np.float32).reshape(-1, 2) / 32768
                    if len(x): clips.append((tl['start'] + float(b.get('t') or 0), x / max(1e-6, np.abs(x).max()) * .8))
                except Exception as e: print('clip audio skipped:', e)
    mix_voice(f'{out}/{name}_music.wav', voice, vaudio, f'{out}/{name}_audio.wav', meta['total'], track, clips)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{out}/{name}_silent.mp4', '-i', f'{out}/{name}_audio.wav', '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-shortest',
                    '-movflags', '+faststart', f'{out}/{name}.mp4'], check=True)
    for f in (f'{name}_silent.mp4', f'{name}_music.wav', f'{name}_audio.wav'): os.remove(f'{out}/{f}')
    return {'track': t['id'], 'title': t['title'], 'credit': music_lib.credit(t)} if t else dict(info or {}, track='engine')


def crops(out, name, formats):
    made = []
    for f in formats:
        if f == '4:5': vf, tag = 'crop=1080:1350:0:285', '4x5'
        elif f == '1:1': vf, tag = 'crop=1080:1080:0:420', '1x1'
        else: continue
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{out}/{name}.mp4', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17',
                        '-c:a', 'copy', '-movflags', '+faststart', f'{out}/{name}_{tag}.mp4'], check=True)
        made.append(f'{name}_{tag}.mp4')
    return made


def main_blocks(spec, out):
    os.makedirs(out, exist_ok=True)
    report = {'ok': False, 'engine': 'blocks', 'problems': [], 'notes': []}
    report['notes'] += normalise_blocks(spec)
    errs = validate_blocks(spec)
    if errs:
        report['problems'] = errs; json.dump(report, open(f'{out}/report.json', 'w'), indent=2); print('\n'.join(errs)); return 2
    work = os.path.join(out, '_work')
    report['problems'] += fetch_media(spec, work)
    if spec.get('_fakeout'):
        import fakeout; fakeout.place_cut(spec, report['notes'])
    notes = []
    voice, vaudio = build_voice(spec, work, notes)
    report['notes'] += notes
    if report['problems']:
        json.dump(report, open(f'{out}/report.json', 'w'), indent=2); print('\n'.join(report['problems'])); return 3
    variants = [('video', spec)]
    for k, hook in enumerate(spec.get('hooks') or [], start=2):  # extra opening scenes for ad testing
        alt = json.loads(json.dumps(spec)); hook = json.loads(json.dumps(hook)); own = hook.pop('voice', None)
        alt['scenes'][0] = hook; alt.pop('hooks', None)
        if own and alt.get('voice'):  # this hook has its own opening line(s), spoken over scene 1 instead
            alt['voice']['lines'] = [dict(l, scene=1) for l in own] + [l for l in alt['voice']['lines'] if l['scene'] != 1]
        variants.append((f'video_hook{k}', alt))
    if spec.get('short'):  # a short cut: the scene numbers to keep (8 to 12 seconds)
        alt = json.loads(json.dumps(spec)); keep = [i - 1 for i in spec['short']]
        alt['scenes'] = [alt['scenes'][i] for i in keep]; alt.pop('hooks', None)
        if alt.get('voice'):
            remap = {old + 1: new + 1 for new, old in enumerate(keep)}
            alt['voice']['lines'] = [dict(l, scene=remap[l['scene']]) for l in alt['voice']['lines'] if l['scene'] in remap]
        variants.append(('video_short', alt))
    files = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
        pg = b.new_page(viewport={'width': 1080, 'height': 1920})
        for k, (name, sp) in enumerate(variants):
            pg.goto((HERE / 'template' / 'blocks.html').as_uri()); pg.wait_for_timeout(300)
            v, va = (voice, vaudio) if k == 0 else build_voice(sp, work, [])
            meta, probs = render_one(pg, sp, v, out, name, want_sheet=(k == 0))
            if probs:
                report['problems'] += [f'{name}: {x}' for x in probs]
                if k == 0: json.dump(report, open(f'{out}/report.json', 'w'), indent=2); print('\n'.join(report['problems'])); b.close(); return 3
                continue
            mi = finish_audio(meta, sp, v, va, out, name)
            files.append(f'{name}.mp4'); files += crops(out, name, spec.get('formats') or [])
            if k == 0:
                report.update(total=meta['total'], timeline=meta['timeline'], music=mi)
                if mi.get('credit'): report['music_credit'] = mi['credit']
        b.close()
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-pattern_type', 'glob', '-i', f'{out}/sheet_*.jpg',
                    '-vf', 'scale=270:480,tile=6x2', '-frames:v', '1', '-q:v', '3', f'{out}/sheet.jpg'], check=True)
    for f in os.listdir(out):
        if f.startswith('sheet_'): os.remove(f'{out}/{f}')
    shutil.rmtree(work, ignore_errors=True)
    report['ok'] = True; report['files'] = files; report['bytes'] = os.path.getsize(f'{out}/video.mp4')
    json.dump(report, open(f'{out}/report.json', 'w'), indent=2); print(json.dumps(report)[:600]); return 0
