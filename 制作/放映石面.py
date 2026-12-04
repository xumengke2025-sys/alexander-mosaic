"""Build registered pigment and surface relief for the intact and exposed mosaic."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_render-temp/cache/放映工具'))
import cv2 as cv

ASSETS = ROOT / 'assets'
MEDIA = ASSETS / '衍生素材'


def rgb(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGB'))


def align(reference, historic):
    sift = cv.SIFT_create(nfeatures=5300, contrastThreshold=.015)
    crop = cv.resize(cv.cvtColor(historic[:2750,:2700],cv.COLOR_RGB2GRAY),None,fx=.65,fy=.65)
    refkeys, refdesc = sift.detectAndCompute(cv.cvtColor(reference,cv.COLOR_RGB2GRAY),None)
    keys, desc = sift.detectAndCompute(crop,None)
    matches = [a for a,b in cv.BFMatcher().knnMatch(refdesc,desc,k=2) if a.distance < .78*b.distance]
    src = np.float32([refkeys[a.queryIdx].pt for a in matches])
    dst = np.float32([keys[a.trainIdx].pt for a in matches])/.65
    H, ok = cv.findHomography(src,dst,cv.USAC_MAGSAC,12,maxIters=18000,confidence=.999)
    if ok.sum()<100:
        raise ValueError('完整图和存世部位的对位不足')
    return H


def missing_inlay(original, complete, loss):
    # Reconstruct only the missing parts of the reins, armour and horse neck.
    # Estimate the reference illuminant on the surrounding genuine stones
    # in log colour, then remove it before introducing pigment to the wall.
    ref = rgb(MEDIA/'暖斜光参考.png')
    H = align(ref, original)
    size = (2912,2368)
    warped = cv.warpPerspective(ref,H,size,flags=cv.INTER_CUBIC)
    coverage = cv.warpPerspective(np.full(ref.shape[:2],255,np.uint8),H,size)
    inset = cv.distanceTransform((coverage>251).astype('uint8'),cv.DIST_L2,5)
    weight = np.clip((inset-14)/95,0,1)
    rows, cols = warped.shape[:2]
    known = (loss[:rows,:cols]<20) * weight
    a = original[:rows,:cols].astype('float32')+8
    b = warped.astype('float32')+8
    # Work at quarter resolution so physical shading, never individual inlaid
    # stones, enters the illuminant estimate.
    at = cv.resize(a,None,fx=.25,fy=.25,interpolation=cv.INTER_AREA)
    bt = cv.resize(b,None,fx=.25,fy=.25,interpolation=cv.INTER_AREA)
    kt = cv.resize(known,None,fx=.25,fy=.25,interpolation=cv.INTER_AREA)
    logratio = np.clip(np.log(at/bt),-.70,1.15)
    def light(sigma):
        w = cv.GaussianBlur(kt,(0,0),sigma)
        n = cv.GaussianBlur(logratio*kt[:,:,None],(0,0),sigma)
        return w, n/np.maximum(w[:,:,None],.0001)
    w1,l1=light(15);w2,l2=light(57)
    mean=np.median(logratio[kt>.7],axis=0)
    far=l2*np.clip(w2/.08,0,1)[:,:,None]+mean*(1-np.clip(w2/.08,0,1)[:,:,None])
    near=np.clip(w1/.16,0,1)[:,:,None]
    estimate=cv.resize(near*l1+(1-near)*far,size,interpolation=cv.INTER_CUBIC)
    pigment=np.clip(b*np.exp(estimate)-8,0,255)
    # In the rest of the historic losses, suppress the orthogonal checker
    # baked into the previous restoration before setting the new stone courses.
    flat = cv.bilateralFilter(complete,9,22,5)
    intact = complete.copy()
    k = (loss.astype('float32')/255)[:,:,None]
    intact[:] = (complete*(1-.72*k)+flat*(.72*k)).round().astype(np.uint8)
    # The reference and museum photograph share the same drawing. Match the
    # low-frequency pigment to the complete plate before splicing the courses.
    coarse=cv.GaussianBlur(intact[:rows,:cols],(0,0),11).astype('float32')
    native=cv.GaussianBlur(pigment.astype('float32'),(0,0),11)
    ratio=np.clip((coarse+12)/(native+12),.72,1.32)
    pigment=(pigment+12)*ratio-12
    blend=weight*.94
    region=intact[:rows,:cols]
    region[:] = np.clip(region*(1-blend[:,:,None])+pigment*blend[:,:,None],0,255).astype('uint8')
    return intact


def tesserae(color, loss):
    # A warped, staggered bond with individual imperfect faces. Work in the
    # original wall UV so a stone never changes scale at a fractured edge.
    h,w=loss.shape; result=color.copy();relief=np.empty((h,w),np.uint8)
    # Fine mineral inclusions from a surviving photographed patch, mean-free.
    luma=cv.cvtColor(color,cv.COLOR_RGB2GRAY).astype('float32')
    pore=luma[850:1362,3400:3912].copy()
    pore=np.clip(pore-cv.GaussianBlur(pore,(0,0),1.1),-13,13)
    smooth=cv.GaussianBlur(luma,(0,0),1.15)
    gate=cv.GaussianBlur(loss,(0,0),3).astype('float32')/255
    for y in range(0,h,96):
        stop=min(y+96,h)
        yy,xx=np.mgrid[y:stop,:w].astype('float32')
        cy=(yy+9*np.sin(xx/63+.42*np.sin(yy/93))+5*np.cos((xx-yy)/47)+1.2*np.sin(yy/12+xx/26))/7.65
        row=np.floor(cy)
        cx=(xx+7*np.sin(yy/48+.48*np.cos(xx/107))+4*np.sin((xx+yy)/37)+1.05*np.cos(xx/18-yy/28))/7.13
        cx+=.48*(row%2)+.16*np.sin(row*1.25)
        ix=np.floor(cx);u=cx-ix;v=cy-row
        stone=np.sin(ix*17.83+row*9.24)*np.cos(ix*3.78-row*4.14)
        dist=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
        face=np.clip((dist-.012)/.115,0,1);face=face*face*(3-2*face)
        grains=pore[np.mod(yy.astype(int),512),np.mod(xx.astype(int),512)]
        # Retain the photograph's own colour and historic edges in surviving areas.
        delta=(face-.85)*13+stone*4.7+grains*.50
        result[y:stop]=np.clip(color[y:stop].astype('float32')+delta[:,:,None]*gate[y:stop,:,None],0,255)
        hp=np.clip(luma[y:stop]-smooth[y:stop],-32,32)
        relief[y:stop]=np.clip(57+face*(93+stone*13+(u-.5)*stone*11)+.72*hp+.62*grains,0,255)
    return result,relief


def main():
    old=rgb(ASSETS/'alexander_mosaic_complete_6000x3730.jpg')
    original=rgb(ASSETS/'alexander_mosaic_6000x3730.jpg')
    loss=np.asarray(Image.open(ASSETS/'alexander_mosaic_lacuna_mask_6000x3730.png').convert('L'))
    full,height=tesserae(missing_inlay(original,old,loss),loss)
    dist=cv.distanceTransform((loss>127).astype(np.uint8),cv.DIST_L2,5)
    collar=np.clip((dist-4)/11,0,1)
    # Recess only the interior of the lime bed. When a plate falls, the small
    # lips around the actual fracture retain inlaid colour and the stored roughness.
    bed=original.copy()
    for y in range(0,len(loss),128):
        k=collar[y:y+128,:,None]
        bed[y:y+128]=np.rint(full[y:y+128]*(1-k)+original[y:y+128]*k).astype('uint8')
    for filename,data in [('放映_完整镶嵌.jpg',full),('放映_断口与灰泥.jpg',bed)]:
        Image.fromarray(data).save(MEDIA/filename,quality=97,subsampling=0)
    Image.fromarray(height).save(MEDIA/'放映_同尺度石面.png',compress_level=3)
    print('REGISTERED_WALL',full.shape,flush=True)

if __name__=='__main__':main()
