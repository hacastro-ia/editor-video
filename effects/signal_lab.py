"""Operadores de señal para visuales reactivos."""
import cv2
import numpy as np
from core.params import Effect, F, I, C, Btn
from core.pipeline import register


class Temporal(Effect):
    category = "Estilo TouchDesigner"

    def reset(self):
        self.prev = self.buffer = self.last = None
        self.rng = np.random.default_rng(32)

    def on_button(self, key):
        self.reset()

    def finish(self, out, frame, ctx):
        V = lambda k:self.value(k,ctx)
        if self.buffer is not None and self.buffer.shape == out.shape:
            dt = ctx.time-self.last
            if 0 < dt < .75:
                out = cv2.max(out, cv2.convertScaleAbs(self.buffer, alpha=V("trail")**(dt*30)))
        self.buffer, self.last = out, ctx.time
        glow = cv2.GaussianBlur(out,(9,9),2.4)
        return cv2.addWeighted(cv2.addWeighted(out,1,glow,V("bloom"),0),1,frame,V("base"),0)


TAIL = [F("trail","Persistencia",.89,0,.995), F("bloom","Difusión",1.4,0,5),
        F("base","Fondo",.08,0,1), Btn("clear","Limpiar memoria")]


@register
class FlowField(Temporal):
    name = "Campo de partículas"
    PARAMS = [I("count","Partículas",6200,250,16000), F("life","Vida · s",1.8,.15,8),
              F("force","Seguimiento óptico",1.5,0,6), F("curl","Turbulencia",.6,0,3),
              F("speed","Velocidad",1,0,4), C("palette","Pigmento",["Fuente","Aurora","Ámbar","Láser"]),
              F("gain","Luminosidad",1.35,.1,4)] + TAIL
    DEFAULT_MODS = {"curl":("graves",.25)}

    def process(self, frame, ctx):
        h,w = frame.shape[:2]
        V = lambda k:self.value(k,ctx)
        n,t = V("count"),ctx.time
        size = (min(w,240),max(8,round(h*min(w,240)/w)))
        gray = cv2.cvtColor(cv2.resize(frame,size),cv2.COLOR_BGR2GRAY)
        if self.prev is None or self.prev.shape != gray.shape or len(self.xy)!=n:
            self.xy = self.rng.random((n,2),dtype='f')
            self.prev = gray
            self.last = t
        dt = min(.1,max(0,t-self.last))
        if dt:
            flow = cv2.calcOpticalFlowFarneback(self.prev,gray,None,.5,3,15,2,5,1.2,0)
            uv = self.xy*np.array(size,'f')
            vel = cv2.remap(flow,uv[:,None,:],None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[:,0]
            x,y = self.xy.T
            drift = np.stack((np.sin(13*y+t)*np.cos(6*x-t),-np.cos(13*y+t)*np.sin(6*x-t)),1)
            self.xy += V("speed")*(vel/np.array(size,'f')*V("force")+drift*V("curl")*dt*.27)
            mask = (self.rng.random(n)<dt/V("life")) | ((self.xy<0)|(self.xy>=1)).any(1)
            self.xy[mask] = self.rng.random((mask.sum(),2))
        self.prev = gray
        x,y = (self.xy*np.array([w-1,h-1])).astype(int).T
        col = frame[y,x]
        if V("palette") != "Fuente":
            lum = cv2.cvtColor(col[:,None,:],cv2.COLOR_BGR2GRAY)
            col = cv2.applyColorMap(lum,{"Aurora":cv2.COLORMAP_TURBO,"Ámbar":cv2.COLORMAP_INFERNO,
                                         "Láser":cv2.COLORMAP_WINTER}[V("palette")])[:,0]
        out = np.zeros_like(frame)
        out[y,x] = np.minimum(col*V("gain"),255).astype('uint8')
        if w >= 720:
            out = cv2.dilate(out, np.ones((2,2),np.uint8))
        return self.finish(out,frame,ctx)


@register
class ScanMesh(Temporal):
    name = "Relieve de señal"
    PARAMS = [C("style","Geometría",["Ondas","Malla","Osciloscopio"]),
              I("rows","Filas",52,8,160), F("depth","Relieve",.19,0,.65),
              F("tilt","Perspectiva",.29,0,.92), F("turn","Giro",0,-1,1),
              F("wave","Onda",.1,0,1), F("rate","Frecuencia",.6,-3,3),
              C("color","Trazo",["Espectro","Verde","Hielo","Fuente"])] + TAIL
    DEFAULT_MODS = {"depth":("volumen",.19)}

    def process(self, frame, ctx):
        h,w = frame.shape[:2]
        V = lambda k:self.value(k,ctx)
        rows = V("rows")
        mini = cv2.resize(frame,(160,rows),interpolation=cv2.INTER_AREA)
        z = cv2.cvtColor(mini,cv2.COLOR_BGR2GRAY).astype('f')/255
        x,y = np.meshgrid(np.linspace(-.5,.5,160),np.linspace(0,1,rows))
        z += V("wave")*np.sin(21*x+8*y-ctx.time*V("rate")*6.28)
        X = .5 + .94*x*(1-V("tilt")*(1-y)) + .3*V("turn")*(y-.5)
        Y = .19 + .74*y - V("depth")*(z-.25)
        if V("style")=="Osciloscopio":
            angle = (x+.5)*np.pi*2
            radius = .08+.34*y+V("depth")*(z-.5)
            X,Y = .5 + radius*np.cos(angle)*h/w, .5 + radius*np.sin(angle)
        pts = np.stack((w*X,h*Y),2).astype('int32')
        out = np.zeros_like(frame)
        if V("style")=="Malla":
            cv2.polylines(out,[p.copy() for p in pts.transpose(1,0,2)[::5]],False,(94,59,67),1,cv2.LINE_AA)
        colors = cv2.applyColorMap(np.linspace(24,231,rows,dtype='uint8')[:,None],cv2.COLORMAP_TURBO).reshape(-1,3)
        for i,p in enumerate(pts):
            c = {"Fuente":mini[i].mean(0),"Hielo":(255,217,153),"Verde":(132,255,47)}.get(V("color"),colors[i])
            cv2.polylines(out,[p],V("style")=="Osciloscopio",tuple(map(int,c)),1,cv2.LINE_AA)
        return self.finish(out,frame,ctx)


@register
class Circuit(Temporal):
    name = "Reacción de tinta"
    PARAMS = [F("feed","Alimentación",.036,.01,.09), F("kill","Disipación",.062,.03,.08),
              F("seed","Inyección de bordes",.38,0,1), I("steps","Iteraciones",6,1,18),
              I("scale","Resolución del campo",256,96,512), F("contrast","Contraste",2.3,.5,5),
              C("tone","Paleta",["Eléctrica","Térmica","Ultravioleta","Monocromo"]),
              F("base","Fuente",.2,0,1),Btn("clear","Limpiar reacción")]
    DEFAULT_MODS = {"seed":("beat",.55)}

    def process(self,frame,ctx):
        V = lambda k:self.value(k,ctx)
        h,w = frame.shape[:2]
        size = (V("scale"),max(4,round(V("scale")*h/w)))
        gray = cv2.cvtColor(cv2.resize(frame,size),cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray,52,122).astype('f')/255
        if self.buffer is None or self.buffer.shape != edges.shape:
            self.buffer = edges*.55
            self.a = 1-self.buffer
        a,b = self.a,np.maximum(self.buffer,edges*V("seed"))
        # Gray–Scott, Laplaciano de cuatro vecinos.
        for _ in range(V("steps")):
            reaction = a*b*b
            a += .16*cv2.Laplacian(a,-1)-reaction+V("feed")*(1-a)
            b += .08*cv2.Laplacian(b,-1)+reaction-(V("kill")+V("feed"))*b
            np.clip(a,0,1,out=a)
            np.clip(b,0,1,out=b)
        self.buffer = b
        tone = cv2.convertScaleAbs(b,alpha=255*V("contrast"))
        cmap = {"Eléctrica":cv2.COLORMAP_TURBO,"Térmica":cv2.COLORMAP_INFERNO,"Ultravioleta":cv2.COLORMAP_PLASMA}
        out = cv2.applyColorMap(tone,cmap[V("tone")]) if V("tone") in cmap else cv2.cvtColor(tone,cv2.COLOR_GRAY2BGR)
        return cv2.addWeighted(cv2.resize(out,(w,h),interpolation=cv2.INTER_CUBIC),1,frame,V("base"),0)
