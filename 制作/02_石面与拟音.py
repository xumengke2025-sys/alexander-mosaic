from 共用 import *
from PIL import Image,ImageFilter
import numpy as np, wave, subprocess
rng=np.random.default_rng(840)
im=Image.open(ART).convert('RGB')
assert im.size==(6000,3730)
# The ancient fills have muted ochre chroma and lack the tessellated high frequencies.
sm=im.resize((1500,933),Image.Resampling.LANCZOS)
rgb=np.asarray(sm,dtype='f')
luma=np.asarray(sm.convert('L'),dtype='f')
hp=abs(luma-np.asarray(sm.convert('L').filter(ImageFilter.GaussianBlur(2)),dtype='f'))
activity=np.asarray(Image.fromarray(np.uint8(np.minimum(255,hp*8))).filter(ImageFilter.GaussianBlur(3)),dtype='f')/8
yy,xx=np.mgrid[0:933,0:1500]
ochre=(rgb[:,:,0]-rgb[:,:,2]>19)&(rgb[:,:,1]-rgb[:,:,2]>12)&(rgb[:,:,0]>84)&(rgb[:,:,0]<214)
region=(xx<485)|((yy<330)&(xx>1130))|((yy<215)&(xx>480)&(xx<680))
mask=np.clip((5.4-activity)/3.1,0,1)*ochre*region*(yy>65)*(yy<786)
mask=Image.fromarray(np.uint8(255*mask)).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(1.4))
mask.save(MEDIA/'灰浆.png')
gray=im.convert('L')
# Derive tilted tessera faces in staggered courses. Coarse noise bows local runs of grout.
height=np.empty((3730,6000),np.uint8)
warp=np.asarray(Image.fromarray(rng.integers(0,255,(178,273),dtype=np.uint8)).resize(im.size,Image.Resampling.BICUBIC),dtype=np.uint8)
soft=gray.filter(ImageFilter.GaussianBlur(1.7))
for y in range(0,3730,100):
    end=min(3730,y+100)
    Y,X=np.ogrid[y:end,:6000]
    d=warp[y:end].astype('f')/255-.5
    row=(Y+1.6*d+.8*np.sin(X/55+Y/70))/7.0
    col=(X+1.8*d+3.1*(np.floor(row)%2)+.6*np.cos(Y/34))/7.0
    u,v=col%1,row%1
    edge=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    grout=np.clip(edge*8.2,0,1)
    tile=np.sin(np.floor(row)*21.817+np.floor(col)*9.391)
    high=np.asarray(gray.crop((0,y,6000,end)),dtype='f')-np.asarray(soft.crop((0,y,6000,end)),dtype='f')
    height[y:end]=np.uint8(np.clip(43+grout*(104+25*tile*(u-.5)+29*d)+1.8*high,0,255))
Image.fromarray(height).save(MEDIA/'石粒.png',compress_level=3)
audio=subprocess.check_output([str(FFDIR/'ffmpeg.exe'),'-v','error','-i',str(MUSIC),'-f','f32le','-acodec','pcm_f32le','-'])
bed=np.frombuffer(audio,'<f4').reshape(-1,2)
assert len(bed)==3192000
sr=48000
def tone(t,freq,decay):return np.sin(2*np.pi*freq*t)*np.exp(-decay*t)
def thud(t,start,pitch,decay):
    k=np.maximum(t-start,0)
    return (t>=start)*np.minimum(k*450,1)*tone(k,pitch,decay)
def effect(frame,duration,db,label):
    t=np.arange(round(sr*duration))/sr
    noise=rng.normal(0,1,len(t))
    if frame==612:
        sig=sum(thud(t,on,78,18)+.25*thud(t,on,219,33) for on in [0,.055,.103])
    elif frame==750:
        pitch=54+21*np.sin(np.pi*np.minimum(t/1.5,1))
        phase=np.cumsum(pitch)*2*np.pi/sr
        sig=(np.sin(phase)+.34*np.sin(3*phase)+.17*np.sin(5*phase))*np.minimum(t*5,1)*np.exp(-2.5*t)+thud(t,.21,41,6)
    elif frame==840:
        sig=noise*np.exp(-42*t)+.35*tone(t,1230,22)+sum(.18*thud(t,k,900+3000*k,55) for k in [.035,.083,.12,.22,.30])
    elif frame==876:sig=thud(t,.015,85,17)+.16*noise*np.exp(-24*t)
    else:
        sig=sum(thud(t,k,56,16)+.21*thud(t,k+.033,135,33) for k in np.arange(0,7.8,.53))+.26*thud(t,7.9,364,6)
    sig*=np.minimum(t*900,1)*np.minimum((duration-t)*28,1)
    off=(frame-1)*2000
    sig*=np.sqrt(np.mean(bed[off:off+len(t)]**2))/np.sqrt(np.mean(sig**2))*10**(db/20)
    stereo=np.column_stack((sig,sig*.97))
    with wave.open(str(MEDIA/(label+'.wav')),'wb') as f:
        f.setparams((2,2,sr,len(t),'NONE','not compressed'));f.writeframes((stereo*32767).round().astype('<i2').tobytes())
for item in [(612,.65,-28,'木杆'),(750,1.9,-24,'象鸣'),(840,.56,-22,'石裂'),(876,.42,-26,'入沙'),(1190,201/24,-30,'行军')]:effect(*item)
for nm in ['roman_standard_eagle_01_lod1','eastern_arrow','hellenic_longpike_01']:
    v=np.load(LIB/(nm+'.npz'))['v']
    print(nm,[(round(float(s),2),np.ptp(v[(v[:,0]>=s-.001)&(v[:,0]<s+np.ptp(v[:,0])/8+.001)],axis=0).round(3).tolist()) for s in np.linspace(v[:,0].min(),v[:,0].max(),9)[:-1] if np.any((v[:,0]>=s-.001)&(v[:,0]<s+np.ptp(v[:,0])/8+.001))])
