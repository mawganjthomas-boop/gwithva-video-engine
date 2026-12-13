"""Fake-out brand video (Mawgan, 3 Dec 2026): a clip that looks like a normal post, then a hard cut on the
moment something happens, BAM, Gwithva. Brand awareness only, organic only.

Make sends a short spec:
  {"engine": "fakeout", "clip": "<mp4 url>", "caption": "Getting my steps in before my first clean",
   "line": "Your cleaning business\\nin *one app.*", "payoff": "Stress-free.", "track": "funky-brazilian-phonk", "seed": 1}
expand() turns it into a normal blocks storyboard; place_cut() runs after the clip is downloaded and puts the
cut exactly on the hit (the loudest new sound, or the biggest jump in movement if the clip is quiet)."""
import subprocess
import numpy as np

TRACKS = ['funky-brazilian-phonk', 'garage-chopped-bounce', 'neon-phonk-pulse', 'london-grime-rush', 'copacabana-phonk', 'g-funk-bounce']  # on-trend drops for the hard cut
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
    """Second at which the sudden moment happens: the strongest mix of a new loud sound and a jump in movement,
    nudged towards the end of the clip (hook clips build up, then the hit comes late)."""
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                               capture_output=True, text=True).stdout.strip() or 0)
    r = 25; n = max(1, int(dur * r))
    score = np.zeros(n); how = []
    env, ra = _audio_env(path)
    if len(env) > 10 and env.max() > 0.01:
        rise = np.clip([env[i] - env[max(0, i - 15):i].mean() if i else 0 for i in range(len(env))], 0, None)
        a = np.interp(np.arange(n) / r, np.arange(len(rise)) / ra, rise)
        if a.max() > 0: score += a / a.max(); how.append('sound')
    mot, rm = _motion(path)
    if len(mot) > 5:
        m = np.interp(np.arange(n) / r, (np.arange(len(mot)) + 1) / rm, mot)
        m = np.clip(m - np.convolve(m, np.ones(9) / 9, 'same'), 0, None)  # sudden jumps, not steady movement
        if m.max() > 0: score += m / m.max(); how.append('movement')
    if not how: return round(dur * .85, 2), dur, 'fallback (85% of the clip)'
    t = np.arange(n) / r
    score *= (0.55 + 0.45 * t / max(dur, 1e-6))
    score[(t < dur * .35) | (t > dur - .05)] = 0
    return round(float(t[int(score.argmax())]), 2), dur, ' + '.join(how)


def place_cut(spec, notes):
    s0 = spec['scenes'][0]
    b = next((x for x in s0['blocks'] if x.get('kind') == 'image' and x.get('_local')), None)
    if not b: return
    t, dur, how = find_hit(b['_local'])
    t = max(0.8, min(t + 0.04, dur))
    s0['dur'] = round(t, 2)
    spec.setdefault('music', {})['start_at'] = round(t, 2)
    notes.append(f'fake-out: cut at {t:.2f}s of a {dur:.2f}s clip (found by {how})')
