import sys, glob, json, os, difflib, re
sys.path.insert(0,'tax_audio')
import librosa, torch
from faster_whisper import WhisperModel
from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
from huggingface_hub import hf_hub_download
N='facebook/wav2vec2-lv-60-espeak-cv-ft'; fe=Wav2Vec2FeatureExtractor.from_pretrained(N); mod=Wav2Vec2ForCTC.from_pretrained(N).eval()
voc={v:k for k,v in json.load(open(hf_hub_download(N,'vocab.json'))).items()}
w=WhisperModel('small.en',device='cpu',compute_type='int8'); rep={}
for f in sorted(glob.glob(sys.argv[1]+'/*.wav')):
    x,_=librosa.load(f,sr=16000)
    with torch.no_grad(): ids=mod(fe(x,sampling_rate=16000,return_tensors='pt').input_values).logits[0].argmax(-1).tolist()
    ph,last=[],None
    for i in ids:
        if i!=last and voc[i] not in('<pad>','<s>','</s>','<unk>','|'): ph.append(voc[i])
        last=i
    segs=list(w.transcribe(x,word_timestamps=True)[0])
    rep[os.path.basename(f)]=dict(dur=round(len(x)/16000,2),ph=' '.join(ph),says=' '.join(s.text.strip() for s in segs),words=[[a.word.strip(),round(a.start,2),round(a.end,2)] for s in segs for a in s.words])
json.dump(rep,open(sys.argv[2],'w'),ensure_ascii=False)
