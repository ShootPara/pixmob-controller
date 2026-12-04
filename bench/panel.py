"""PixMob lighting desk for a USB-connected Flipper Zero."""
import argparse
import colorsys
import math
import time
import tkinter as tk
from queue import Empty
from tkinter import font, simpledialog

from .flipper import available_ports
from .panel_controller import PanelController
from .panel_cues import BLACK, dim


BG = "#171a1b"
PANEL = "#232728"
TILE = "#303637"
LINE = "#42494a"
TEXT = "#f6f1e8"
MUTED = "#b2b9b5"
ACCENT = "#ffab72"
DISPLAY = "Segoe UI"
MONO = "Consolas"
LABELS = {"solid":"Solid color", "fade_in":"Fade in", "fade_out":"Fade out",
          "strobe":"Strobe", "demo":"Demo", "off":"OFF"}


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def label(parent, text, size, color=TEXT, weight="normal", mono=False, **kwargs):
    return tk.Label(parent, text=text, font=(MONO if mono else DISPLAY, size, weight),
                    fg=color, bg=parent["bg"], anchor="w", **kwargs)


def color_wheel(size):
    center = (size-1)/2
    data = bytearray()
    background = (35,39,40)
    for y in range(size):
        for x in range(size):
            dx, dy = x-center, center-y
            sat = math.hypot(dx,dy)/center
            if sat > 1:
                data.extend(background)
            else:
                hue = math.atan2(dy,dx)/(2*math.pi) % 1
                rgb = colorsys.hsv_to_rgb(hue,sat,1)
                data.extend(round(v*255) for v in rgb)
    return tk.PhotoImage(data=f"P6\n{size} {size}\n255\n".encode()+data, format="PPM")


class CueButton(tk.Canvas):
    """Large keyboard-accessible cue control with its waveform drawn on the face."""
    def __init__(self, parent, mode, detail, command):
        super().__init__(parent, bg=PANEL, highlightthickness=0, borderwidth=0,
                         width=155, height=87 if mode not in ("demo","off") else 55,
                         takefocus=True, cursor="hand2")
        self.mode, self.detail, self.command = mode, detail, command
        self.hover = self.focused = self.running = False
        self.bind("<Configure>", lambda e: self.draw())
        for event, prop, val in (("<Enter>","hover",True),("<Leave>","hover",False),
                                 ("<FocusIn>","focused",True),("<FocusOut>","focused",False)):
            self.bind(event, lambda e,p=prop,v=val: self.flag(p,v))
        self.bind("<ButtonPress-1>", lambda e: self.focus_set())
        self.bind("<ButtonRelease-1>", lambda e: self.invoke()
                  if 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height() else None)
        self.bind("<Return>",lambda e: self.invoke())
        self.bind("<space>",lambda e: self.invoke())

    def flag(self, prop, value):
        setattr(self,prop,value)
        self.draw()

    def invoke(self):
        self.command(self.mode)

    def draw(self):
        self.delete("all")
        w,h = self.winfo_width(),self.winfo_height()
        mode = self.mode
        fill = {"demo":"#f5af80","off":"#362e2c"}.get(mode,TILE)
        ink = "#251e18" if mode == "demo" else TEXT
        secondary = "#553b2e" if mode == "demo" else MUTED
        if self.hover:
            fill = {"demo":"#ffc499","off":"#4d3731"}.get(mode,"#3b4242")
        edge = ACCENT if self.running or self.focused else {"off":"#725448","demo":fill}.get(mode,LINE)
        self.create_rectangle(1,1,w-2,h-2,fill=fill,outline=edge,width=2 if self.focused or self.running else 1)
        if mode in ("demo","off"):
            if mode == "demo":
                self.create_polygon(19,h/2-7,19,h/2+7,30,h/2,fill=ink)
            else:
                self.create_rectangle(18,h/2-5,28,h/2+5,fill=ACCENT,outline="")
            self.create_text(42,h/2,anchor="w",font=(DISPLAY,15,"bold"),fill=ink,text=LABELS[mode])
            self.create_text(w-15,h/2,anchor="e",font=(MONO,10),fill=secondary,text=self.detail)
            return
        x,y=16,20
        points={"solid":(0,1,32,1),"fade_in":(0,7,6,7,24,-6,32,-6),
                "fade_out":(0,-6,8,-6,26,7,32,7),
                "strobe":(0,7,0,-6,7,-6,7,7,15,7,15,-6,22,-6,22,7,31,7)}[mode]
        self.create_line(*[v+(x if i%2==0 else y) for i,v in enumerate(points)],
                         fill=ACCENT,width=2,joinstyle="round")
        self.create_text(15,h-36,anchor="w",font=(DISPLAY,16,"bold"),fill=ink,text=LABELS[mode])
        self.create_text(16,h-15,anchor="w",font=(DISPLAY,10),fill=secondary,text=self.detail)


class Panel:
    def __init__(self, root, port=None):
        global DISPLAY, MONO
        families = set(font.families(root))
        DISPLAY = next((f for f in ("Inter", "Instrument Sans", "Segoe UI") if f in families), DISPLAY)
        MONO = next((f for f in ("IBM Plex Mono","Consolas") if f in families), MONO)
        self.root = root
        root.title("PixMob · Lighting desk")
        root.geometry("875x623")
        root.minsize(755,592)
        root.configure(bg=BG)
        self.rgb = (255, 80, 32)
        self.hue, self.saturation, _ = colorsys.rgb_to_hsv(*(v/255 for v in self.rgb))
        self.intensity = tk.IntVar(value=100)
        self.connected = False
        self.closing = False
        self.mode = None
        self.demo_start = None
        self.port = port
        self.controller = PanelController(port)

        header = tk.Frame(root,bg=BG)
        header.pack(fill="x",padx=26,pady=(20,17))
        brand = tk.Canvas(header,bg=BG,highlightthickness=0,width=36,height=36)
        brand.pack(side="left",padx=(0,11))
        for x,y in ((3,3),(19,3),(3,19),(19,19)):
            brand.create_oval(x,y,x+13,y+13,outline="",fill=ACCENT)
        label(header,"PixMob",23,weight="bold").pack(side="left")
        label(header,"/  Lighting desk",14,MUTED).pack(side="left",padx=12)
        self.connection = tk.Button(header,text="Connecting…",command=self.reconnect,
                                    font=(MONO,10),bg=PANEL,fg=MUTED,activebackground=TILE,
                                    activeforeground=TEXT,relief="flat",borderwidth=0,padx=12,pady=7)
        self.connection.pack(side="right")
        body=tk.Frame(root,bg=BG)
        body.pack(fill="both",expand=True,padx=26)
        body.columnconfigure(0,weight=4,uniform="bank")
        body.columnconfigure(1,weight=5,uniform="bank")
        body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=PANEL,padx=20,pady=15)
        left.grid(row=0,column=0,sticky="nsew",padx=(0,6))
        right=tk.Frame(body,bg=PANEL,padx=16,pady=15)
        right.grid(row=0,column=1,sticky="nsew",padx=(6,0))
        top=tk.Frame(left,bg=PANEL)
        top.pack(fill="x")
        label(top,"Color",17,weight="bold").pack(side="left")
        self.hexlabel=label(top,"",10,MUTED,mono=True)
        self.hexlabel.pack(side="right")
        self.wheel_size=196
        self.wheel=tk.Canvas(left,bg=PANEL,width=218,height=218,highlightthickness=0,cursor="crosshair")
        self.wheel.pack(pady=(6,0))
        self.wheel_image=color_wheel(self.wheel_size)
        self.wheel.create_image(109,109,image=self.wheel_image)
        self.wheel.bind("<Button-1>",self.pick)
        self.wheel.bind("<B1-Motion>",self.pick)
        self.wheel.bind("<ButtonRelease-1>",lambda e:self.commit_color())
        swatches=tk.Frame(left,bg=PANEL)
        swatches.pack(pady=(3,14))
        for name, rgb in (("Red",(255,0,0)),("Amber",(255,136,0)),("Green",(0,255,32)),
                          ("Cyan",(0,224,255)),("Blue",(0,40,255)),("Pink",(255,0,130)),("White",(255,255,255))):
            dot=tk.Canvas(swatches,bg=PANEL,width=28,height=28,highlightthickness=0,
                          cursor="hand2",takefocus=True)
            dot.pack(side="left",padx=1)
            dot.create_oval(4,4,24,24,fill=hex_color(rgb),outline=LINE)
            for event in ("<Button-1>","<Return>","<space>"):
                dot.bind(event,lambda e,c=rgb:self.preset(c))
            dot.bind("<FocusIn>",lambda e:e.widget.configure(bg=LINE))
            dot.bind("<FocusOut>",lambda e:e.widget.configure(bg=PANEL))
        tk.Frame(left,bg=LINE,height=1).pack(fill="x",pady=(0,12))
        level=tk.Frame(left,bg=PANEL)
        level.pack(fill="x")
        label(level,"Intensity",15,weight="bold").pack(side="left")
        self.percent=label(level,"100%",13,ACCENT,mono=True)
        self.percent.pack(side="right")
        self.slider=tk.Canvas(left,bg=PANEL,height=40,width=180,highlightthickness=0,
                              cursor="hand2",takefocus=True)
        self.slider.pack(fill="x",pady=(6,0))
        self.slider.bind("<Configure>",lambda e:self.draw_slider())
        self.slider.bind("<Button-1>",self.drag_level)
        self.slider.bind("<B1-Motion>",self.drag_level)
        self.slider.bind("<ButtonRelease-1>",lambda e:self.commit_color())
        self.slider.bind("<KeyPress>",self.level_key)
        self.slider.bind("<KeyRelease>",lambda e:self.commit_color() if e.keysym in
                         ("Left","Right","Home","End","Up","Down") else None)
        for event in ("<FocusIn>","<FocusOut>"):
            self.slider.bind(event, lambda e:self.draw_slider())
        label(right,"Playback",17,weight="bold").pack(anchor="w",pady=(0,10))
        pads=tk.Frame(right,bg=PANEL)
        pads.pack(fill="both",expand=True)
        self.buttons={}
        for col in (0,1):
            pads.columnconfigure(col,weight=1,uniform="pair")
        for i,(mode,detail) in enumerate((("solid","Hold selected color"),("strobe","2 Hz bursts"),
                                          ("fade_in","Rise and hold"),("fade_out","Fade to dark"),
                                          ("demo","60 s"),("off","Esc"))):
            btn=CueButton(pads,mode,detail,self.send)
            self.buttons[mode]=btn
            row=i//2 if i<4 else i-2
            pads.rowconfigure(row,weight=2 if i<4 else 1)
            btn.grid(row=row,column=i%2 if i<4 else 0,columnspan=1 if i<4 else 2,
                     sticky="nsew",padx=((0,4) if i%2==0 else (4,0)) if i<4 else 0,
                     pady=(0,8 if i<5 else 0))
        footer=tk.Frame(root,bg=BG)
        footer.pack(fill="x",padx=26,pady=(13,16))
        self.status=label(footer,"Opening the Flipper USB connection…",10,MUTED,
                          wraplength=625,justify="left")
        self.status.pack(side="left",fill="x",expand=True)
        label(footer,"915.000 MHz",10,MUTED,mono=True).pack(side="right")
        self.preview()
        root.bind("<Escape>",lambda e:self.send("off"))
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(50,self.poll)

    def reconnect(self):
        if not self.connected and not self.closing:
            ports = available_ports()
            if len(ports) > 1:
                requested = simpledialog.askstring(
                    "Select a Flipper", f"Enter a USB port: {', '.join(ports)}", parent=self.root,
                )
                if requested is None:
                    return
                matches = [port for port in ports if port.casefold() == requested.strip().casefold()]
                if not matches:
                    self.status.configure(text="Choose one of the listed USB ports.")
                    return
                self.port = matches[0]
            elif len(ports) == 1:
                self.port = ports[0]
            self.controller.connect(self.port)
            self.status.configure(text="Looking for the Flipper…")

    def preview(self,*args):
        self.percent.configure(text=f"{self.intensity.get()}%")
        self.draw_slider()
        self.hexlabel.configure(text=hex_color(self.rgb).upper())
        self.wheel.delete("selector")
        angle=self.hue*2*math.pi
        r=self.saturation*(self.wheel_size-1)/2
        x,y=109+r*math.cos(angle),109-r*math.sin(angle)
        for size,color,width in ((8,"#161717",3),(7,"#ffffff",2)):
            self.wheel.create_oval(x-size,y-size,x+size,y+size,outline=color,width=width,tags="selector")

    def draw_slider(self):
        slider=self.slider
        end=max(13,slider.winfo_width()-11)
        x=11+(end-11)*self.intensity.get()/100
        slider.delete("all")
        slider.create_line(11,17,end,17,width=5,fill=LINE,capstyle="round")
        slider.create_line(11,17,x,17,width=5,fill=ACCENT,capstyle="round")
        for i in range(5):
            tx=11+(end-11)*i/4
            slider.create_line(tx,29,tx,33,fill=MUTED)
        slider.create_oval(x-8,9,x+8,25,fill=TEXT,
                           outline=ACCENT if slider.focus_get() is slider else BG,width=2)

    def drag_level(self,event):
        self.slider.focus_set()
        fraction=(event.x-11)/max(1,self.slider.winfo_width()-22)
        self.intensity.set(round(max(0,min(1,fraction))*100))
        self.preview()

    def level_key(self,event):
        level=self.intensity.get()
        updates={"Left":level-1,"Down":level-1,"Right":level+1,"Up":level+1,"Home":0,"End":100}
        if event.keysym in updates:
            self.intensity.set(max(0,min(100,updates[event.keysym])))
            self.preview()

    def pick(self,event):
        dx,dy=event.x-109,109-event.y
        self.hue=math.atan2(dy,dx)/(2*math.pi)%1
        self.saturation=min(1,math.hypot(dx,dy)/((self.wheel_size-1)/2))
        self.rgb=tuple(round(v*255) for v in colorsys.hsv_to_rgb(self.hue,self.saturation,1))
        self.preview()

    def preset(self,rgb):
        self.rgb=rgb
        self.hue,self.saturation,_=colorsys.rgb_to_hsv(*(v/255 for v in rgb))
        self.preview()
        self.commit_color()

    def commit_color(self):
        self.send("strobe" if self.mode=="strobe" else "solid")

    def send(self,mode):
        if self.closing:
            return
        rgb=dim((255,255,255) if mode=="demo" else self.rgb,self.intensity.get())
        self.controller.submit(mode,rgb if mode!="off" else BLACK)
        self.status.configure(text=f"{LABELS[mode]} requested…")

    def close(self):
        self.closing=True
        self.status.configure(text="Closing the lighting desk…")
        self.controller.close()

    def select(self,mode):
        self.mode=mode
        for name,btn in self.buttons.items():
            btn.flag("running",name==mode)

    def poll(self):
        while True:
            try:
                event,data=self.controller.events.get_nowait()
            except Empty:
                break
            if event=="closed":
                self.root.destroy()
                return
            if event=="connected":
                self.connected=True
                self.connection.configure(text=f"●  Flipper  /  {data}",fg="#afe7b1")
                self.status.configure(text="Ready")
            elif event=="error":
                self.connected=False
                self.demo_start=None
                self.select(None)
                self.connection.configure(text="Reconnect Flipper",fg=ACCENT)
                self.status.configure(text=data.split("\n")[0][:120])
            else:
                mode,rgb=data
                self.demo_start=None
                if event=="sending":
                    self.status.configure(text=f"Preparing {LABELS[mode].lower()}…")
                elif event=="playing":
                    self.select(mode)
                    self.status.configure(text=f"Playing {LABELS[mode].lower()}")
                    if mode=="demo":
                        self.demo_start=time.monotonic()
                elif event=="sent":
                    dark=mode in ("off","fade_out","demo") or rgb==BLACK
                    self.select("off" if dark else "solid")
                    self.status.configure(text="Output off" if dark else f"Holding {hex_color(rgb).upper()}")
        if self.demo_start is not None:
            seconds=min(60,int(time.monotonic()-self.demo_start))
            passage = "   ·   Group 0 red / Group 1 blue" if 32 <= seconds < 38 else ""
            self.status.configure(text=f"Demo playing   {seconds // 60}:{seconds % 60:02d} / 1:00{passage}")
        self.root.after(75,self.poll)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="USB serial port when multiple Flippers are connected")
    args = parser.parse_args(argv)
    root=tk.Tk()
    Panel(root, args.port)
    root.mainloop()


if __name__=="__main__":
    main()
