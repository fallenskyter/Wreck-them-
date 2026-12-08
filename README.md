# Wreck them!

**English** | [Русский](#русский)

Glitch art through audio compression: image → raw bytes → "sound" → effects → low-bitrate MP3 → back to an image.
A one-window replacement for the GIMP + Audacity databending workflow.

## English

### Download
Get the ready-made `WreckThem.exe` from the **Releases** page (right sidebar), or from **Actions → latest run → Artifacts**. No Python needed.

### How to use
1. Click **Open image…** and pick a picture.
2. Set the options.
3. Click **Glitch it** and compare the original with the result.
4. Click **Save PNG…**

### Options
| Option | What it does |
|---|---|
| Mode | Grayscale (predictable) or color (planar RGB: all R, then all G, then all B) |
| Size | Longest side in pixels. Smaller images glitch faster |
| MP3 bitrate | 8–64 kbps. Lower = stronger corruption |
| Rounds | How many times the image goes through the MP3 loop. Each round adds artifacts |
| Effects | Echo, reverse a chunk, distortion, silence, swap chunks, speed change, noise. Track length never changes, so the image doesn't drift |
| Width shift | Shifts the image width by a few pixels. Use it if the picture slants diagonally |
| Seed | Same seed + same settings = same result |

Tip: start with 8 kbps, 2–3 rounds, "Swap chunks" + "Reverse chunk".

### Run from source
```
pip install -r requirements.txt
python wreck_them.py
```

### Build the .exe yourself
Push this repo to GitHub. The workflow in `.github/workflows/build.yml` builds `WreckThem.exe` on a Windows runner.
To publish it as a release, create a tag starting with `v` (for example `v1.0`).
Locally: `pip install pyinstaller`, then
```
python -m PyInstaller --noconsole --onefile --name WreckThem --collect-all imageio_ffmpeg wreck_them.py
```

### How it works
The image bytes are treated as 8-bit unsigned mono PCM at 16000 Hz, exactly like importing raw data into Audacity. Effects are applied to that signal, then it is encoded to a low-bitrate MP3 and decoded back. The MP3 codec mangles the data, and the result is read as an image again with the original width and height. ffmpeg (bundled via `imageio-ffmpeg`) does the encoding.

---

## Русский

### Скачать
Готовый `WreckThem.exe` лежит в разделе **Releases** (справа на странице репозитория) или в **Actions → последний запуск → Artifacts**. Python не нужен.

### Как пользоваться
1. Нажми **Открыть картинку…** и выбери изображение.
2. Настрой параметры.
3. Нажми **Испортить** и сравни исходник с результатом.
4. Нажми **Сохранить PNG…**

### Параметры
| Параметр | Что делает |
|---|---|
| Режим | Градации серого (предсказуемее) или цвет (planar RGB: сначала весь R, потом G, потом B) |
| Размер | Большая сторона в пикселях. Чем меньше, тем быстрее |
| Битрейт MP3 | 8–64 kbps. Чем ниже, тем сильнее порча |
| Кругов | Сколько раз картинка проходит через MP3. Каждый круг добавляет артефакты |
| Эффекты | Эхо, реверс куска, дисторшн, тишина, обмен кусков, смена скорости, шум. Длина трека не меняется, поэтому картинку не сносит |
| Сдвиг ширины | Сдвигает ширину на несколько пикселей. Нужен, если картинку ведёт по диагонали |
| Seed | Одинаковый seed и настройки дают одинаковый результат |

Совет: начни с 8 kbps, 2–3 кругов, «Обмен кусков» + «Реверс куска».

### Запуск из исходников
```
pip install -r requirements.txt
python wreck_them.py
```

### Собрать .exe самому
Залей репозиторий на GitHub. Workflow в `.github/workflows/build.yml` соберёт `WreckThem.exe` на Windows-сервере.
Чтобы выложить файл в релиз, создай тег, начинающийся с `v` (например `v1.0`).
Локально: `pip install pyinstaller`, затем
```
python -m PyInstaller --noconsole --onefile --name WreckThem --collect-all imageio_ffmpeg wreck_them.py
```

### Как это работает
Байты картинки читаются как 8-битный беззнаковый моно-звук на 16000 Гц, как при импорте Raw Data в Audacity. К сигналу применяются эффекты, потом он кодируется в MP3 с низким битрейтом и декодируется обратно. Кодек портит данные, и результат снова читается как картинка с исходной шириной и высотой. Кодирование делает ffmpeg (встроен через `imageio-ffmpeg`).
