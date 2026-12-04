"""Join the guitar introduction to the approved ending on its original sample grid."""
from pathlib import Path
import subprocess
import wave
import numpy as np
from 共用 import ASSET, FFDIR, MEDIA, MUSIC, TMP

rate=48000
def decode(path):
    raw=subprocess.check_output([str(FFDIR/'ffmpeg.exe'),'-nostdin','-v','error','-i',str(path),
                                 '-ac','2','-ar',str(rate),'-f','f32le','-'])
    return np.frombuffer(raw,'<f4').reshape(-1,2).copy()

source=decode(next(ASSET.glob('*原曲*.m4a')))
ending=decode(MUSIC)
assert len(ending)==3192000
# Match the repeated guitar pickup before the opening and final verses.
# Place the original ending's first sample at exactly frame 241 (10.000 s).
n=rate*10
lo=round(15.25*rate)
original=round(115.20*rate)
score=np.concatenate((source[lo:lo+n],ending))
native=source[original:original+2*rate]
ref=ending[rate:2*rate].ravel()
raw=native[rate:2*rate].ravel()
gain=float(np.dot(raw,ref)/np.dot(raw,raw))
score[:n]*=gain
# Restore the quiet pickup beneath the old master's short fade-in. The
# overlap is entirely instrumental and ends before the next plucked attack.
fade=round(.30*rate)
t=(np.arange(fade)+.5)/fade
w=(.5-.5*np.cos(np.pi*t))[:,None]
score[n-fade:n]=score[n-fade:n]*(1-w)+source[original-fade:original]*gain*w
weight=(.5-.5*np.cos(np.pi*np.arange(rate)/rate))[:,None]
score[n:n+rate]=native[:rate]*gain*(1-weight)+ending[:rate]*weight
# A few milliseconds at the file boundary prevent a cut through a guitar cycle.
count=round(.035*rate);score[:count]*=(.5-.5*np.cos(np.pi*np.arange(count)/count))[:,None]
peak=float(abs(score).max())
if peak>.99:score*=.99/peak
dest=MEDIA/'梦红楼_十秒器乐前奏与终章.wav'
pending=TMP/'器乐前奏与终章.writing.wav'
samples=np.round(np.clip(score,-1,1)*8388607).astype('<i4').view('u1').reshape(-1,4)[:,:3].copy()
with wave.open(str(pending),'wb') as f:
    f.setparams((2,3,rate,len(score),'NONE','not compressed'));f.writeframes(samples.tobytes())
with wave.open(str(pending),'rb') as f:assert f.getnframes()==3672000
pending.replace(dest)
print(dest,'76.5 s', 'gain',gain, 'peak',peak,flush=True)
