"""Montaje MPEG-4 sin B-frames. Índices en fotogramas de la fuente, fin inclusivo."""
from dataclasses import asdict, dataclass, field, replace
from itertools import islice
import math
import os
from pathlib import Path
import random
import subprocess
import tempfile

import cv2
import numpy as np

from core.datamosh_real import split_packets, video_info
from core.presets import PRESETS, build_preset
from core.formats import dimensions, encoding
from core.utils import ffmpeg_exe, popen_kwargs



STUDIO = "Studio 1.0 · Xvid"


def legacy_encoder():
    base = os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)")
    return Path(base)/"Datamosh Studio"/"ffmpeg.exe"


def encode_studio(c,r,ff,raw,w,h,fps,fit,end):
    # El movimiento del fragmento se calculó antes del recorte en Studio.
    # Se codifica desde el principio para no crear una I en la entrada.
    exe = legacy_encoder() if r.legacy else Path(ffmpeg_exe())
    if not exe.is_file():
        raise ValueError("No se encuentra el FFmpeg de Studio 1.0. Desmarca la compatibilidad antigua.")
    filters = (f"scale={max(2,c.width//2*2)}:ih,setsar=1,scale={w}:{h}:force_original_aspect_ratio={fit},"
               f"setsar=1,settb=AVTB,setpts=N/({fps}*TB)")
    force = [i/fps for i in c.keys() if 0<i<=end]
    keys = ["-force_key_frames",",".join(f"{t:.6f}" for t in sorted(force))] if force else []
    ff(["-i",c.path,"-an","-vf",filters,"-r",fps,"-frames:v",end+1,"-c:v","libxvid",
        "-g",r.gop,"-bf",0,"-b:v",f"{r.bitrate}k","-pix_fmt","yuv420p",*keys,"-f","m4v",raw],exe=exe)
    if raw.stat().st_size>512*1024**2:
        raise ValueError("El tramo Xvid supera 512 MB. Reduce el ancho o la duración.")
    packets = split_packets(raw.read_bytes())
    if not packets or packets[0][1]!="I":
        raise ValueError("Xvid no pudo crear la referencia inicial.")
    return packets

PACKET = {
    STUDIO: "Dos cuadros del donante y fragmentos Xvid. Activa Quitar I en los tramos que deben heredar la imagen anterior.",
    "Combine": "Encadena clips. En cada unión Mosh elimina la referencia y arrastra la imagen anterior.",
    "Classic": "Elimina los cuadros I periódicos. Baja el intervalo para provocar más cortes.",
    "Classic 2": "Quita una referencia de cada dos; el resto recupera la imagen.",
    "Bloom": "Insiste en un delta P, desde el punto de impulso o el primer tercio.",
    "Repeat": "Repite una ráfaga P completa desde el impulso.",
    "Glide": "Alterna avance y arrastre del último vector.",
    "Pulse": "Acentúa el primer delta de cada grupo a intervalos regulares.",
    "Echo": "Intercala copias de deltas anteriores.",
    "Overlap": "Superpone temporalmente los extremos de grupos vecinos.",
    "Jiggle": "Desordena deltas próximos con desplazamientos aleatorios.",
    "Random": "Permuta todos los cuadros P con una semilla repetible.",
    "Reverse": "Lee el movimiento en sentido inverso sobre la primera imagen.",
    "Invert": "Intercambia cada par de deltas consecutivos.",
    "Sort": "Ordena los deltas según el tamaño comprimido de cada cuadro.",
    "Shuffle": "Baraja grupos completos de movimiento.",
    "Rise": "Aumenta progresivamente la repetición de los vectores.",
    "Void": "Descarta referencias y reduce la densidad de cuadros P.",
    "Motion Transfer": "Conserva la primera imagen del primer clip. Solo aplica los deltas de los demás.",
    "Manual": "Conserva los cuadros salvo tus ediciones y las uniones marcadas Mosh."
}
HYBRID = {
    "Fluid":"Suaviza el campo de movimiento con inercia.",
    "Water Bloom":"Expande radialmente los deltas con ondulaciones.",
    "Stretch":"Estira en la dirección de las filas en movimiento.",
    "Shear":"Inclina las filas según los vectores verticales.",
    "Delay":"Recupera vectores de fotogramas anteriores.",
    "Sink":"Hunde la imagen en la dirección vertical.",
    "Mirror":"Refleja ambos lados del campo de movimiento.",
    "Vibrate":"Invierte la dirección de arrastre en cada paso.",
    "Slam Zoom":"Aplica golpes periódicos de zoom.",
    "Zoom":"Expande la referencia de forma continua.",
    "Invert-Reverse":"Invierte y gira el campo de desplazamiento.",
    "Shift":"Desplaza la referencia lateralmente.",
    "Noise":"Introduce desplazamientos aleatorios por macrobloque.",
    "Stop":"Congela el movimiento al inicio de cada grupo.",
    "Buffer":"Recircula una historia de vectores por franjas.",
    "Slice":"Desplaza franjas alternas en direcciones opuestas."
}
LOOKS = {**PACKET, **HYBRID}
MOSHES = ("Arrastre","Estallido","Disolver RGB")
TRANSITIONS = ("Auto","Corte limpio",*MOSHES)
LOCAL = ["Global"]+[k for k in LOOKS if k not in (STUDIO,"Motion Transfer","Combine")]


@dataclass
class Clip:
    path: str
    fps: float
    total: int
    width: int
    height: int
    start: int = 0
    end: int = -1
    join: bool = True
    edits: dict = field(default_factory=dict)
    impulse: int = -1
    remove_i: bool = True
    donor: bool = False
    transition: str = "Auto"
    span: int = 12
    effect: str = "Global"
    look: str = "Sin efecto visual"
    opacity: int = 100

    def keys(self):
        keys = {i for i,v in self.edits.items() if v=="key"}
        if self.transition=="Corte limpio" and self.edits.get(self.start,"key")=="key":
            keys.add(self.start)
        reset = self.start+self.span
        if self.transition in MOSHES and self.span and reset<=self.end and reset not in self.edits:
            keys.add(reset)
        return keys

    @classmethod
    def open(cls, path):
        path = str(Path(path).resolve(strict=True))
        fps,n,w,h = video_info(path)
        if not (0 < fps <= 240 and n > 0 and min(w,h)>=2):
            raise ValueError("Video sin duración o no compatible: "+Path(path).name)
        return cls(path,fps,n,w,h,end=n-1)

    @property
    def length(self):
        return self.end-self.start+1

    def check(self):
        if (self.look not in PRESETS and self.look!="Sin efecto visual") or not 0<=self.opacity<=100:
            raise ValueError("Preset visual o mezcla no válida")
        if self.transition not in TRANSITIONS or self.effect not in LOCAL or not 0<=self.span<=99999:
            raise ValueError("Transición o efecto de fragmento no válido")
        if not 0<=self.start<=self.end<self.total:
            raise ValueError("Recorte inválido")
        if any(not 0<=i<self.total or v not in ("cut","keep","bloom","key") for i,v in self.edits.items()):
            raise ValueError("Edición de fotograma inválida")


@dataclass
class Recipe:
    mode: str = "Combine"
    gop: int = 30
    count: int = 8
    block: int = 6
    seed: int = 17
    quality: int = 4
    strength: float = 1.
    aspect: str = "Original"
    fit: str = "Ajustar"
    width: int = 0
    audio: bool = False
    legacy: bool = False
    bitrate: int = 20000

    def check(self):
        if not isinstance(self.legacy,bool) or not isinstance(self.audio,bool):
            raise ValueError("Opciones incompatibles")
        if self.mode not in LOOKS or self.aspect not in ("Original","16:9","4:3") or self.fit not in ("Ajustar","Recortar"):
            raise ValueError("Preset o formato no válido")
        for key,lo,hi in (("bitrate",100,100000),("gop",2,600),("count",1,90),("block",1,60),("quality",1,24),
                          ("strength",0,4),("seed",0,9999),("width",0,4096)):
            if not lo<=getattr(self,key)<=hi:
                raise ValueError(f"{key}: usa un valor entre {lo} y {hi}")


def project(data):
    recipe = Recipe(**data["recipe"])
    recipe.check()
    clips = []
    for raw in data["clips"]:
        c = Clip.open(raw["path"])
        c.start,c.end,c.impulse = int(raw["start"]),int(raw["end"]),int(raw["impulse"])
        c.join = bool(raw["join"])
        c.transition = raw.get("transition","Auto")
        c.span = int(raw.get("span",12))
        c.effect = raw.get("effect","Global")
        c.look = raw.get("look","Sin efecto visual")
        c.opacity = int(raw.get("opacity",100))
        c.remove_i = bool(raw.get("remove_i",True))
        c.donor = bool(raw.get("donor",False))
        c.edits = {int(i):action for i,action in raw["edits"].items()}
        c.check()
        clips.append(c)
    return clips,recipe


def action(c,i,number,r,kind):
    """Acción efectiva, compartida por la línea de tiempo y el codificador."""
    if c.transition!="Auto" and (number or r.mode==STUDIO):
        if i in c.edits:
            return c.edits[i]
        if c.transition=="Corte limpio":
            return "key" if i==c.start else "keep"
        if c.span and i>=c.start+c.span:
            return "key" if i==c.start+c.span else "keep"
        return "cut" if kind=="I" else "keep"
    if r.mode==STUDIO:
        return c.edits.get(i,"cut" if kind=="I" and c.remove_i else "keep")
    if not number and i==c.start:
        return "key"
    if i in c.edits:
        return c.edits[i]
    if r.mode=="Motion Transfer":
        return "cut" if not number or kind=="I" else "keep"
    if i==c.start:
        return "cut" if c.join else "keep"
    if kind=="I":
        if r.mode=="Classic 2" and ((i-c.start)//r.gop)%2==0:
            return "keep"
        if r.mode in ("Combine","Manual","Bloom","Repeat"):
            return "keep"
        return "cut"
    return "keep"


def reorder(ids,r,rng,sizes):
    m,b,k = r.mode,r.block,r.count
    n = len(ids)
    if not n:
        return []
    if m=="Random":
        rng.shuffle(ids)
    if m=="Reverse":
        return ids[::-1]
    if m=="Invert":
        return [ids[i^1] if (i^1)<n else ids[i] for i in range(n)]
    if m=="Sort":
        return sorted(ids,key=lambda i:sizes[i])
    if m=="Jiggle":
        return [ids[min(n-1,max(0,i+rng.randint(-b,b)))] for i in range(n)]
    if m=="Void":
        return ids[::max(2,b)]
    groups = [ids[i:i+b] for i in range(0,n,b)]
    if m=="Shuffle":
        rng.shuffle(groups)
    out = []
    for j,g in enumerate(groups):
        if m=="Pulse":
            out += [g[0]]*k
        elif m=="Echo" and j:
            out += groups[j-1][-min(k,b):]
        elif m=="Overlap" and j:
            out += [v for pair in zip(groups[j-1][-min(b,k):],g) for v in pair]
        out += g
        if m=="Glide":
            out += [g[-1]]*k
        if m=="Rise":
            out += [g[-1]]*round(k*(j+1)/len(groups))
        if len(out)>max(1000000,8*n):
            raise ValueError("Demasiadas repeticiones. Acorta el tramo o baja la cantidad.")
    return out


def plan(c,number,r,kinds,sizes):
    rng = random.Random(r.seed+number)
    changes = [action(c,c.start+i,number,r,k) for i,k in enumerate(kinds)]
    if c.effect!="Global":
        r = replace(r,mode=c.effect)
        if c.transition=="Auto" and c.effect in ("Classic","Classic 2","Void"):
            for i,kind in enumerate(kinds):
                if i and kind=="I" and c.start+i not in c.edits and (c.effect!="Classic 2" or (i//r.gop)%2):
                    changes[i]="cut"
    if c.transition=="Estallido":
        for i,kind in enumerate(kinds):
            if c.span and i>=c.span:
                break
            if kind=="P" and changes[i]=="keep" and c.start+i not in c.edits:
                changes[i]="bloom"
                break
    target = (c.impulse-c.start if c.start<=c.impulse<=c.end else len(kinds)//3)
    if r.mode in ("Bloom","Repeat"):
        j = next((i for i in range(target,len(kinds)) if kinds[i]=="P" and changes[i]!="cut"),None)
        if j is not None:
            changes[j]="bloom"
    out,run = [],[]
    def flush():
        out.extend(reorder(run,r,rng,sizes))
        run.clear()
    for i,(kind,change) in enumerate(zip(kinds,changes)):
        if change=="cut":
            continue
        if kind=="I":
            flush()
            out.append(i)
        elif change=="bloom":
            flush()
            block = []
            for j in range(i,min(i+(r.block if r.mode=="Repeat" else 1),len(kinds))):
                if kinds[j]!="P" or changes[j]=="cut":
                    break
                block.append(j)
            out.extend(block*r.count)
            out.append(i)
        else:
            run.append(i)
        if len(out)>1500000:
            raise ValueError("El montaje supera el límite de fotogramas.")
    flush()
    return out,changes


def warp(frames, r):
    """Movimiento óptico sobre el flujo ya editado. Memoria reducida a 240 px."""
    from collections import deque
    history = deque(maxlen=r.block)
    rng = np.random.default_rng(r.seed)
    prev = acc = None
    m = r.mode
    for i,frame in enumerate(frames):
        h,w = frame.shape[:2]
        sw,sh = min(w,240),max(8,round(h*min(w,240)/w))
        gray = cv2.cvtColor(cv2.resize(frame,(sw,sh)),cv2.COLOR_BGR2GRAY)
        if prev is None:
            prev,acc = gray,frame
            y,x = np.mgrid[:sh,:sw].astype('f')
            gx,gy = np.meshgrid(np.arange(w,dtype='f'),np.arange(h,dtype='f'))
            u,v = x-sw/2,y-sh/2
            yield frame
            continue
        flow = cv2.calcOpticalFlowFarneback(gray,prev,None,.5,3,15,2,5,1.2,0)
        prev = gray
        history.append(flow)
        f = flow.copy()
        phase = (i%r.block)/r.block
        if m=="Fluid":
            f = cv2.GaussianBlur(np.mean(history,axis=0),(0,0),4)*1.8
        elif m=="Water Bloom":
            rad = np.hypot(u,v)
            f -= np.stack((u,v),2)*(.018+.018*np.sin(rad*.16-i*.33))[:,:,None]
        elif m=="Stretch":
            f[:,:,0] += flow[:,:,0].mean(1,keepdims=True)*4
            f[:,:,1] *= .1
        elif m=="Shear":
            f[:,:,0] += v*.07+flow[:,:,1]
        elif m=="Delay":
            f = history[0]
        elif m=="Sink":
            f[:,:,1] -= 2+np.abs(flow[:,:,1])
        elif m=="Mirror":
            f[:,sw//2:] = flow[:,::-1][:,sw//2:]*[-1,1]
        elif m=="Vibrate":
            f[:,:,0] += (-1)**i * (2+np.abs(flow[:,:,0]))
        elif m in ("Zoom","Slam Zoom"):
            f -= np.stack((u,v),2)*(.03 if m=="Zoom" else .18*(1-phase)**5)
        elif m=="Invert-Reverse":
            f = -flow[::-1,::-1]
        elif m=="Shift":
            f[:,:,0] += 4
        elif m=="Noise":
            f += cv2.resize(rng.normal(0,3,(max(1,sh//r.block),max(1,sw//r.block),2)).astype('f'),
                            (sw,sh),interpolation=cv2.INTER_NEAREST)
        elif m=="Stop" and phase<.5:
            f.fill(0)
        elif m=="Buffer":
            for j,a in enumerate(history):
                f[j::len(history)] = a[j::len(history)]
        elif m=="Slice":
            f[:,:,0] += np.where((y//r.block)%2,3,-3)
        d = cv2.resize(f,(w,h))*np.array([w/sw,h/sh],'f')*r.strength
        bent = cv2.remap(acc,gx+d[:,:,0],gy+d[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        mix = min(.985,r.strength*.92)
        acc = cv2.addWeighted(bent,mix,frame,1-mix,0)
        yield acc

def composite(source,segments,r,fps):
    """Procesa cada tramo sin mezclar el historial entre cortes limpios."""
    previous = None
    for clip,count,head in segments:
        frames = islice(source,count)
        chain = None
        if clip and clip.look in PRESETS and clip.opacity:
            import effects
            from core.params import Context
            from core.facecore import FaceState
            from core.pipeline import Chain
            ctx = Context()
            ctx.faces,ctx.fps = FaceState(),fps
            chain = Chain()
            for operator in build_preset(clip.look):
                chain.add(operator)
        if clip is not None:
            mode = clip.effect if clip.effect!="Global" else r.mode
            if mode in HYBRID:
                frames = warp(frames,replace(r,mode=mode))
            elif r.mode in HYBRID and clip.effect!="Manual":
                frames = warp(frames,r)
        for j,frame in enumerate(frames):
            if clip and clip.transition=="Disolver RGB" and j<head and previous is not None:
                # Eco en movimiento: sigue la imagen y decae al llegar a la referencia.
                h,w = frame.shape[:2]
                size = (min(w,240),max(8,round(h*min(w,240)/w)))
                gray = lambda f: cv2.cvtColor(cv2.resize(f,size),cv2.COLOR_BGR2GRAY)
                flow = cv2.calcOpticalFlowFarneback(gray(frame),gray(previous),None,.5,3,15,2,5,1.2,0)
                d = cv2.resize(flow,(w,h))*np.array([w/size[0],h/size[1]],'f')
                if j==0:
                    y,x = np.mgrid[:h,:w].astype('f')
                t = (1-j/head)**2*r.strength
                dx = (d[:,:,0]+w*.008)*t
                dy = d[:,:,1]*t
                rgb = [cv2.remap(ch,x+dx*k,y+dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
                       for ch,k in zip(cv2.split(previous),(.25,1,1.75))]
                mix = min(.96,.92*t)
                frame = cv2.addWeighted(cv2.merge(rgb),mix,frame,1-mix,0)
            previous = frame
            if chain:
                ctx.frame_index,ctx.source_index,ctx.time = j,j,j/fps
                processed = chain.process(frame.copy(),ctx)
                for op in chain.effects:
                    if op.error:
                        raise ValueError(f"{op.name}: {op.error}")
                mix = clip.opacity/100
                frame = cv2.addWeighted(frame,1-mix,processed,mix,0)
            yield frame


def render(clips,r,destination,notify=lambda text:None,cancel=None):
    """Usa un reloj común; conserva un cuadro por índice de origen."""
    r.check()
    if not clips or (r.mode=="Motion Transfer" and len(clips)<2):
        raise ValueError("Añade al menos dos clips para transferir movimiento." if clips else "Añade un video.")
    target = Path(destination).resolve()
    for c in clips:
        c.check()
        if target==Path(c.path).resolve():
            raise ValueError("Elige un destino distinto al original.")
    profile = encoding(str(target))
    first = clips[0]
    w,h = dimensions(first.width,first.height,r.width,r.aspect)
    fps = round(first.fps,6)
    def check():
        if cancel and cancel.is_set():
            raise InterruptedError("Proceso cancelado")
    def ff(args,stream=None,exe=None):
        check()
        with tempfile.TemporaryFile() as log:
            p = subprocess.Popen([str(exe or ffmpeg_exe()),"-nostdin","-y","-v","error",*map(str,args)],
                                 stderr=log,stdin=subprocess.PIPE if stream is not None else None,**popen_kwargs())
            try:
                if stream is not None:
                    for frame in stream:
                        check()
                        p.stdin.write(frame.tobytes())
                    p.stdin.close()
                while p.poll() is None:
                    check()
                    try:
                        p.wait(.15)
                    except subprocess.TimeoutExpired:
                        pass
            except BrokenPipeError:
                p.wait()
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                if p.stdin:
                    p.stdin.close()
            if p.returncode:
                log.seek(0)
                raise RuntimeError(log.read().decode(errors="replace")[-560:] or "Falló FFmpeg.")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        path = Path(folder)
        raw,joined = path/"clip.m4v",path/"mix.m4v"
        output = path/("result"+target.suffix)
        total = 0
        stats = []
        fit = (f"increase,crop={w}:{h}" if r.fit=="Recortar" else
               f"decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
        segments = []
        with joined.open("wb") as dst:
            if r.mode==STUDIO:
                donor = next((c for c in clips if c.donor),first)
                notify("Preparando referencia Xvid · "+Path(donor.path).name)
                base = encode_studio(donor,r,ff,raw,w,h,fps,fit,1)[:2]
                for packet,_ in base:
                    dst.write(packet)
                segments.append((None,len(base),0))
                total += len(base)
                stats.append((len(base),0,len(base)))
            for number,c in enumerate(clips):
                notify(f"Codificando {number+1}/{len(clips)} · {Path(c.path).name}")
                if r.mode==STUDIO:
                    source = c
                    if c.start and c.transition=="Auto" and not c.remove_i and c.start not in c.edits:
                        source = replace(c,edits={**c.edits,c.start:"key"})
                    packets = encode_studio(source,r,ff,raw,w,h,fps,fit,c.end)[c.start:c.end+1]
                    if not packets:
                        raise ValueError("No hay cuadros en el fragmento seleccionado.")
                else:
                    filt = (f"trim=start_frame={c.start}:end_frame={c.end+1},settb=AVTB,setpts=N/({fps}*TB),"
                            f"scale={max(2,c.width//2*2)}:ih,setsar=1,"
                            f"scale={w}:{h}:force_original_aspect_ratio={fit},setsar=1")
                    force = [str(i-c.start) for i in c.keys() if c.start<i<=c.end]
                    expr = "expr:eq(mod(n,"+str(r.gop)+"),0)"+"".join("+eq(n,"+i+")" for i in force)
                    ff(["-i",c.path,"-an","-vf",filt,"-r",fps,"-fps_mode","cfr","-c:v","mpeg4",
                        "-q:v",r.quality,"-g",600,"-bf",0,"-sc_threshold",1000000000,"-pix_fmt","yuv420p",
                        "-force_key_frames",expr,"-f","m4v",raw])
                    if raw.stat().st_size>512*1024**2:
                        raise ValueError("El tramo supera 512 MB comprimidos. Recorta el clip o reduce el ancho.")
                    packets = split_packets(raw.read_bytes())
                kinds = [k for _,k in packets]
                if not kinds or (r.mode!=STUDIO and kinds[0]!="I"):
                    raise ValueError("No se encontró una referencia inicial.")
                ids,changes = plan(c,number,r,kinds,[len(b) for b,_ in packets])
                for j,i in enumerate(ids):
                    if j%256==0:
                        check()
                    dst.write(packets[i][0])
                head = next((j for j,i in enumerate(ids) if c.span and i>=c.span),len(ids))
                segments.append((c,len(ids),head))
                total += len(ids)
                stats.append((len(kinds),changes.count("cut"),len(ids)))
                del packets
        # La salida de Studio mantiene el segundo cuadro donado un paso más.
        hold = r.mode==STUDIO and stats[0][2]==2
        if hold:
            stats[0] = (2,0,3)
            total += 1
        notify(f"Decodificando {total} cuadros · {w} × {h}")
        args = ["-f","m4v","-r",fps,"-i",joined]
        optical = r.mode in HYBRID or any(c.look in PRESETS or c.effect in HYBRID or c.transition=="Disolver RGB" for c in clips)
        if optical:
            cap = cv2.VideoCapture(str(joined))
            def frames():
                while True:
                    ok,frame = cap.read()
                    if not ok:
                        break
                    yield frame
            def stream():
                source = frames()
                for i,frame in enumerate(composite(source,segments,r,fps)):
                    if i%12==0:
                        notify(f"{r.mode} · {i+1} / {total}")
                    yield frame
            args = ["-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}","-r",fps,"-i","pipe:0"]
        if r.audio:
            args += ["-ss",first.start/first.fps,"-i",first.path,"-map","0:v:0","-map","1:a:0?","-t",total/fps]
        try:
            filters = ("loop=loop=1:size=1:start=2," if hold else "")+f"setpts=N/({fps}*TB)"
            ff(args+["-vf",filters,"-fps_mode","passthrough",*profile,output],
               stream() if optical else None)
        finally:
            if optical:
                cap.release()
        check()
        if video_info(str(output))[1]<1:
            raise ValueError("No se pudo leer la salida.")
        os.replace(output,target)
        return stats
