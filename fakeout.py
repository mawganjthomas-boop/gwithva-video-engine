"""Fake-out brand video (Mawgan, 3 Dec 2026): a clip that looks like a normal post, then a hard cut on the
moment something happens, BAM, Gwithva. Brand awareness only, organic only.

Make sends a short spec:
  {"engine": "fakeout", "clip": "<mp4 url>", "caption": "Getting my steps in before my first clean",
   "line": "Your cleaning business\\nin *one app.*", "payoff": "Stress-free.", "track": "g-funk-bounce", "seed": 1}
expand() turns it into a normal blocks storyboard; place_cut() runs after the clip is downloaded and puts the
cut exactly on the hit (the loudest new sound, or the biggest jump in movement if the clip is quiet)."""
import subprocess
import numpy as np

TRACKS = ['g-funk-bounce', 'synth-intro', 'cartoon-chase', 'beach-day-pop']
PAYOFFS = ['Stress-free.', 'Peace of mind.', 'Sorted.']


def expand(s):
    seed = int(s.get('seed') or 1)
    track = s.get('track') if s.get('track') in TRACKS else TRACKS[seed % len(TRACKS)]
    payoff = s.get('payoff') or PAYOFFS[seed % len(PAYOFFS)]
    line = s.get('line') or 'Your cleaning business\nin *one app.*'
    return {"engine": "blocks", "seed": seed, "_fakeout": True,
            "music": {"track": track, "mood": "bounce", "start_at": 3},
            "scenes": [
                {"dur": 3, "bg": "night", "transition": "cut", "drift": False, "blocks": [
                    {"kind": "image", "t": 0, "at": [50, 50], "src": s['clip'], "frame": "full", "clip": {"start": 0}, "audio": True},
                    {"kind": "text", "t": 0, "at": [50, 13], "text": s.get('caption') or '', "style": "instaplain", "size": 46}]},
                {"dur": 2.9, "bg": "teal", "transition": "cut", "hit": "crash", "flash": True, "drift": False, "blocks": [
                    {"kind": "text", "t": 0, "at": [50, 38], "text": "Gwithva.", "style": "headline", "size": 200, "in": "bam", "color": "cream"},
                    {"kind": "text", "t": 0.35, "at": [50, 53], "text": line, "style": "body", "size": 62, "in": "bam", "color": "cream"},
                    {"kind": "text", "t": 1.0, "at": [50, 66], "text": payoff, "style": "label", "fill": "terra", "in": "bam", "size": 56}]},
                {"dur": 2.6, "bg": "cream", "transition": "cut", "blocks": [
                    {"kind": "cta", "t": 0, "button": "Download Gwithva free", "sub": "Free on the App Store and Google Play"}]}]}


def _audio_env(path, sr=8000):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(sr), '-f', 's16le', '-'],
                         capture_output=True).stdout
    x = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768
    hop = sr // 50  # 20 ms
    n = len(x) // hop
    return np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-9), 50


def _motion(path):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-vf', 'fps=25,scale=48:84,format=gray', '-f', 'rawvideo', '-'],
                         capture_output=True).stdout
    f = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
    n = len(f) // (48 * 84)
    f = f[:n * 48 * 84].reshape(n, -1)
    return (np.abs(np.diff(f, axis=0)).mean(1) if n > 1 else np.zeros(1)), 25


def find_hit(path):
    """Second at which the sudden moment happens. Returns (time, how) or (None, reason)."""
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                               capture_output=True, text=True).stdout.strip() or 0)
    lo = min(0.6, dur * .3)
    env, r = _audio_env(path)
    if len(env) > 10 and env.max() > 0.01:
        rise = np.array([env[i] - env[max(0, i - 15):i].mean() if i else 0 for i in range(len(env))])
        i0, i1 = int(lo * r), max(int(lo * r) + 1, int((dur - .05) * r))
        seg = rise[i0:i1]
        if len(seg) and seg.max() > 3 * (np.median(np.abs(rise)) + 1e-4):
            return round((i0 + int(seg.argmax())) / r, 2), dur, 'sound'
    mot, r = _motion(path)
    if len(mot) > 5:
        i0, i1 = int(lo * r), max(int(lo * r) + 1, len(mot))
        seg = mot[i0:i1]
        if len(seg): return round((i0 + int(seg.argmax()) + 1) / r, 2), dur, 'movement'
    return round(dur * .85, 2), dur, 'fallback (85% of the clip)'


def place_cut(spec, notes):
    s0 = spec['scenes'][0]
    b = next((x for x in s0['blocks'] if x.get('kind') == 'image' and x.get('_local')), None)
    if not b: return
    t, dur, how = find_hit(b['_local'])
    t = max(0.8, min(t + 0.04, dur))
    s0['dur'] = round(t, 2)
    spec.setdefault('music', {})['start_at'] = round(t, 2)
    notes.append(f'fake-out: cut at {t:.2f}s of a {dur:.2f}s clip (found by {how})')
