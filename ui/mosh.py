"""Montaje visual de fotogramas MPEG-4."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import queue
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

from core.presets import PRESETS
from core.formats import INPUTS, OUTPUTS, reframe, pixel_ratio
from core.mosh_studio import Clip, Recipe, LOOKS, HYBRID, STUDIO, TRANSITIONS, MOSHES, LOCAL, legacy_encoder, action, project, render
from ui import theme as T
from ui.widgets import FlatButton, ScrollFrame


def row(p):
    f = tk.Frame(p,bg=p["bg"])
    f.pack(fill="x",pady=3)
    return f


def text(p,s,color=T.TEXT):
    w = tk.Label(p,text=s,fg=color,bg=p["bg"],font=T.FONT_MONO,anchor="w")
    w.pack(side="left",padx=3)
    return w


def btn(p,s,cmd,primary=False):
    b = FlatButton(p,s,cmd,"primary" if primary else "solid")
    b.configure(padx=7,pady=4)
    b.pack(side="left",fill="x",expand=True,padx=2)
    return b


class DatamoshDialog(tk.Toplevel):
    def __init__(self,master,initial_file=None):
        super().__init__(master,bg=T.BG)
        self.title("VIDEO / LAB    •    Datamosh Studio")
        self.geometry(f"{min(1460,self.winfo_screenwidth()-30)}x{min(840,self.winfo_screenheight()-82)}+12+4")
        self.minsize(1090,635)
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.temp = tempfile.TemporaryDirectory()
        self.preview = Path(self.temp.name)/"preview.mp4"
        self.clips,self.history,self.future = [],[],[]
        self.sel = self.pos = 0
        self.anchor = None
        self.job = self.cap = self.frame = None
        self.busy = self.result = self.valid = False
        self.thumbs = {}
        self.zoom = 49
        self.drag = None
        self.output_lengths = []
        self.recipe = Recipe(mode=STUDIO if legacy_encoder().is_file() else "Combine",gop=100 if legacy_encoder().is_file() else 30,legacy=legacy_encoder().is_file(),aspect=master.aspect.get(),fit=master.framing.get())
        self.fields = {}
        head = row(self)
        text(head,"  ◉  DATAMOSH  /  STUDIO    ",T.ACCENT).configure(font=T.FONT_TITLE)
        btn(head,"Abrir montaje",self.load)
        btn(head,"Guardar montaje",self.save)
        btn(head,"↶ Deshacer",lambda:self.undo(False))
        btn(head,"↷ Rehacer",lambda:self.undo(True))
        self.preview_btn = btn(head,"▶  Generar vista previa",lambda:self.start(True),True)
        btn(head,"Exportar…",lambda:self.start(False))
        self.status = tk.Label(self,bg=T.CARD,fg=T.MUTED,font=T.FONT_MONO,anchor="w",padx=10,pady=6)
        self.status.pack(side="bottom",fill="x")
        self.note("Recorta con las asas verdes. Pulsa Otro video aquí para cambiar de toma después del cursor. Al editor guarda el montaje y lo abre con tus efectos.")
        body = tk.Frame(self,bg=T.BG)
        body.pack(fill="both",expand=True,padx=8,pady=6)
        def panel(side,w):
            p = tk.Frame(body,bg=T.PANEL,width=w,padx=8,pady=4)
            p.pack(side=side,fill="y")
            p.pack_propagate(False)
            return p
        left = panel("left",257)
        right = panel("right",291)
        text(row(left),"01   /   MONTAJE",T.ACCENT)
        btn(row(left),"＋  Añadir videos",self.add,True)
        bar = row(left)
        for label,cmd in (("↑",-1),("↓",1),("Duplicar",2),("Quitar",0)):
            btn(bar,label,lambda v=cmd:self.move(v))
        self.join = btn(row(left),"Unión: Mosh",self.toggle_join)
        self.extra = row(left)
        self.donor = btn(self.extra,"Donante I",self.set_donor)
        self.omit = btn(self.extra,"Quitar I",self.toggle_i)
        self.local_title = text(row(left),"ENTRADA DEL CLIP",T.VIOLET)
        self.trans = tk.StringVar()
        self.duration = tk.StringVar()
        self.local_mode = tk.StringVar()
        for title,var,items in (("Transición",self.trans,TRANSITIONS),("Preset",self.local_mode,LOCAL)):
            line = row(left)
            text(line,title,T.MUTED)
            cb = ttk.Combobox(line,textvariable=var,values=items,state="readonly",width=16)
            cb.pack(side="right",padx=2)
            cb.bind("<<ComboboxSelected>>",self.change_local)
        line = row(left)
        text(line,"Duración · cuadros",T.MUTED)
        self.duration_box = ttk.Spinbox(line,textvariable=self.duration,from_=0,to=99999,width=7,command=self.change_local)
        self.duration_box.pack(side="right",padx=2)
        for event in ("<Return>","<FocusOut>"):
            self.duration_box.bind(event,self.change_local)
        self.look = tk.StringVar()
        self.opacity = tk.StringVar()
        look_cb = ttk.Combobox(left,textvariable=self.look,values=["Sin efecto visual",*PRESETS],state="readonly",height=16)
        look_cb.pack(fill="x",pady=3)
        look_cb.bind("<<ComboboxSelected>>",self.change_local)
        line = row(left)
        text(line,"Mezcla visual %",T.MUTED)
        self.opacity_box = ttk.Spinbox(line,textvariable=self.opacity,from_=0,to=100,width=7,command=self.change_local)
        self.opacity_box.pack(side="right",padx=2)
        for event in ("<Return>","<FocusOut>"):
            self.opacity_box.bind(event,self.change_local)
        self.suggestion = tk.Label(left,bg=T.PANEL,fg=T.MUTED,wraplength=222,font=T.FONT_SMALL,justify="left",anchor="w")
        self.suggestion.pack(fill="x",pady=2)
        btn(row(left),"▶  Ver transición",self.preview_join,True)
        self.cards = ScrollFrame(left,bg=T.PANEL)
        self.cards.pack(fill="both",expand=True)
        self.help = tk.Label(left,bg=T.PANEL,fg=T.MUTED,font=T.FONT_SMALL,wraplength=226,justify="left",
                 text="El orden es de arriba abajo. Mosh quita la primera referencia del clip entrante. Corte recupera la imagen.")
        self.help.pack(fill="x",pady=6)
        text(row(right),"03   /   PRESET GENERAL",T.ACCENT)
        self.mode = tk.StringVar(value=self.recipe.mode)
        cb = ttk.Combobox(right,textvariable=self.mode,values=list(LOOKS),state="readonly",height=19)
        cb.pack(fill="x",pady=4)
        cb.bind("<<ComboboxSelected>>",self.change)
        for group in (("Combine","Classic","Bloom"),("Repeat","Shuffle","Fluid"),("Motion Transfer","Slice","Manual")):
            bar = row(right)
            for name in group:
                btn(bar,name,lambda n=name:self.choose(n))
        btn(row(right),"Studio 1.0   /   Xvid",lambda:self.choose(STUDIO))
        self.info = tk.Label(right,bg=T.CARD,fg=T.TEXT,font=T.FONT,wraplength=248,anchor="w",
                             justify="left",padx=7,pady=6)
        self.info.pack(fill="x",pady=5)
        options = ScrollFrame(right,bg=T.PANEL)
        options.pack(fill="both",expand=True)
        opt = options.inner
        self.legacy = tk.BooleanVar()
        self.compat = ttk.Checkbutton(opt,text="FFmpeg local de Studio 1.0",variable=self.legacy,command=self.change)
        self.compat.pack(anchor="w",pady=3)
        self.entries = {}
        for name,label,values in (
            ("bitrate","Xvid · kb/s",(100,100000)),
            ("gop","Intervalo I · cuadros",(2,600)),("count","Repeticiones",(1,90)),
            ("block","Grupo · cuadros",(1,60)),("strength","Fuerza óptica",(0,4)),
            ("seed","Semilla",(0,9999)),("quality","Compresión · 1 mejor",(1,24)),
            ("aspect","Proporción",["Original","16:9","4:3"]),("fit","Encuadre",["Ajustar","Recortar"]),
            ("width","Ancho · 0 original",["0","480","640","960","1280","1920","3840"])):
            bar = row(opt)
            text(bar,label,T.MUTED)
            v = self.fields[name] = tk.StringVar(value=str(getattr(self.recipe,name)))
            if isinstance(values,tuple):
                e = ttk.Spinbox(bar,from_=values[0],to=values[1],increment=.1 if name=="strength" else 1,
                                width=9,textvariable=v,command=self.change)
                e.bind("<Return>",self.change)
                e.bind("<FocusOut>",self.change)
            else:
                e = ttk.Combobox(bar,values=values,textvariable=v,width=10,state="readonly")
                e.bind("<<ComboboxSelected>>",self.change)
            self.entries[name] = e
            e.pack(side="right",padx=3)
        self.audio = tk.BooleanVar()
        ttk.Checkbutton(opt,text="Audio del primer video",variable=self.audio,command=self.change).pack(anchor="w",pady=5)
        tk.Label(opt,text="Un cuadro por índice, a los FPS del primer clip. El audio sigue lineal y puede perder sincronía.",
                 wraplength=235,bg=T.PANEL,fg=T.MUTED,font=T.FONT_SMALL,justify="left").pack(anchor="w")
        center = tk.Frame(body,bg=T.BG)
        center.pack(fill="both",expand=True,padx=10)
        bar = row(center)
        text(bar,"02   /   MONITOR",T.ACCENT)
        self.srcbtn = btn(bar,"Fuente",lambda:self.view(False))
        self.outbtn = btn(bar,"Resultado",lambda:self.view(True))
        self.clock = text(bar,"",T.VIOLET)
        self.jump = tk.StringVar()
        goto = ttk.Entry(bar,width=7,textvariable=self.jump)
        goto.pack(side="right",padx=3)
        goto.bind("<Return>",self.goto_frame)
        text(bar,"Ir a F",T.MUTED)
        self.screen = tk.Canvas(center,bg="#08090b",height=100,highlightthickness=1,highlightbackground=T.BORDER)
        self.screen.pack(fill="both",expand=True)
        self.screen.bind("<Configure>",self.display)
        self.screen.bind("<Button-1>",self.play)
        self.trim_text = text(row(center),"Arrastra los extremos para recortar",T.ACCENT)
        self.strip = tk.Canvas(center,bg=T.PANEL,height=44,highlightthickness=0,cursor="hand2")
        self.strip.pack(fill="x",pady=(4,0))
        self.strip.bind("<Button-1>",self.begin_trim)
        self.strip.bind("<Shift-Button-1>",self.extend_selection)
        self.strip.bind("<Shift-B1-Motion>",self.extend_selection)
        self.strip.bind("<B1-Motion>",self.drag_trim)
        self.strip.bind("<ButtonRelease-1>",self.end_trim)
        self.strip.bind("<Configure>",lambda ev:self.film())
        self.scrub = tk.Canvas(center,bg=T.CARD,height=31,highlightthickness=0,cursor="hand2")
        self.scrub.pack(fill="x",pady=(5,0))
        for key in ("<Button-1>","<B1-Motion>"):
            self.scrub.bind(key,self.seek)
        self.scrub.bind("<Shift-Button-1>",self.extend_selection)
        self.scrub.bind("<Shift-B1-Motion>",self.extend_selection)
        bar = row(center)
        btn(bar,"◀",lambda:self.step(-1))
        self.playbtn = btn(bar,"▶  Reproducir",self.play)
        btn(bar,"▶",lambda:self.step(1))
        for label,key in (("Entrada","start"),("Salida","end"),("Impulso","impulse"),("Todo","all")):
            btn(bar,label,lambda k=key:self.mark(k))
        bar = row(center)
        btn(bar,"✂ Dividir",self.split_here)
        btn(bar,"Quitar selección",self.remove_range)
        btn(bar,"＋ Otro video aquí",self.insert_here,True)
        btn(bar,"Al editor ↗",lambda:self.start(False,send=True))
        self.sequence_bar = tk.Canvas(center,bg=T.PANEL,height=44,highlightthickness=0,cursor="hand2")
        self.sequence_bar.pack(fill="x",pady=(4,2))
        self.sequence_bar.bind("<Button-1>",self.go_sequence)
        self.sequence_bar.bind("<Configure>",lambda e:self.sequence())
        bar = row(center)
        self.advanced_button = btn(bar,"▸ Editar cuadros I / P",self.advanced_toggle)
        self.hint = text(bar,"",T.MUTED)
        self.advanced = tk.Frame(center,bg=T.BG)
        bar = row(self.advanced)
        self.legend = text(bar,"I  imagen    P  movimiento    ×  quitar    ↻  repetir",T.MUTED)
        btn(bar,"−",lambda:self.scale(2))
        btn(bar,"+",lambda:self.scale(.5))
        self.track = tk.Canvas(self.advanced,bg=T.PANEL,height=67,highlightthickness=0,cursor="crosshair")
        self.track.pack(fill="x")
        self.track.bind("<Configure>",lambda ev:self.draw())
        self.track.bind("<Button-1>",self.pick)
        self.track.bind("<Shift-Button-1>",lambda e:self.pick(e,True))
        self.track.bind("<MouseWheel>",lambda e:self.step(-1 if e.delta>0 else 1))
        bar = row(self.advanced)
        for label,key in (("× Eliminar","cut"),("↻ Repetir P","bloom"),("Forzar I","key"),("Conservar","keep"),("Restaurar",None)):
            btn(bar,label,lambda k=key:self.edit(k))
        for key,cmd in (("<i>",lambda:self.mark("start")),("<o>",lambda:self.mark("end")),("<s>",self.split_here),("<space>",self.play),("<Left>",lambda:self.step(-1)),("<Right>",lambda:self.step(1)),
                        ("<Delete>",self.remove_range),("<Control-z>",lambda:self.undo(False)),
                        ("<Control-y>",lambda:self.undo(True))):
            self.bind(key,lambda e,fn=cmd:None if isinstance(e.widget,(ttk.Entry,ttk.Spinbox,ttk.Combobox)) else fn())
        self.sync()
        self.refresh()
        if initial_file:
            self.add([initial_file])

    @property
    def clip(self):
        return self.clips[self.sel] if self.clips else None

    def note(self,s):
        self.status.configure(text=s)

    def sync(self):
        r = self.recipe
        self.mode.set(r.mode)
        self.audio.set(r.audio)
        self.legacy.set(r.legacy)
        studio = r.mode==STUDIO
        self.compat.configure(state="normal" if studio and legacy_encoder().is_file() else "disabled")
        for k,enabled in (("bitrate",studio),("strength",r.mode in HYBRID),("quality",not studio)):
            self.entries[k].configure(state="normal" if enabled else "disabled")
        self.help.configure(text=("El donante aporta los dos primeros cuadros. Quitar I actúa en todo el fragmento. Usa el FFmpeg antiguo solo con archivos de confianza." if studio else
            "Mosh quita la referencia de entrada. Corte recupera la imagen. Los modos de movimiento pueden modificar el orden."))
        self.controls()
        for k,v in self.fields.items():
            v.set(str(getattr(r,k)))
        self.info.configure(text=("XVID  /  STUDIO 1.0" if studio else "MPEG-4 + FLUJO ÓPTICO" if r.mode in HYBRID else "MPEG-4  /  I + P")+"\n"+LOOKS[r.mode])

    def choose(self,name):
        self.mode.set(name)
        self.change()

    def change(self,event=None):
        try:
            args = {k:type(getattr(self.recipe,k))(v.get()) for k,v in self.fields.items()}
            new = Recipe(mode=self.mode.get(),audio=self.audio.get(),legacy=self.legacy.get(),**args)
            new.check()
        except Exception as ex:
            self.note("Revisa el valor: "+str(ex))
            self.sync()
            return False
        if new!=self.recipe:
            self.remember()
            self.recipe = new
            self.sync()
            self.refresh()
        return True

    def snapshot(self):
        return deepcopy((self.clips,self.recipe,self.sel,self.pos))

    def remember(self):
        if self.result:
            self.view(False)
        self.stop()
        self.history = self.history[-39:]+[self.snapshot()]
        self.future.clear()
        self.valid = False
        self.outbtn.set_enabled(False)
        self.note("Cambios pendientes · Genera una vista previa para ver el resultado.")

    def undo(self,redo):
        a,b = (self.future,self.history) if redo else (self.history,self.future)
        if a:
            if self.result:
                self.view(False)
            b.append(self.snapshot())
            self.clips,self.recipe,self.sel,self.pos = a.pop()
            self.valid = False
            self.sync()
            self.refresh()

    def add(self,paths=None):
        paths = paths or filedialog.askopenfilenames(parent=self,filetypes=INPUTS)
        if not paths:
            return
        try:
            items = [Clip.open(p) for p in paths]
        except Exception as ex:
            return messagebox.showerror("Video",str(ex),parent=self)
        self.remember()
        if not self.clips:
            items[0].donor = True
            items[0].remove_i = False
        self.sel = len(self.clips)
        self.clips += items
        self.pos = 0
        self.refresh()

    def move(self,op):
        if not self.clip:
            return
        i = self.sel
        if abs(op)==1 and not 0<=i+op<len(self.clips):
            return
        self.remember()
        if op==2:
            self.clips.insert(i+1,deepcopy(self.clip))
            self.clips[i+1].donor = False
            self.sel += 1
        elif op:
            self.clips[i],self.clips[i+op] = self.clips[i+op],self.clips[i]
            self.sel += op
        else:
            self.clips.pop(i)
            self.sel = max(0,min(i,len(self.clips)-1))
            self.pos = self.clip.start if self.clip else 0
        self.refresh()

    def set_donor(self):
        if self.clip:
            self.remember()
            for c in self.clips:
                c.donor = c is self.clip
            self.refresh()

    def toggle_i(self):
        if self.clip:
            self.remember()
            self.clip.remove_i = not self.clip.remove_i
            self.refresh()

    def advanced_toggle(self):
        if self.advanced.winfo_manager():
            self.advanced.pack_forget()
            self.advanced_button.configure(text="▸ Editar cuadros I / P")
        else:
            self.advanced.pack(fill="x")
            self.advanced_button.configure(text="▾ Editar cuadros I / P")
            self.after_idle(self.draw)

    def local_controls(self):
        c = self.clip
        self.look.set(c.look if c else "Sin efecto visual")
        self.opacity.set(str(c.opacity if c else 100))
        self.opacity_box.configure(state="normal" if c and c.look in PRESETS else "disabled")
        self.local_mode.set(c.effect if c else "Global")
        self.trans.set(c.transition if c else "Auto")
        self.duration.set(str(c.span if c else 12))
        self.duration_box.configure(state="normal" if c and c.transition in MOSHES else "disabled")
        self.entries["strength"].configure(state="normal" if self.recipe.mode in HYBRID or any(
            v.effect in HYBRID or v.transition=="Disolver RGB" for v in self.clips) else "disabled")
        self.omit.set_enabled(bool(c and self.recipe.mode==STUDIO and c.transition=="Auto"))
        self.local_title.configure(text=f"ENTRADA DEL CLIP {self.sel+1:02}" if c else "ENTRADA DEL CLIP")
        self.suggestion.configure(text={
            "Auto":"Usa el preset general y las marcas I/P.",
            "Corte limpio":"Empieza con la imagen del clip entrante.",
            "Arrastre":"El movimiento nuevo arrastra la imagen anterior.",
            "Estallido":"Repite el primer movimiento. Ajusta Repeticiones.",
            "Disolver RGB":"Eco de color en movimiento. Ajusta Fuerza óptica."
        }[self.trans.get()])

    def change_local(self,event=None):
        c = self.clip
        if not c:
            self.local_controls()
            return
        try:
            n = int(self.duration.get())
            opacity = int(self.opacity.get())
            if not 0<=n<=99999 or not 0<=opacity<=100:
                raise ValueError
        except ValueError:
            self.local_controls()
            self.note("Duración de 0 a 99999 cuadros. Mezcla de 0 a 100 %.")
            return
        data = self.trans.get(),n,self.local_mode.get(),self.look.get(),opacity
        if data!=(c.transition,c.span,c.effect,c.look,c.opacity):
            self.remember()
            c.transition,c.span,c.effect,c.look,c.opacity = data
            self.refresh()
            self.note(f"Clip {self.sel+1} · {c.transition} · {c.effect} · 0 cuadros mantiene la transición hasta el final.")

    def split_here(self):
        c = self.clip
        if self.result or not c or not c.start<self.pos<=c.end:
            return self.note("En Fuente, sitúa el cursor dentro del tramo, después de su entrada.")
        self.remember()
        tail = deepcopy(c)
        tail.donor = False
        tail.start = self.pos
        tail.transition = "Corte limpio"
        c.end = self.pos-1
        self.sel += 1
        self.clips.insert(self.sel,tail)
        self.refresh()
        self.note("Corte creado. Elige la transición del nuevo fragmento o quítalo del montaje.")

    def insert_here(self,paths=None):
        if self.result:
            return self.note("Vuelve a Fuente y elige el último cuadro antes del cambio.")
        if not self.clip:
            return self.add(paths)
        if not self.clip.start<=self.pos<=self.clip.end:
            return self.note("Coloca el cursor dentro del recorte.")
        self.stop()
        paths = paths or filedialog.askopenfilenames(parent=self,title="Video que entra después del cursor",filetypes=INPUTS)
        if not paths:
            return
        try:
            items = [Clip.open(p) for p in paths]
        except Exception as ex:
            return messagebox.showerror("Video",str(ex),parent=self)
        self.remember()
        self.clip.end = self.pos
        self.sel += 1
        for c in items:
            c.transition = "Arrastre"
        self.clips[self.sel:self.sel] = items
        self.pos = 0
        self.refresh()
        self.note("El video entra después del cursor. Arrastra el extremo izquierdo para elegir con qué cuadro empieza.")

    def remove_range(self):
        c = self.clip
        if not c or self.result:
            return self.note("Selecciona el tramo que quieres quitar en Fuente.")
        a,b = sorted((self.pos,self.pos if self.anchor is None else self.anchor))
        a,b = max(a,c.start),min(b,c.end)
        if a>b:
            return self.note("La selección está fuera del recorte.")
        if a==c.start and b==c.end:
            return self.move(0)
        self.remember()
        if a==c.start:
            c.start = b+1
            self.pos = c.start
        elif b==c.end:
            c.end = a-1
            self.pos = c.end
        else:
            tail = deepcopy(c)
            tail.start,tail.donor,tail.transition = b+1,False,"Arrastre"
            c.end = a-1
            self.sel += 1
            self.clips.insert(self.sel,tail)
            self.pos = tail.start
        self.refresh()
        self.note("Tramo eliminado del montaje. Puedes cambiar la transición o deshacer con Ctrl+Z.")

    def begin_trim(self,e):
        if not self.clip or self.result:
            return self.seek(e)
        c = self.clip
        unit = self.strip.winfo_width()/self.total
        d1,d2 = abs(e.x-c.start*unit),abs(e.x-(c.end+1)*unit)
        if min(d1,d2)>12:
            self.drag = "seek"
            return self.seek(e)
        self.drag = "start" if d1<=d2 else "end"
        self.remember()
        self.show(getattr(c,self.drag))

    def drag_trim(self,e):
        if self.result or self.drag=="seek":
            return self.seek(e)
        if self.drag and self.clip:
            c = self.clip
            n = round(e.x*self.total/max(1,self.strip.winfo_width()))
            if self.drag=="start":
                c.start = max(0,min(c.end,n))
            else:
                c.end = min(c.total-1,max(c.start,n-1))
            self.show(getattr(c,self.drag))

    def end_trim(self,e):
        if self.drag in ("start","end"):
            self.refresh()
        self.drag = None

    def sequence(self):
        cv = self.sequence_bar
        cv.delete("all")
        self.spans = []
        if not self.clips:
            cv.create_text(12,22,anchor="w",font=T.FONT,fill=T.MUTED,text="Añade videos para construir el montaje")
            return
        lengths = self.output_lengths if self.result else [c.length for c in self.clips]
        unit = max(1,cv.winfo_width())/max(1,sum(lengths))
        offset = 0
        for i,(c,n) in enumerate(zip(self.clips,lengths)):
            x,y = unit*offset,unit*(offset+n)
            self.spans.append((x,y,offset))
            offset += n
            if n==0:
                continue
            current = i==self.sel if not self.result else offset-n<=self.pos<offset
            color = T.ACCENT if current else T.VIOLET
            cv.create_rectangle(x+1,2,y-1,42,fill=T.ACCENT_DIM if current else T.CARD,outline=color)
            if y-x>24:
                title = f"{i+1:02}  {Path(c.path).stem}"
                cv.create_text(x+6,13,text=title[:max(2,int((y-x-10)/8))],fill=color,anchor="w",font=T.FONT_MONO)
            if y-x>50:
                desc = f"{n/self.clips[0].fps:.2f}s  {c.transition}  {c.effect}"
                cv.create_text(x+6,30,text=desc[:int((y-x-10)/8)],fill=T.TEXT,anchor="w",font=T.FONT_MONO)
            if not self.result and c.transition in MOSHES:
                cv.create_line(x,40,x+unit*min(n,c.span or n),40,width=3,fill=T.WARN)
        if self.result:
            px = self.pos*unit
        else:
            px = self.spans[self.sel][0]+max(0,min(self.clip.length,self.pos-self.clip.start))*unit
        cv.create_line(px,0,px,44,width=2,fill=T.TEXT)

    def go_sequence(self,e):
        for i,(x,y,offset) in enumerate(self.spans):
            if x<=e.x<y:
                self.stop()
                if self.result:
                    self.show(offset+int((e.x-x)*self.output_lengths[i]/(y-x)))
                else:
                    if i!=self.sel:
                        self.select(i)
                    self.show(self.clip.start+int((e.x-x)*self.clip.length/(y-x)))
                break

    def preview_join(self):
        if self.valid:
            self.view(True)
            self.play_join()
        else:
            self.start(True,near=True)

    def play_join(self):
        start = sum(self.output_lengths[:self.sel])
        self.show(max(0,start-round(.8*self.fps)))
        self.play()

    def controls(self):
        studio = self.recipe.mode==STUDIO
        self.donor.set_enabled(bool(self.clip) and studio)
        self.omit.set_enabled(bool(self.clip) and studio)
        self.donor.set_active(bool(studio and self.clip and self.clip.donor))
        self.omit.set_active(bool(studio and self.clip and self.clip.remove_i))
        self.join.configure(text="＋ Copiar rango al montaje" if studio else "Base del montaje" if not self.sel else "Unión: "+("Mosh" if self.clip.join else "Corte")+"  ⇄")
        self.join.set_enabled(bool(self.clip and (studio or self.sel)))
        self.local_controls()

    def toggle_join(self):
        if self.recipe.mode==STUDIO and self.clip:
            a,b = sorted((self.pos,self.anchor if self.anchor is not None else self.clip.end))
            if self.result:
                return self.note("Vuelve a Fuente para insertar un fragmento.")
            self.move(2)
            self.clip.transition = "Arrastre"
            self.clip.start,self.clip.end = a,b
            self.clip.remove_i = True
            self.pos = a
            self.refresh()
            return
        if self.sel:
            self.remember()
            self.clip.transition = "Auto"
            self.clip.join = not self.clip.join
            self.refresh()

    def select(self,i):
        if self.result:
            self.view(False)
        self.sel = i
        self.pos = self.clip.start
        self.refresh()

    def refresh(self):
        if self.clips and not any(c.donor for c in self.clips):
            self.clips[0].donor = True
        panel = self.cards.inner
        active = {(c.path,c.start) for c in self.clips}
        self.thumbs = {k:v for k,v in self.thumbs.items() if k in active}
        for w in panel.winfo_children():
            w.destroy()
        for i,c in enumerate(self.clips):
            key = c.path,c.start
            if key not in self.thumbs:
                cap = cv2.VideoCapture(c.path)
                cap.set(cv2.CAP_PROP_POS_FRAMES,c.start)
                ok,a = cap.read()
                cap.release()
                if ok:
                    thumb = reframe(a,128,"16:9","Recortar",c.width/a.shape[1])
                    self.thumbs[key] = ImageTk.PhotoImage(Image.fromarray(cv2.resize(thumb,(76,46))[:,:,::-1]))
            label = f" {i+1:02}  {Path(c.path).name[:15]}\n {c.start}–{c.end} · {c.fps:.2f}\n "
            if c.transition!="Auto":
                label += c.transition
            elif self.recipe.mode==STUDIO:
                label += ("◆ " if c.donor else "")+("Sin I" if c.remove_i else "Con I")
            else:
                label += "Base" if not i else "Mosh" if c.join else "Corte"
            label += f"  /  {len(c.edits)} marcas" if not c.look in PRESETS else f" · FX {c.opacity}%"
            b = tk.Label(panel,image=self.thumbs.get(key,""),compound="left",text=label,anchor="w",
                         bg=T.ACCENT_DIM if i==self.sel else T.CARD,fg=T.ACCENT if i==self.sel else T.TEXT,
                         font=T.FONT_SMALL,justify="left",pady=6,padx=4,cursor="hand2")
            b.pack(fill="x",pady=3)
            b.bind("<Button-1>",lambda e,j=i:self.select(j))
        self.controls()
        self.anchor = None
        self.view(False)

    def view(self,result):
        if result and not self.valid:
            return
        self.stop()
        if self.cap is not None:
            self.cap.release()
        if self.result and not result and self.sel==self.saved_sel:
            self.pos = self.saved
        if result and not self.result:
            self.saved,self.saved_sel = self.pos,self.sel
        self.result = result
        self.srcbtn.set_active(not result)
        self.outbtn.set_enabled(self.valid)
        self.outbtn.set_active(result)
        self.frame = self.cap = None
        self.strip.delete("all")
        if self.clip:
            self.cap = cv2.VideoCapture(str(self.preview) if result else self.clip.path)
            self.total = max(1,int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25
            self.show(0 if result else self.pos)
            self.film()
        else:
            self.display()
            self.draw()

    def film(self):
        if self.cap is None or not self.clip or self.strip.winfo_width()<100:
            return
        s = self.strip
        s.delete("all")
        path = str(self.preview) if self.result else self.clip.path
        n = max(4,min(14,s.winfo_width()//72))
        width = s.winfo_width()/n
        key = path,n,s.winfo_width()
        if key!=getattr(self,"film_key",None):
            self.film_key = key
            self.images = []
            cap = cv2.VideoCapture(path)
            for j in range(n):
                cap.set(cv2.CAP_PROP_POS_FRAMES,int(j*self.total/n))
                ok,img = cap.read()
                if ok:
                    small = cv2.resize(img,(int(width)-1,44),interpolation=cv2.INTER_AREA)
                    self.images.append((j,ImageTk.PhotoImage(Image.fromarray(small[:,:,::-1]))))
            cap.release()
        for j,im in self.images:
            s.create_image(round(j*width),0,image=im,anchor="nw")
        self.draw()

    def show(self,n,extend=False):
        if self.cap is None:
            return
        if not extend:
            self.anchor = None
        self.pos = max(0,min(self.total-1,n))
        if int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))!=self.pos:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES,self.pos)
        ok,self.frame = self.cap.read()
        if not ok:
            self.stop()
            self.note("No se pudo leer el cuadro.")
        self.display()

    def display(self,event=None):
        s = self.screen
        s.delete("all")
        w,h = s.winfo_width(),s.winfo_height()
        if self.frame is None:
            s.create_text(w/2,h/2,text="＋   Añade videos para empezar",fill=T.MUTED,font=T.FONT_TITLE)
            return
        a = self.frame
        if not self.result:
            r = self.recipe
            a = reframe(a,min(960,max(32,w)),r.aspect,r.fit,pixel_ratio(self.cap))
        scale = min(w/a.shape[1],h/a.shape[0])
        a = cv2.resize(a,(max(1,int(a.shape[1]*scale)),max(1,int(a.shape[0]*scale))))
        self.photo = ImageTk.PhotoImage(Image.fromarray(a[:,:,::-1]))
        s.create_image(w/2,h/2,image=self.photo)
        self.draw()

    def stop(self):
        if self.job:
            self.after_cancel(self.job)
        self.job = None
        self.playbtn.configure(text="▶  Reproducir")

    def play(self,event=None):
        if self.job or not self.clip:
            return self.stop()
        lo,hi = (0,self.total-1) if self.result else (self.clip.start,self.clip.end)
        if not lo<=self.pos<hi:
            self.show(lo)
        self.playbtn.configure(text="Ⅱ  Pausar")
        def tick():
            if self.pos>=hi or self.frame is None:
                return self.stop()
            self.show(self.pos+1)
            self.job = self.after(round(1000/self.fps),tick)
        tick()

    def seek(self,e):
        if self.clip:
            self.stop()
            self.show(round(e.x*(self.total-1)/max(1,self.scrub.winfo_width())))

    def extend_selection(self,e):
        if self.clip and not self.result:
            self.stop()
            if self.anchor is None:
                self.anchor = self.pos
            self.show(round(e.x*(self.total-1)/max(1,self.scrub.winfo_width())),True)

    def goto_frame(self,event):
        try:
            n = int(self.jump.get())
        except ValueError:
            self.note("Escribe un número de fotograma y pulsa Intro.")
            return
        self.stop()
        self.show(n)
        self.jump.set("")
        self.focus_set()

    def step(self,delta):
        self.stop()
        self.show(self.pos+delta)

    def scale(self,factor):
        self.zoom = max(7,min(240,int(self.zoom*factor)))
        self.draw()

    def pick(self,e,extend=False):
        if self.clip:
            self.stop()
            if extend and self.anchor is None:
                self.anchor = self.pos
            self.show(self.first+int(e.x/self.cell),extend)

    def draw(self):
        t,s = self.track,self.scrub
        self.sequence()
        t.delete("all")
        s.delete("all")
        c = self.clip
        if not c:
            self.trim_text.configure(text="Arrastra los extremos para recortar")
            self.clock.configure(text="")
            self.hint.configure(text="Selecciona un video para recortar")
            return
        self.clock.configure(text=f"F {self.pos:05}  /  {self.pos/self.fps:.2f}s")
        w = s.winfo_width()
        dx = w/self.total
        self.strip.delete("cursor")
        self.strip.create_line(self.pos*dx,0,self.pos*dx,44,width=2,fill=T.ACCENT,tags="cursor")
        a,b = (0,self.total-1) if self.result else (c.start,c.end)
        self.trim_text.configure(text="RESULTADO    /    Clic en el montaje para saltar al corte" if self.result else
            f"RECORTE   {a} → {b}   /   {c.length/self.fps:.2f} s    ·    Arrastra los extremos o usa I / O")
        self.strip.delete("trim")
        if not self.result:
            start,end = a*dx,(b+1)*dx
            for x1,x2 in ((0,start),(end,w)):
                self.strip.create_rectangle(x1,0,x2,44,fill="black",stipple="gray50",outline="",tags="trim")
            self.strip.create_rectangle(start,1,end,43,outline=T.ACCENT,width=2,tags="trim")
            for x in (max(5,start),min(w-5,end)):
                self.strip.create_rectangle(x-5,0,x+5,44,fill=T.ACCENT,outline="",tags="trim")
                self.strip.create_line(x,13,x,31,fill=T.BG,width=2,tags="trim")
        s.create_rectangle(a*dx,4,(b+1)*dx,27,fill=T.ACCENT_DIM,outline="")
        if not self.result:
            if self.anchor is not None:
                s.create_rectangle(min(self.anchor,self.pos)*dx,3,(max(self.anchor,self.pos)+1)*dx,27,fill="#684c95",outline=T.VIOLET)
            for i,v in c.edits.items():
                s.create_line(i*dx,5,i*dx,25,fill=T.DANGER if v=="cut" else T.VIOLET)
        s.create_rectangle(self.pos*dx,1,(self.pos+1)*dx+1,30,fill=T.ACCENT,outline="")
        count = min(self.total,self.zoom)
        self.cell = cw = t.winfo_width()/count
        self.first = max(0,min(self.pos-count//2,self.total-count))
        lo,hi = sorted((self.pos,self.pos if self.anchor is None else self.anchor))
        keys = c.keys()
        if self.recipe.mode==STUDIO and c.transition=="Auto" and not c.remove_i:
            keys.add(c.start)
        for j in range(count):
            i = self.first+j
            x = j*cw
            kind = "I" if (i if self.recipe.mode==STUDIO else i-a)%self.recipe.gop==0 or i in keys else "P"
            v = "keep" if self.result else action(c,i,self.sel,self.recipe,kind)
            if (c.effect if c.effect!="Global" else self.recipe.mode) in ("Bloom","Repeat") and kind=="P" and v=="keep":
                impulse = c.impulse if a<=c.impulse<=b else a+c.length//3
                if i==impulse+int((impulse-a)%self.recipe.gop==0):
                    v = "bloom"
            color = T.VIOLET if kind=="I" else "#397964"
            label = kind
            if v=="cut":
                color,label = T.DANGER,"×"
            elif v=="bloom":
                color,label = T.WARN,"↻"
            if not a<=i<=b or self.result:
                color,label = T.CARD_HOVER,""
            t.create_rectangle(x+1,16,x+cw-1,49,fill=color,outline=T.ACCENT if lo<=i<=hi else T.PANEL,width=2)
            if cw>=12:
                t.create_text(x+cw/2,32,text=label,font=T.FONT_MONO,fill=T.BG if kind=="I" or v in ("cut","bloom") else T.TEXT)
            if i%max(1,int(48/cw)+1)==0:
                t.create_text(x+cw/2,58,text=i,fill=T.MUTED,font=T.FONT_MONO)
            if not self.result and i==c.impulse:
                t.create_text(x+cw/2,8,text="◆",fill=T.WARN)
        self.hint.configure(text="Resultado · vuelve a Fuente para editar" if self.result else
            f"Selección {lo}–{hi}   /   Mayús + clic: rango   /   Supr: quitar")

    def mark(self,k):
        if not self.clip or self.result:
            return self.note("Selecciona un clip en Fuente.")
        self.remember()
        c = self.clip
        if k=="all":
            c.start,c.end,c.impulse = 0,c.total-1,-1
        else:
            setattr(c,k,self.pos)
            if c.start>c.end:
                c.start,c.end = c.end,c.start
        self.refresh()

    def edit(self,key):
        if not self.clip or self.result:
            return self.note("Selecciona un clip en Fuente.")
        c = self.clip
        a,b = sorted((self.pos,self.pos if self.anchor is None else self.anchor))
        self.remember()
        for i in range(max(c.start,a),min(c.end,b)+1):
            if key is None:
                c.edits.pop(i,None)
            elif i!=c.start or self.sel or self.recipe.mode==STUDIO:
                if key=="bloom" and (i if self.recipe.mode==STUDIO else i-c.start)%self.recipe.gop==0:
                    continue
                c.edits[i] = key
        self.refresh()
        self.note("Marcas aplicadas. × Eliminar omite los paquetes elegidos. Supr corta el tramo y crea una unión.")

    def save(self):
        if not self.change():
            return
        p = filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Montaje","*.json")])
        if p:
            try:
                data = dict(recipe=asdict(self.recipe),clips=[asdict(c) for c in self.clips])
                Path(p).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
                self.note("Guardado · "+p)
            except Exception as ex:
                messagebox.showerror("Guardar",str(ex),parent=self)

    def load(self):
        p = filedialog.askopenfilename(parent=self,filetypes=[("Montaje","*.json")])
        if p:
            try:
                items,r = project(json.loads(Path(p).read_text(encoding="utf8")))
            except Exception as ex:
                return messagebox.showerror("Montaje",str(ex),parent=self)
            self.remember()
            self.clips,self.recipe,self.sel,self.pos = items,r,0,items[0].start if items else 0
            self.sync()
            self.refresh()

    def start(self,preview,near=False,send=False):
        if self.busy:
            return
        self.change_local()
        if not self.change():
            return
        if not self.clip:
            return self.add()
        dest = self.preview if preview else filedialog.asksaveasfilename(parent=self,defaultextension=".mp4",filetypes=OUTPUTS,initialfile="mosh")
        if not dest:
            return
        self.view(False)
        self.busy = True
        clips,r,_,_ = self.snapshot()
        if preview:
            if r.mode!=STUDIO:
                r.width = min(r.width or 640,640)
            r.audio = False
        q = queue.Queue()
        cancel = threading.Event()
        dlg = tk.Toplevel(self,bg=T.PANEL,padx=15,pady=12)
        dlg.title("Datamosh")
        dlg.transient(self)
        dlg.geometry(f"430x135+{self.winfo_rootx()+240}+{self.winfo_rooty()+180}")
        dlg.grab_set()
        label = text(row(dlg),"Preparando…")
        progress = ttk.Progressbar(dlg,mode="indeterminate")
        progress.pack(fill="x",pady=8)
        progress.start()
        btn(row(dlg),"Cancelar",cancel.set)
        dlg.protocol("WM_DELETE_WINDOW",cancel.set)
        def worker():
            try:
                q.put(render(clips,r,dest,q.put,cancel))
            except Exception as ex:
                q.put(ex)
        def receive():
            while not q.empty():
                val = q.get()
                if isinstance(val,str):
                    label.configure(text=val)
                    continue
                progress.stop()
                dlg.destroy()
                self.busy = False
                if isinstance(val,Exception):
                    self.note(str(val))
                    if not isinstance(val,InterruptedError):
                        messagebox.showerror("Datamosh",str(val),parent=self)
                else:
                    n = sum(v[2] for v in val)
                    if preview:
                        self.output_lengths = [v[2] for v in val[-len(clips):]]
                        if len(val)>len(clips):
                            self.output_lengths[0] += val[0][2]
                        self.film_key = None
                        self.valid = True
                        self.view(True)
                        self.play_join() if near else self.play()
                    elif send:
                        self.master.open_video(str(dest))
                        self.master.lift()
                    self.note(f"{n} cuadros · eliminados: {sum(v[1] for v in val)} · "+
                              ("Vista previa sin audio · "+("resolución de salida" if r.mode==STUDIO else "hasta 640 px") if preview else str(dest)))
                return
            self.after(65,receive)
        threading.Thread(target=worker,daemon=True).start()
        receive()

    def close(self):
        if not self.busy:
            self.stop()
            if self.cap is not None:
                self.cap.release()
            self.temp.cleanup()
            self.destroy()
