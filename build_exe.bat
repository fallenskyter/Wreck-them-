@echo off
chcp 65001 >nul
echo === Установка зависимостей ===
python -m pip install --upgrade pip
python -m pip install pillow numpy imageio-ffmpeg pyinstaller
if errorlevel 1 goto err

echo === Сборка WreckThem.exe ===
python -m PyInstaller --noconsole --onefile --name WreckThem --collect-all imageio_ffmpeg wreck_them.py
if errorlevel 1 goto err

echo.
echo Готово! Файл: dist\WreckThem.exe
pause
exit /b 0

:err
echo.
echo Что-то пошло не так. Проверь, что Python установлен (python.org, галочка "Add to PATH").
pause
exit /b 1
