import sys, json, torch, numpy as np, soundfile as sf
from chatterbox.tts import ChatterboxTTS
from chatterbox.vc import ChatterboxVC
J = json.load(open(sys.argv[1])); m = ChatterboxTTS.from_pretrained('cpu')
for j in J['tts']:
    torch.manual_seed(j['seed']); np.random.seed(j['seed'])
    w = m.generate(j['text'], audio_prompt_path=J['ref'], exaggeration=j['ex'], cfg_weight=j['cfg'], temperature=.8)
    sf.write(j['out'], w.squeeze(0).numpy(), m.sr); print('ok', j['out'], flush=True)
del m; v = ChatterboxVC.from_pretrained('cpu')
for j in J['vc']:
    w = v.generate(j['src'], target_voice_path=J['ref']); sf.write(j['out'], w.squeeze(0).numpy(), v.sr); print('vc', j['out'], flush=True)
