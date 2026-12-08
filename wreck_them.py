"""Wreck them!: глитч картинки через MP3. Окно на Tkinter, всё в одном файле."""
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from PIL import Image, ImageTk

SR = 16000
PREVIEW = 460


def get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
    raise RuntimeError("ffmpeg не найден. Установи: pip install imageio-ffmpeg")


def run_ffmpeg(ffmpeg, args, data):
    flags = 0x08000000 if os.name == "nt" else 0  # без чёрного окна на Windows
    p = subprocess.run([ffmpeg, "-loglevel", "error", "-y"] + args, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       creationflags=flags)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode(errors="ignore"))
    return p.stdout


# ---------- Эффекты (длина не меняется) ----------
def fx_echo(a, r):
    x = a.astype(np.float32) - 128
    d = int(r.integers(500, 6000))
    o = x.copy()
    o[d:] += 0.6 * x[:-d]
    return np.clip(o + 128, 0, 255).astype(np.uint8)


def fx_reverse(a, r):
    a = a.copy()
    n = len(a)
    s = int(r.integers(0, n // 2))
    e = s + int(r.integers(n // 20, n // 4))
    a[s:e] = a[s:e][::-1]
    return a


def fx_distort(a, r):
    x = (a.astype(np.float32) - 128) / 128
    x = np.tanh(x * float(r.uniform(2, 5)))
    return np.clip(x * 127 + 128, 0, 255).astype(np.uint8)


def fx_silence(a, r):
    a = a.copy()
    n = len(a)
    s = int(r.integers(0, n - n // 10))
    a[s:s + int(r.integers(n // 50, n // 10))] = 128
    return a


def fx_shuffle(a, r):
    a = a.copy()
    n = len(a)
    L = int(r.integers(n // 30, n // 8))
    i, j = int(r.integers(0, n - L)), int(r.integers(0, n - L))
    t = a[i:i + L].copy()
    a[i:i + L] = a[j:j + L]
    a[j:j + L] = t
    return a


def fx_speed(a, r):
    a = a.copy()
    n = len(a)
    s = int(r.integers(0, n // 2))
    L = int(r.integers(n // 20, n // 4))
    seg = a[s:s + L]
    idx = np.clip((np.arange(len(seg)) * float(r.uniform(0.5, 2.0))).astype(int), 0, len(seg) - 1)
    a[s:s + L] = seg[idx]
    return a


def fx_noise(a, r):
    return np.clip(a.astype(np.int16) + r.integers(-25, 25, len(a)), 0, 255).astype(np.uint8)


EFFECTS = {
    "Эхо": fx_echo, "Реверс куска": fx_reverse, "Дисторшн": fx_distort,
    "Тишина": fx_silence, "Обмен кусков": fx_shuffle,
    "Смена скорости": fx_speed, "Шум": fx_noise,
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Wreck them!")
        self.minsize(900, 560)
        self.img = None
        self.src_data = None
        self.out_data = None
        self.size_wh = (0, 0)
        self.q = queue.Queue()
        self.busy = False
        self._photos = {}
        self._build_ui()
        self.after(100, self._poll)

    # ---------- UI ----------
    def _build_ui(self):
        left = ttk.Frame(self, padding=12)
        left.pack(side="left", fill="y")
        right = ttk.Frame(self, padding=12)
        right.pack(side="left", fill="both", expand=True)

        ttk.Button(left, text="Открыть картинку…", command=self.open_image).pack(fill="x")

        self.mode = tk.StringVar(value="gray")
        f = ttk.LabelFrame(left, text="Режим", padding=6)
        f.pack(fill="x", pady=(10, 0))
        ttk.Radiobutton(f, text="Градации серого", variable=self.mode, value="gray",
                        command=self.prepare).pack(anchor="w")
        ttk.Radiobutton(f, text="Цвет (planar RGB)", variable=self.mode, value="color",
                        command=self.prepare).pack(anchor="w")

        self.size = self._slider(left, "Размер (px по большей стороне)", 128, 1024, 512, 64, self.prepare)
        self.bitrate = self._slider(left, "Битрейт MP3 (kbps)", 8, 64, 8, 8)
        self.iters = self._slider(left, "Кругов", 1, 10, 2, 1)

        f = ttk.LabelFrame(left, text="Эффекты", padding=6)
        f.pack(fill="x", pady=(10, 0))
        self.fx_vars = {}
        for i, name in enumerate(EFFECTS):
            v = tk.BooleanVar(value=name in ("Реверс куска", "Обмен кусков"))
            self.fx_vars[name] = v
            ttk.Checkbutton(f, text=name, variable=v).grid(row=i // 2, column=i % 2, sticky="w", padx=4)

        self.shift = self._slider(left, "Сдвиг ширины (px)", -8, 8, 0, 1, self.rerender)

        f = ttk.Frame(left)
        f.pack(fill="x", pady=(10, 0))
        ttk.Label(f, text="Seed:").pack(side="left")
        self.seed = tk.StringVar(value="1")
        ttk.Entry(f, textvariable=self.seed, width=10).pack(side="left", padx=6)
        ttk.Button(f, text="🎲", width=3,
                   command=lambda: self.seed.set(str(np.random.randint(0, 99999)))).pack(side="left")

        self.go_btn = ttk.Button(left, text="Испортить", command=self.start, state="disabled")
        self.go_btn.pack(fill="x", pady=(14, 4))
        self.save_btn = ttk.Button(left, text="Сохранить PNG…", command=self.save, state="disabled")
        self.save_btn.pack(fill="x")
        self.pb = ttk.Progressbar(left, mode="determinate")
        self.pb.pack(fill="x", pady=(10, 0))
        self.status = tk.StringVar(value="Открой картинку.")
        ttk.Label(left, textvariable=self.status, wraplength=250).pack(anchor="w", pady=6)

        views = ttk.Frame(right)
        views.pack(fill="both", expand=True)
        views.columnconfigure((0, 1), weight=1)
        self.lbl = {}
        for col, (key, title) in enumerate((("src", "Исходник"), ("out", "Результат"))):
            ttk.Label(views, text=title).grid(row=0, column=col)
            lb = ttk.Label(views, anchor="center")
            lb.grid(row=1, column=col, sticky="n", padx=4)
            self.lbl[key] = lb

    def _slider(self, parent, text, lo, hi, init, step, on_release=None):
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=(10, 0))
        var = tk.IntVar(value=init)
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text=text).pack(side="left")
        val = ttk.Label(top, text=str(init))
        val.pack(side="right")

        def changed(_=None):
            v = round(float(sc.get()) / step) * step
            var.set(v)
            val.config(text=str(v))

        sc = ttk.Scale(f, from_=lo, to=hi, orient="horizontal", command=changed)
        sc.set(init)
        sc.pack(fill="x")
        if on_release:
            sc.bind("<ButtonRelease-1>", lambda e: on_release())
        return var

    # ---------- Картинка ----------
    def open_image(self):
        p = filedialog.askopenfilename(filetypes=[("Картинки", "*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff")])
        if not p:
            return
        try:
            self.img = Image.open(p)
            self.img.load()
            self.base = os.path.splitext(p)[0]
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть картинку:\n{e}")
            return
        self.prepare()

    def prepare(self):
        if self.img is None:
            return
        color = self.mode.get() == "color"
        im = self.img.convert("RGB" if color else "L")
        m = self.size.get()
        if max(im.size) > m:
            im.thumbnail((m, m))
        w, h = im.size
        arr = np.asarray(im, dtype=np.uint8)
        if color:
            arr = np.moveaxis(arr, 2, 0)
        self.src_data = arr.flatten()
        self.size_wh = (w, h)
        self.out_data = None
        self.save_btn.config(state="disabled")
        self.go_btn.config(state="normal")
        self.show("src", im)
        self.lbl["out"].config(image="")
        self.status.set(f"{w}×{h} px. Готово к обработке.")

    def show(self, key, im):
        t = im.copy()
        t.thumbnail((PREVIEW, PREVIEW))
        ph = ImageTk.PhotoImage(t)
        self._photos[key] = ph
        self.lbl[key].config(image=ph)

    def make_image(self, data):
        w, h = self.size_wh
        w2 = max(1, w + self.shift.get())
        color = self.mode.get() == "color"
        need = w2 * h * (3 if color else 1)
        buf = np.full(need, 128, np.uint8)
        k = min(need, len(data))
        buf[:k] = data[:k]
        if color:
            return Image.fromarray(np.moveaxis(buf.reshape(3, h, w2), 0, 2), "RGB")
        return Image.fromarray(buf.reshape(h, w2), "L")

    def rerender(self):
        if self.out_data is not None:
            self.show("out", self.make_image(self.out_data))

    # ---------- Обработка ----------
    def start(self):
        if self.busy or self.src_data is None:
            return
        try:
            seed = int(self.seed.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Seed должен быть числом.")
            return
        names = [n for n, v in self.fx_vars.items() if v.get()]
        self.busy = True
        self.go_btn.config(state="disabled")
        self.save_btn.config(state="disabled")
        self.pb["value"] = 0
        args = (self.src_data.copy(), names, self.iters.get(), self.bitrate.get(), seed)
        threading.Thread(target=self.worker, args=args, daemon=True).start()

    def worker(self, data, names, iters, kbps, seed):
        try:
            ff = get_ffmpeg()
            r = np.random.default_rng(seed)
            total = len(data)
            for i in range(iters):
                self.q.put(("status", f"Круг {i + 1} из {iters}…", i / iters * 100))
                for n in names:
                    data = EFFECTS[n](data, r)
                mp3 = run_ffmpeg(ff, ["-f", "u8", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                                      "-codec:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3", "pipe:1"],
                                 data.tobytes())
                out = np.frombuffer(run_ffmpeg(ff, ["-f", "mp3", "-i", "pipe:0", "-ac", "1",
                                                    "-ar", str(SR), "-f", "u8", "pipe:1"], mp3), np.uint8)
                if len(out) < total:
                    out = np.concatenate([out, np.full(total - len(out), 128, np.uint8)])
                data = out[:total].copy()
            self.q.put(("done", data))
        except Exception as e:
            self.q.put(("error", str(e)))

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                if msg[0] == "status":
                    self.status.set(msg[1])
                    self.pb["value"] = msg[2]
                elif msg[0] == "done":
                    self.out_data = msg[1]
                    self.pb["value"] = 100
                    self.status.set("Готово.")
                    self.rerender()
                    self.finish(True)
                elif msg[0] == "error":
                    self.status.set("Ошибка.")
                    messagebox.showerror("Ошибка", msg[1])
                    self.finish(False)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def finish(self, ok):
        self.busy = False
        self.go_btn.config(state="normal")
        self.save_btn.config(state="normal" if ok else "disabled")

    def save(self):
        if self.out_data is None:
            return
        p = filedialog.asksaveasfilename(defaultextension=".png", initialfile=os.path.basename(self.base) + "_bent.png",
                                         filetypes=[("PNG", "*.png")])
        if p:
            self.make_image(self.out_data).save(p)
            self.status.set("Сохранено: " + p)


if __name__ == "__main__":
    App().mainloop()
