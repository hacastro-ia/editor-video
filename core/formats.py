"""Geometría de píxel cuadrado y perfiles de contenedor."""
from pathlib import Path
import cv2
import numpy as np

INPUTS = [("Video","*.mp4 *.mov *.avi *.m2t *.mts *.m2ts *.ts *.mkv *.webm *.m4v *.wmv *.mpg *.mpeg"),
          ("HDV / MPEG-TS","*.m2t *.mts *.m2ts *.ts"),("AVI","*.avi"),("Todos","*.*")]
OUTPUTS = [("MP4 · H.264","*.mp4"),("AVI · Motion JPEG","*.avi"),("M2T · MPEG-2 TS","*.m2t")]


def pixel_ratio(cap):
    if not isinstance(cap, cv2.VideoCapture):
        return 1.
    den = cap.get(cv2.CAP_PROP_SAR_DEN)
    sar = cap.get(cv2.CAP_PROP_SAR_NUM)/den if den>0 else 1.
    return sar if .4<=sar<=3 else 1.


def dimensions(w,h,limit,aspect,sar=1.):
    w = round(w*sar)
    if aspect=="Original":
        factor = min(1,limit/w) if limit else 1
        return max(2,round(w*factor/2)*2),max(2,round(h*factor/2)*2)
    a,b = {"16:9":(16,9),"4:3":(4,3)}[aspect]
    scale = max(2,round(min(w/a,h/b)/2)*2)
    if limit:
        scale = min(scale,max(2,limit//(2*a)*2))
    return a*scale,b*scale


def deinterlace(frame,mode):
    """Reconstrucción selectiva: reemplaza solo líneas con dientes de peine."""
    if mode=="Desactivado" or len(frame)<4:
        return frame
    keep = 0 if mode=="Superior" else 1
    start = 1+keep
    cur = frame[start:-1:2]
    above = frame[start-1:-2:2]
    below = frame[start+1::2]
    avg = cv2.addWeighted(above,.5,below,.5,0)
    error = cv2.cvtColor(cv2.absdiff(cur,avg),cv2.COLOR_BGR2GRAY)
    spatial = cv2.cvtColor(cv2.absdiff(above,below),cv2.COLOR_BGR2GRAY)
    mask = cv2.dilate(cv2.compare(error,cv2.add(spatial,10),cv2.CMP_GT),np.ones((1,5),np.uint8))
    out = frame.copy()
    cv2.copyTo(avg,mask,out[start:-1:2])
    return out


def reframe(frame,limit,aspect="Original",fit="Ajustar",sar=1.,field="Desactivado"):
    frame = deinterlace(frame,field)
    h,w = frame.shape[:2]
    tw,th = dimensions(w,h,limit,aspect,sar)
    if aspect=="Original":
        if (tw,th)==(w,h):
            return frame
        return cv2.resize(frame,(tw,th),interpolation=cv2.INTER_AREA if w>tw else cv2.INTER_LINEAR)
    crop = fit=="Recortar"
    s = (max if crop else min)(tw/(w*sar),th/h)
    dw,dh = max(1,round(w*sar*s)),max(1,round(h*s))
    image = cv2.resize(frame,(dw,dh),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR)
    x,y = abs(tw-dw)//2,abs(th-dh)//2
    if crop:
        return image[y:y+th,x:x+tw].copy()
    return cv2.copyMakeBorder(image,y,th-dh-y,x,tw-dw-x,cv2.BORDER_CONSTANT,value=(0,0,0))


def encoding(path,quality=18):
    ext = Path(path).suffix.lower()
    q = str({14:2,18:4,24:8}.get(quality,4))
    if ext==".avi":
        return ["-c:v","mjpeg","-q:v",q,"-pix_fmt","yuvj422p","-c:a","pcm_s16le","-f","avi"]
    if ext==".m2t":
        return ["-c:v","mpeg2video","-q:v",q,"-pix_fmt","yuv420p","-g","12","-bf","0",
                "-c:a","mp2","-ar","48000","-b:a","224k","-f","mpegts"]
    if ext!=".mp4":
        raise ValueError("Elige MP4, AVI o M2T.")
    return ["-c:v","libx264","-preset","medium","-crf",str(quality),"-pix_fmt","yuv420p",
            "-c:a","aac","-b:a","192k","-movflags","+faststart"]
