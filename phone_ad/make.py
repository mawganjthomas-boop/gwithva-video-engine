"""One-off: get 'Gwithva' (Gwith-vah, /gwIDvA:/) said right for the phone ad, and check it with a phoneme recogniser."""
import sys, os, json, glob, subprocess, pathlib
sys.path.insert(0, '.')
import numpy as np, soundfile as sf, render_blocks as R
OUT = pathlib.Path('phone_ad/out2').resolve(); OUT.mkdir(parents=True, exist_ok=True)
ref = R.ref_clip('kokoro:bf_lily', '/tmp'); tts, vc = [], []
for a, s in enumerate(["Gwith-vah", "Gwithvah", "Gwith vah", "Gwithva", "Gwith-var"]):
    for k in range(3): tts.append(dict(text=f"That's {s}! And it's free!", seed=11 + k * 7, ex=.75, cfg=.4, out=str(OUT / f'n{a}_{k}.wav')))
for k in range(3): tts.append(dict(text="Download it now, on the App Store, or Google Play.", seed=5 + k, ex=.72, cfg=.38, out=str(OUT / f'd_{k}.wav')))
from kokoro import KPipeline
p = KPipeline(lang_code='b', repo_id='hexgrad/Kokoro-82M')
for k, (sp, t) in enumerate([(1.0, "That's [Gwithva](/ɡwˈɪðvɑː/)! And it's free!"), (.9, "That's [Gwithva](/ɡwˈɪðvɑː/)! And it's free!"), (.95, "It's called [Gwithva](/ɡwˈɪðvɑː/)! And it's free!")]):
    x = np.concatenate([np.asarray(r.audio) for r in p(t, voice='bf_lily', speed=sp)]); f = str(OUT / f'k_{k}.wav'); sf.write(f, x, 24000); vc.append(dict(src=f, out=str(OUT / f'v_{k}.wav')))
json.dump(dict(ref=ref, tts=tts, vc=vc), open('/tmp/j.json', 'w'))
print(subprocess.run([os.environ['CHATTERBOX_PY'], 'phone_ad/cb.py', '/tmp/j.json'], capture_output=True, text=True).stdout[-3000:])
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'transformers', 'phonemizer', 'librosa', 'faster-whisper'])
import torch, librosa
from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
from huggingface_hub import hf_hub_download
N = 'facebook/wav2vec2-lv-60-espeak-cv-ft'; fe = Wav2Vec2FeatureExtractor.from_pretrained(N); mod = Wav2Vec2ForCTC.from_pretrained(N).eval()
voc = {v: k for k, v in json.load(open(hf_hub_download(N, 'vocab.json'))).items()}
from faster_whisper import WhisperModel
w = WhisperModel('small.en', device='cpu', compute_type='int8'); rep = {}
for f in sorted(glob.glob(str(OUT / '*.wav'))):
    x, _ = librosa.load(f, sr=16000)
    with torch.no_grad(): ids = mod(fe(x, sampling_rate=16000, return_tensors='pt').input_values).logits[0].argmax(-1).tolist()
    ph, last = [], None
    for i in ids:
        if i != last and voc[i] not in ('<pad>', '<s>', '</s>', '<unk>', '|'): ph.append(voc[i])
        last = i
    q, v, _ = librosa.pyin(x, fmin=80, fmax=500, sr=16000); q = q[~np.isnan(q)]
    rep[os.path.basename(f)] = dict(dur=round(len(x) / 16000, 2), sd=round(float((12 * np.log2(q / np.median(q))).std()), 2), ph=' '.join(ph), says=' '.join(s.text.strip() for s in w.transcribe(x)[0]))
json.dump(rep, open('phone_ad/names.json', 'w'), indent=0, ensure_ascii=False)
