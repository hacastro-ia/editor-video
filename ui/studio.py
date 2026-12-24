"""Consola de señales: monitor, banco de efectos y memorias de usuario."""
import json
import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
import numpy as np
from PIL import Image, ImageTk, ImageDraw

from core.params import Context, FUENTES
from core.pipeline import REGISTRY
from core.presets import PRESETS, build_preset
from ui import theme as T
from ui.widgets import FlatButton, ScrollFrame


def icon():
    im = Image.new("RGBA",(128,128))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1,1,126,126),26,fill=T.PANEL,outline=T.BORDER,width=3)
    for i,height in enumerate((32,66,90,50,24)):
        x = 22+i*18
        d.rounded_rectangle((x,64-height//2,x+10,64+height//2),5,fill=T.ACCENT if i!=3 else T.VIOLET)
    return im


def signal(i=0):
    """Carta de prueba vectorial para previsualizar sin abrir un archivo."""
    t = i*np.pi/150
    img = np.full((540,960,3),(19,13,12),np.uint8)
    img[::30,::30] = (88,76,62)
    for x in range(60,940,60):
        cv2.line(img,(x,267),(x,273),(84,76,62))
    a = np.linspace(0,2*np.pi,220)
    for j,b in enumerate(np.linspace(0,2*np.pi,148)):
        r = 146+48*np.cos(b+3*a+t)+22*np.sin(5*a-2*t)
        x,z = r*np.cos(a),r*np.sin(a)
        y = 62*np.sin(b+3*a+t)+49*np.sin(2*a+t)
        pts = np.stack((480+1.48*x,270+z*.91+y*.96),1).astype('int32')
        color = (171+80*np.sin(b),143+106*np.cos(b+t),139+110*np.sin(b+1.5+t))
        cv2.polylines(img,[pts],True,color,1,cv2.LINE_AA)
    glow = cv2.GaussianBlur(cv2.resize(img,(240,135)),(9,9),2)
    img = cv2.addWeighted(img,1.15,cv2.resize(glow,(960,540)),.54,-13)
    for x in (40,920):
        for y in (40,500):
            cv2.drawMarker(img,(x,y),(150,143,132),cv2.MARKER_CROSS,14,1)
    img[::3] = cv2.convertScaleAbs(img[::3],alpha=.78)
    return img


class Demo:
    def __init__(self):
        self.pos = 0

    def isOpened(self):
        return True

    def release(self):
        pass

    def set(self, prop, index):
        self.pos = int(index)
        return True

    def get(self, prop):
        return {cv2.CAP_PROP_FRAME_WIDTH:960, cv2.CAP_PROP_FRAME_HEIGHT:540,
                cv2.CAP_PROP_FRAME_COUNT:300, cv2.CAP_PROP_FPS:30}.get(prop,self.pos)

    def read(self):
        if self.pos >= 300:
            return False,None
        self.pos += 1
        return True,signal(self.pos-1)

    def grab(self):
        self.pos += 1
        return self.pos <= 300


def encode_chain(chain):
    return [{"name":e.name,"enabled":e.enabled,
             "keys":{k:list(p.keys) for k,p in e.params.items() if p.keys},
             "params":{k:[p.value,p.mod_source,p.mod_amount] for k,p in e.params.items() if p.kind!="button"}}
            for e in chain.effects]


def decode_chain(data):
    if not isinstance(data,list) or len(data)>128:
        raise ValueError("Cadena no válida")
    result = []
    for spec in data:
        e = REGISTRY[spec["name"]]()
        e.enabled = bool(spec["enabled"])
        for k,(v,src,amt) in spec["params"].items():
            if k not in e.params:
                continue
            p = e.params[k]
            if p.kind in ("int","float"):
                if not p.lo <= float(v) <= p.hi:
                    raise ValueError(p.label)
                v = int(v) if p.kind=="int" else float(v)
            elif p.kind=="choice" and v not in p.choices:
                raise ValueError(p.label)
            elif p.kind=="text":
                v = str(v)
            elif p.kind=="bool":
                v = bool(v)
            if src not in FUENTES or not -1 <= float(amt) <= 1:
                raise ValueError("Modulación no válida")
            e.set_value(k,v)
            e.set_mod(k,src,float(amt))
        for k,keys in spec.get("keys",{}).items():
            p = e.params[k]
            for idx,v in keys:
                if p.kind not in ("float","int") or not 0 <= int(idx) or not p.lo<=float(v)<=p.hi:
                    raise ValueError("Fotograma clave no válido")
                p.keys.append((int(idx),float(v)))
            p.keys = sorted(dict(p.keys).items())
        result.append(e)
    return result


class Studio:
    def _deck(self,body):
        self._icon = ImageTk.PhotoImage(icon())
        self.iconphoto(True,self._icon)
        self.aspect = tk.StringVar(value="Original")
        self.framing = tk.StringVar(value="Ajustar")
        self.compare = False
        self.history, self.future = [], []
        self._snapshot = []
        self._history_job = None
        self.source_label = tk.StringVar(value="DEMO  /  ÓRBITA")
        self.look_label = tk.StringVar(value="Señal original")
        self.metrics = tk.StringVar()
        self.automated = []
        self.bank = {}
        panel = tk.Frame(body,bg=T.BG,width=242)
        panel.pack(side="left",fill="y",padx=(11,0))
        panel.pack_propagate(False)
        scroll = ScrollFrame(panel,bg=T.BG)
        scroll.pack(fill="both",expand=True)
        def block(num,title):
            p = tk.Frame(scroll.inner,bg=T.PANEL,highlightbackground=T.BORDER,highlightthickness=1,padx=10,pady=9)
            p.pack(fill="x",pady=(0,8))
            line = tk.Frame(p,bg=T.PANEL)
            line.pack(fill="x",pady=(0,8))
            led = tk.Canvas(line,width=18,height=18,bg=T.PANEL,highlightthickness=0)
            led.pack(side="left")
            led.create_oval(0,0,17,17,fill=T.ACCENT,outline="")
            led.create_text(9,9,text=num,fill=T.BG,font=T.FONT_MONO)
            tk.Label(line,text=title,font=T.FONT_BOLD,bg=T.PANEL,fg=T.TEXT).pack(side="left",padx=6)
            return p
        def pair(p,items):
            row = tk.Frame(p,bg=T.PANEL)
            row.pack(fill="x",pady=2)
            for label,cmd in items:
                FlatButton(row,label,cmd,"solid").pack(side="left",padx=2,expand=True,fill="x")
        p = block(1,"FUENTE")
        FlatButton(p,"＋  Abrir video",self.open_video,"primary").pack(fill="x",pady=(0,5))
        pair(p,[("Cámara",self.open_camera_dialog),("Demo",self._demo)])
        p = block(2,"BANCO VISUAL")
        bank = tk.Frame(p,bg=T.PANEL)
        bank.pack(fill="x")
        raw = cv2.resize(signal(),(144,94))
        for i,(name,label) in enumerate(zip(PRESETS,["Tubo","VHS","Mosh","Órbita","Flujo","Tinta","Malla","PAL","REW"])):
            effect = build_preset(name)[0]
            ctx = Context()
            for j in range(3):
                ctx.frame_index,ctx.time = j,j/30
                frame = effect.process(np.roll(raw,j*4,1),ctx)
            photo = ImageTk.PhotoImage(Image.fromarray(cv2.resize(frame,(62,40))[:,:,::-1]))
            b = tk.Label(bank,image=photo,compound="top",text=label,font=T.FONT_MONO,bg=T.CARD,fg=T.TEXT,
                         cursor="hand2",highlightthickness=1,highlightbackground=T.BORDER,padx=0,pady=2)
            b.image = photo
            b.grid(row=i//3,column=i%3,padx=2,pady=2,sticky="ew")
            bank.columnconfigure(i%3,weight=1)
            b.bind("<Button-1>",lambda ev,n=name:self.apply_preset(n))
            b.bind("<Enter>",lambda ev,w=b:w.configure(bg=T.CARD_HOVER))
            b.bind("<Leave>",lambda ev,w=b:w.configure(bg=T.CARD))
            self.bank[name] = b
        menu = FlatButton(p,"Todos los presets   ▾",None,"solid")
        menu.command = lambda:self._popup_presets(menu)
        menu.pack(fill="x",pady=(6,0))
        p = block(3,"MEMORIA")
        pair(p,[("Guardar",self._save_patch),("Cargar",self._load_patch)])
        pair(p,[("Deshacer",lambda:self._undo(False)),("Rehacer",lambda:self._undo(True))])
        p = block(4,"HERRAMIENTAS")
        FlatButton(p,"Datamosh Studio  ↗",self.open_datamosh_tool,"solid").pack(fill="x")
        pair(p,[("Captura",self.save_frame),("Biblioteca",self.open_library)])
        self.after_idle(self._demo)

    def _sync_controls(self):
        keys = set()
        for p,sl,b in self.automated:
            if not p.keys and b.cget("fg")==T.MUTED:
                continue
            if p.keys:
                v = p.at(self.cur_idx)
                if v!=sl.value:
                    sl.set(v)
            exact = any(i==self.cur_idx for i,v in p.keys)
            fg = T.ACCENT if exact else T.VIOLET if p.keys else T.MUTED
            if b.cget("fg")!=fg:
                b.configure(text="◆" if exact else "◇",fg=fg)
            keys.update(i for i,v in p.keys)
        self.seek.keyframes(sorted(keys))

    def _demo(self):
        if self.busy:
            return
        self._pause()
        self._stop_live()
        self._set_audio_src("Del video")
        self.source.close()
        self.source.cap = Demo()
        self.source.fps,self.source.total = 30.,300
        self.analysis = None
        self.audio_note.set("Señal de prueba sin audio")
        self.cam_label.set("Sin cámara activa")
        self.source_label.set("DEMO  /  ÓRBITA")
        self.seek.waveform(None)
        self.seek.state(["!disabled"])
        self.seek.configure(from_=0,to=299)
        self.clear_events()
        self.seek_to(0)
        self.status("Demo  ·  Espacio para reproducir  /  J K L transporte  /  ← → fotograma  /  Ctrl+O abrir")

    def _monitor(self,stage):
        r = tk.Frame(stage,bg=T.BG)
        r.pack(fill="x",pady=(0,7))
        tk.Label(r,text="●",fg=T.ACCENT,bg=T.BG).pack(side="left")
        tk.Label(r,textvariable=self.source_label,font=T.FONT_MONO,fg=T.TEXT,bg=T.BG,anchor="w").pack(side="left")
        tk.Label(r,textvariable=self.metrics,font=T.FONT_MONO,fg=T.VIOLET,bg=T.BG).pack(side="right")

    def _strip(self,stage):
        r = tk.Frame(stage,bg=T.PANEL,padx=6,pady=5)
        r.pack(fill="x",pady=(5,0))
        for var,items in ((self.aspect,["Original","16:9","4:3"]),(self.framing,["Ajustar","Recortar"])):
            control = ttk.Combobox(r,textvariable=var,values=items,width=8,state="readonly")
            control.bind("<<ComboboxSelected>>",lambda ev:self._reprocess_current())
            control.pack(side="left",padx=2)
        self.ab = FlatButton(r,"Antes / después",self._compare,"solid")
        self.ab.pack(side="right")
        cb = ttk.Combobox(r,textvariable=self.res_var,values=["480","640","960","1280","1920","Original"],width=9,state="readonly")
        cb.bind("<<ComboboxSelected>>",lambda e:self._reprocess_current())
        cb.pack(side="right",padx=6)
        tk.Label(r,textvariable=self.look_label,bg=T.PANEL,fg=T.ACCENT,font=T.FONT_MONO).pack(side="left",padx=6)

    def _compare(self):
        self.compare = not self.compare
        self.ab.set_active(self.compare)
        self._redraw()

    def _checkpoint(self):
        if self._history_job:
            self.after_cancel(self._history_job)
        self._history_job = self.after(280,self._record)

    def _record(self):
        self._history_job = None
        now = encode_chain(self.chain)
        if now != self._snapshot:
            self.history = (self.history+[self._snapshot])[-40:]
            self.future.clear()
            self._snapshot = now

    def _restore(self,items,title):
        self.chain.clear()
        for e in items:
            self.chain.add(e)
        self._refresh_list(select=0 if items else None)
        self._reset_state()
        self._request_refresh()
        self._highlight(title)

    def _highlight(self,title):
        self.look_label.set(title[:28])
        for name,b in self.bank.items():
            b.configure(highlightbackground=T.ACCENT if name==title else T.BORDER,fg=T.ACCENT if name==title else T.TEXT)

    def _undo(self,redo):
        if self.busy:
            return
        if self._history_job:
            self.after_cancel(self._history_job)
        self._record()
        src,dst = (self.future,self.history) if redo else (self.history,self.future)
        if src:
            items = decode_chain(src[-1])
            dst.append(self._snapshot)
            self._snapshot = src.pop()
            self._restore(items,"Rehacer" if redo else "Deshacer")

    def _save_patch(self):
        path = filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Memoria de efectos","*.json")])
        if path:
            try:
                with open(path,"w",encoding="utf-8") as f:
                    json.dump({"efectos":encode_chain(self.chain)},f,ensure_ascii=False,indent=2)
                self.status("Memoria guardada · "+os.path.basename(path))
            except Exception as ex:
                messagebox.showerror("Guardar",str(ex))

    def _load_patch(self):
        path = filedialog.askopenfilename(filetypes=[("Memoria de efectos","*.json")])
        if path:
            try:
                with open(path,encoding="utf-8") as f:
                    items = decode_chain(json.load(f)["efectos"])
                self._restore(items,os.path.basename(path))
            except Exception as ex:
                messagebox.showerror("Memoria no válida",str(ex))
