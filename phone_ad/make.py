"""One-off: expressive voice takes and trend-style music clips for the phone ad video."""
import sys, os, json, glob, subprocess, pathlib
sys.path.insert(0, '.')
import render_blocks as R
OUT = pathlib.Path('phone_ad/out').resolve(); OUT.mkdir(parents=True, exist_ok=True)
L = [('excited', "Cleaners! You can reach more customers, with one simple click!"),
     ('friendly', "So, you set up once. Just your prices, and your hours."),
     ('excited', "Then, click once! And we'll create adverts and listings on other sites, for you."),
     ('happy', "And every booking? It lands straight in your diary!"),
     ('upbeat', "That's Gwithva. And it's free! Download it on the App Store, or Google Play.")]
S = [('isa', 'kokoro:bf_isabella', 0, 0), ('isahot', 'kokoro:bf_isabella', .15, -.08), ('emma', 'kokoro:bf_emma', .08, -.05), ('lily', 'kokoro:bf_lily', .08, -.05)]
probs = []
for tag, voice, dx, dc in S:
    ref = R.ref_clip(voice, '/tmp'); jobs = []
    for i, (e, t) in enumerate(L):
        ex, cfg = R.EMOTIONS[e]
        jobs.append(dict(text=R.cb_text(t), ref=ref, out=str(OUT / f'{tag}_{i}.wav'), exaggeration=min(1, ex + dx), cfg=max(.22, cfg + dc), speed=1.0, turbo=False))
    print(tag, R.chatterbox_batch(jobs, '/tmp', probs), flush=True)
print(probs)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'faster-whisper', 'librosa'])
import librosa, numpy as np
from faster_whisper import WhisperModel
w = WhisperModel('small.en', device='cpu', compute_type='int8'); rep = {}
for f in sorted(glob.glob(str(OUT / '*.wav'))):
    x, sr = librosa.load(f, sr=16000); p, v, _ = librosa.pyin(x, fmin=80, fmax=500, sr=sr); p = p[~np.isnan(p)]
    st = 12 * np.log2(p / np.median(p)) if len(p) else np.array([0.])
    rep[os.path.basename(f)] = dict(dur=round(len(x) / sr, 2), pitch=round(float(np.median(p)), 0), range=round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1), sd=round(float(st.std()), 2), says=' '.join(s.text.strip() for s in w.transcribe(x)[0]))
json.dump(rep, open('phone_ad/voices.json', 'w'), indent=1); mu = {}
for t in json.load(open('music/library.json'))['tracks']:
    f = f"music/files/{t['id']}.wav"
    if not t.get('trend') or not os.path.exists(f): continue
    x, sr = librosa.load(f, sr=22050); bpm, b = librosa.beat.beat_track(y=x, sr=sr); r = librosa.feature.rms(y=x, hop_length=sr // 2)[0]
    mu[t['id']] = dict(dur=round(len(x) / sr, 1), bpm=round(float(np.atleast_1d(bpm)[0]), 1), energy=[round(float(q) * 100) for q in r[:140]])
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f, '-t', '75', '-b:a', '192k', str(OUT / f"m_{t['id']}.mp3")])
json.dump(mu, open('phone_ad/music.json', 'w'))
