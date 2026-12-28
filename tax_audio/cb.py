import sys, json, re, difflib, torch, numpy as np, soundfile as sf, torchaudio
sys.path.insert(0,'tax_audio')
from lines import V, CTA
from chatterbox.tts import ChatterboxTTS
ref, shard, n, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
L=[('cta',CTA)]+[(f'{k}_{i}',t) for k,v in V.items() for i,t in enumerate(v)]
m=ChatterboxTTS.from_pretrained('cpu')
for name,t in L[shard::n]:
    say=t.replace('Gwithva','Gwith-vah').replace('Cortisolved','Corti-solved')
    for k in range(3 if ('Gwithva' in t or 'Corti' in t) else 2):
        torch.manual_seed(11+k*7); np.random.seed(11+k*7)
        w=m.generate(say,audio_prompt_path=ref,exaggeration=.68,cfg_weight=.42,temperature=.8)
        sf.write(f'{out}/{name}_{k}.wav',w.squeeze(0).numpy(),m.sr); print('ok',name,k,flush=True)
