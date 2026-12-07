"""7-Zip Splitter Studio — offline multilingual desktop interface."""
import json
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import sys

from engine import Engine, Problem, find_7zip, volume_bytes
from languages import LANGUAGES, load_extra

try:
    import psutil
except ImportError:
    psutil = None

APP = "7-Zip Splitter Studio"
APP_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
CONFIG_DIR = Path(os.environ.get("APPDATA") or (Path.home() / ".config")) / "7ZipSplitterStudio"
BG, CARD, FIELD, BORDER = "#0B1220", "#131E30", "#1B2A40", "#293C55"
TEXT, MUTED, BLUE, GREEN, RED = "#F1F5F9", "#9FB0C7", "#3B82F6", "#34D399", "#F87171"

def read_settings():
    try:
        data = json.loads((CONFIG_DIR / "settings.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.engine = None
        self.process = None
        self.busy = False
        self.status_key = "ready"
        self.percent = 0
        self.translated = []
        self.controls = []
        self.settings = read_settings()
        try: load_extra(APP_DIR / "locale_extra.json")
        except (OSError, ValueError, AttributeError) as e:
            self.events.put(("log", f"Language file: {e}"))
        language = self.settings.get("language", "English")
        if language not in LANGUAGES: language = "English"
        self.language = tk.StringVar(value=language)
        self.source = tk.StringVar()
        self.output = tk.StringVar()
        self.volume = tk.StringVar(value="45")
        self.auto = tk.BooleanVar(value=True)
        self.status = tk.StringVar()
        self.estimate = tk.StringVar(value="—")
        self.total_cpu = tk.StringVar(value="—")
        self.zip_cpu = tk.StringVar(value="—")
        self.engine_path = tk.StringVar()
        self.progress_text = tk.StringVar(value="0%")
        root.title(APP)
        root.configure(bg=BG)
        root.geometry("1080x800")
        root.minsize(900, 730)
        if sys.platform == "win32":
            root.option_add("*Font", "{Segoe UI} 10")
        else:
            root.option_add("*Font", "Arial 10")
        try: root.iconbitmap(str(Path(getattr(sys, "_MEIPASS", APP_DIR)) / "app.ico"))
        except tk.TclError: pass
        self.style()
        self.layout()
        self.retranslate()
        self.volume.trace_add("write", lambda *_: self.update_estimate())
        self.source.trace_add("write", lambda *_: self.update_estimate())
        if psutil: psutil.cpu_percent(None)
        root.after(100, self.poll)
        root.after(1000, self.monitor)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def t(self, key):
        return LANGUAGES[self.language.get()].get(key, LANGUAGES["English"].get(key, key))

    def style(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD,
                    foreground=TEXT, arrowcolor=TEXT, bordercolor=BORDER, padding=7)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)], selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        for name, color, height in (("Blue", BLUE, 12), ("Green", GREEN, 9)):
            s.configure(name + ".Horizontal.TProgressbar", background=color, troughcolor=FIELD, bordercolor=FIELD, lightcolor=color, darkcolor=color, thickness=height)

    def label(self, parent, key=None, text=None, fg=MUTED, font=None, variable=None, **kwargs):
        w = tk.Label(parent, text=text or "", textvariable=variable, bg=parent.cget("bg"), fg=fg, font=font, **kwargs)
        if key: self.translated.append((w, key))
        return w

    def button(self, parent, key, callback, color=FIELD, disable=True):
        btn = tk.Button(parent, command=callback, bg=color, fg=TEXT, activebackground=BORDER,
                        activeforeground=TEXT, relief="flat", bd=0, padx=14, pady=10,
                        cursor="hand2", disabledforeground=MUTED, wraplength=180)
        self.translated.append((btn, key))
        if disable: self.controls.append(btn)
        return btn

    def card(self, parent):
        return tk.Frame(parent, bg=CARD, padx=20, pady=17, highlightbackground=BORDER, highlightthickness=1)

    def entry(self, parent, var):
        w = tk.Entry(parent, textvariable=var, bg=FIELD, fg=TEXT, insertbackground=TEXT,
                     disabledbackground=FIELD, disabledforeground=MUTED,
                     relief="flat", highlightthickness=1, highlightbackground=BORDER, highlightcolor=BLUE)
        self.controls.append(w)
        return w

    def layout(self):
        root = self.root
        header = tk.Frame(root, bg=BG, padx=24, pady=18)
        header.pack(fill="x")
        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", fill="x", expand=True)
        self.label(brand, text="7Z  /  SPLITTER STUDIO", fg=TEXT, font=("Arial", 21, "bold")).pack(anchor="w")
        self.label(brand, "subtitle", wraplength=560, justify="left").pack(anchor="w", pady=(4,0))
        lang = tk.Frame(header, bg=BG)
        lang.pack(side="right")
        self.label(lang, text="LANGUAGE  /  اللغة", fg=MUTED, font=("Arial", 9)).pack(anchor="w")
        combo = ttk.Combobox(lang, state="readonly", textvariable=self.language, values=list(LANGUAGES), width=19)
        combo.pack(pady=(5,0))
        combo.bind("<<ComboboxSelected>>", self.change_language)
        main = tk.Frame(root, bg=BG, padx=24)
        main.pack(fill="both", expand=True)
        main.grid_columnconfigure(0, weight=3, minsize=415)
        main.grid_columnconfigure(1, weight=2, minsize=295)
        main.grid_rowconfigure(1, weight=1)
        left = self.card(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,9))
        right = self.card(main)
        right.grid(row=0, column=1, sticky="nsew", padx=(9,0))
        self.label(left,"workspace",fg=TEXT,font=("Arial",14,"bold")).pack(anchor="w")
        self.label(left,"source").pack(anchor="w", pady=(13,3))
        r = tk.Frame(left,bg=CARD); r.pack(fill="x")
        self.entry(r,self.source).pack(side="top",fill="x",ipady=9)
        actions=tk.Frame(left,bg=CARD); actions.pack(fill="x",pady=(6,0))
        self.button(actions,"file",lambda:self.choose(False)).pack(side="left",fill="x",expand=True,padx=(0,3))
        self.button(actions,"folder",lambda:self.choose(True)).pack(side="left",fill="x",expand=True,padx=(3,0))
        self.label(left,"output").pack(anchor="w",pady=(12,3))
        r=tk.Frame(left,bg=CARD);r.pack(fill="x")
        self.entry(r,self.output).pack(side="left",fill="x",expand=True,ipady=9)
        self.button(r,"browse",self.choose_output).pack(side="right",padx=(6,0))
        r=tk.Frame(left,bg=CARD);r.pack(fill="x",pady=(12,0))
        self.label(r,"volume").pack(side="left")
        vol_entry=self.entry(r,self.volume);vol_entry.configure(width=11);vol_entry.pack(side="right",ipady=7)
        self.label(left,variable=self.estimate, fg=GREEN, wraplength=395, justify="left").pack(anchor="w",pady=(6,0))
        check=tk.Checkbutton(left,variable=self.auto,bg=CARD,fg=TEXT,selectcolor=FIELD,
                             activebackground=CARD,activeforeground=TEXT,wraplength=395,justify="left")
        self.translated.append((check,"auto"));self.controls.append(check)
        check.pack(anchor="w",pady=(7,5))
        r=tk.Frame(left,bg=CARD);r.pack(fill="x")
        self.button(r,"split",self.start,BLUE).pack(side="left",fill="both",expand=True,padx=(0,3))
        self.button(r,"verify",self.verify,FIELD).pack(side="left",fill="both",expand=True,padx=(3,0))
        self.label(right,"monitor",fg=TEXT,font=("Arial",14,"bold")).pack(anchor="w")
        self.status_label=self.label(right,variable=self.status,fg=GREEN,font=("Arial",13,"bold"),wraplength=300,justify="left")
        self.status_label.pack(anchor="w",pady=(14,8))
        self.label(right,"progress",wraplength=300).pack(anchor="w")
        self.label(right,variable=self.progress_text,fg=TEXT,font=("Arial",27,"bold")).pack(anchor="w",pady=(2,4))
        self.progress=ttk.Progressbar(right,maximum=100,style="Blue.Horizontal.TProgressbar")
        self.progress.pack(fill="x")
        for key,var in (("system",self.total_cpu),("process",self.zip_cpu)):
            self.label(right,key,wraplength=300,justify="left").pack(anchor="w",pady=(15,0))
            self.label(right,variable=var,fg=TEXT,font=("Arial",17,"bold"),wraplength=300).pack(anchor="w",pady=(0,4))
            bar=ttk.Progressbar(right,maximum=100,style="Green.Horizontal.TProgressbar")
            bar.pack(fill="x")
            if key=="system":self.cpu_bar=bar
            else:self.zip_bar=bar
        self.cancel_btn=self.button(right,"cancel",self.cancel,disable=False)
        self.cancel_btn.pack(fill="x",pady=(14,0));self.cancel_btn.config(state="disabled")
        logs=self.card(main);logs.grid(row=1,column=0,columnspan=2,sticky="nsew",pady=(16,0))
        top=tk.Frame(logs,bg=CARD);top.pack(fill="x")
        self.label(top,"log",fg=TEXT,font=("Arial",13,"bold")).pack(side="left")
        self.button(top,"save",self.save,disable=False).pack(side="right")
        r=tk.Frame(logs,bg=CARD);r.pack(fill="both",expand=True,pady=(8,0))
        scroll=ttk.Scrollbar(r);scroll.pack(side="right",fill="y")
        self.log=tk.Text(r,bg="#080F1B",fg="#BCD1E7",insertbackground=TEXT,
                         font=("Consolas" if os.name=="nt" else "Courier",10),height=5,
                         wrap="word",relief="flat",padx=10,pady=8,yscrollcommand=scroll.set,state="disabled")
        self.log.pack(fill="both",expand=True);scroll.config(command=self.log.yview)
        self.label(root,variable=self.engine_path,fg=MUTED,anchor="w",wraplength=850,justify="left").pack(fill="x",padx=24,pady=10)
        self.engine_path.set("7-Zip  /  "+(find_7zip() or self.t("missing")))

    def change_language(self, _=None):
        self.retranslate()
        try:
            CONFIG_DIR.mkdir(parents=True,exist_ok=True)
            (CONFIG_DIR/"settings.json").write_text(json.dumps({"language":self.language.get()},ensure_ascii=False),encoding="utf-8")
        except OSError as e: self.append(str(e))

    def retranslate(self):
        rtl = self.language.get() in {"العربية","فارسی","עברית","اردو"}
        for widget,key in self.translated:
            widget.configure(text=self.t(key))
            if isinstance(widget,(tk.Label,tk.Checkbutton)):
                widget.configure(justify="right" if rtl else "left")
        self.set_status(self.status_key)
        self.update_estimate()
        self.engine_path.set("7-Zip  /  "+(find_7zip() or self.t("missing")))
        if not psutil: self.total_cpu.set(self.t("no_cpu"));self.zip_cpu.set("—")

    def choose(self,folder):
        path=(filedialog.askdirectory if folder else filedialog.askopenfilename)(title=self.t("source"))
        if path:self.source.set(path);self.output.set(str(Path(path).parent))

    def choose_output(self):
        path=filedialog.askdirectory(title=self.t("output"))
        if path:self.output.set(path)

    def update_estimate(self):
        try:
            path=Path(self.source.get())
            if not self.source.get() or not path.is_file():
                self.estimate.set("—");return
            total=path.stat().st_size
            size=volume_bytes(self.volume.get())
            count=max(1,(total+size-1)//size)
            self.estimate.set(f"{total/1e9:,.2f} GB  ·  {self.t('expected')}: {count}")
        except (OSError,Problem):self.estimate.set("—")

    def append(self,text):
        self.log.config(state="normal")
        self.log.insert("end",str(text)+"\n")
        # Keep the UI responsive even if a huge archive contains many entries.
        lines=int(self.log.index("end-1c").split(".")[0])
        if lines>6000:self.log.delete("1.0","1001.0")
        self.log.see("end");self.log.config(state="disabled")

    def set_status(self,key):
        self.status_key=key
        self.status.set(self.t(key))
        color=RED if key=="failed" else MUTED if key=="canceled" else GREEN if key in ("passed","ready") else TEXT
        self.status_label.configure(fg=color)

    def set_busy(self,busy):
        self.busy=busy
        for w in self.controls:w.config(state="disabled" if busy else "normal")
        self.cancel_btn.config(state="normal" if busy else "disabled")

    def launch(self,kind,args):
        if self.busy:return
        exe=find_7zip()
        if not exe:return messagebox.showerror(APP,self.t("missing"))
        self.set_busy(True)
        self.percent=0;self.progress["value"]=0;self.progress_text.set("0%")
        self.set_status("splitting" if kind=="split" else "testing")
        self.engine=Engine(lambda kind,val:self.events.put((kind,val)))
        engine=self.engine
        def task():
            try:
                if kind=="split":
                    result=engine.split(exe,*args)
                    key="passed" if args[-1] else "created"
                else:
                    result=engine.verify(exe,*args)
                    key="passed"
                self.events.put(("result",(key,str(result))))
            except Problem as e:self.events.put(("result",(e.key,e.detail)))
            except Exception as e:self.events.put(("result",("failed",str(e))))
        threading.Thread(target=task,daemon=True).start()

    def start(self):
        try:
            amount=volume_bytes(self.volume.get())
            if not self.source.get().strip() or not self.output.get().strip():raise Problem("invalid")
        except Problem as e:return messagebox.showerror(APP,self.t(e.key))
        self.launch("split",(self.source.get(),self.output.get(),amount,self.auto.get()))

    def verify(self):
        path=filedialog.askopenfilename(title=self.t("choose_archive"),filetypes=[("7-Zip / ZIP","*.7z.001 *.7z *.zip"),("*","*")])
        if path:self.launch("verify",(path,))

    def cancel(self):
        if self.busy and messagebox.askyesno(APP,self.t("confirm_cancel")):
            self.cancel_btn.config(state="disabled");self.engine.stop()

    def poll(self):
        for _ in range(200):
            try:kind,val=self.events.get_nowait()
            except queue.Empty:break
            if kind=="log":self.append(val)
            elif kind=="phase":
                self.set_status(val);self.progress["value"]=0;self.progress_text.set("0%")
                self.append(time.strftime("[%H:%M:%S] ")+self.t(val))
            elif kind=="progress":self.progress["value"]=val;self.progress_text.set(f"{val}%")
            elif kind=="result":
                key,detail=val
                self.set_status(key);self.set_busy(False)
                self.append(self.t(key)+(f"\n{detail}" if detail else ""))
                if key in ("passed","created"):
                    self.progress["value"]=100;self.progress_text.set("100%")
                elif key!="canceled":messagebox.showerror(APP,self.t(key)+(f"\n{detail}" if detail else ""))
        self.root.after(100,self.poll)

    def monitor(self):
        if psutil:
            try:
                value=psutil.cpu_percent(None)
                self.total_cpu.set(f"{value:.1f}%");self.cpu_bar["value"]=value
                pid=self.engine.pid() if self.engine else None
                if pid is None:
                    self.process=None;self.zip_cpu.set(self.t("idle"));self.zip_bar["value"]=0
                elif self.process is None or self.process.pid!=pid:
                    self.process=psutil.Process(pid);self.process.cpu_percent(None)
                    self.zip_cpu.set(self.t("measuring"));self.zip_bar["value"]=0
                else:
                    value=self.process.cpu_percent(None)/(psutil.cpu_count(logical=True) or 1)
                    self.zip_cpu.set(f"{value:.1f}%");self.zip_bar["value"]=max(0,min(100,value))
            except (psutil.Error,OSError):
                self.process=None;self.zip_cpu.set("—");self.zip_bar["value"]=0
        self.root.after(1000,self.monitor)

    def save(self):
        path=filedialog.asksaveasfilename(title=self.t("save"),defaultextension=".txt",initialfile="7zip_test.log.txt")
        if path:
            try:Path(path).write_text(self.log.get("1.0","end-1c"),encoding="utf-8")
            except OSError as e:messagebox.showerror(APP,str(e))

    def close(self):
        if self.busy:messagebox.showwarning(APP,self.t("busy"))
        else:self.root.destroy()

if __name__=="__main__":
    root=tk.Tk()
    App(root)
    root.mainloop()
