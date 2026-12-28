@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv || goto hata
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto hata
.venv\Scripts\python.exe -m unittest -v || goto hata
if not exist radar.env copy radar.env.example radar.env
start "" notepad.exe radar.env
exit /b 0
:hata
echo Kurulum basarisiz. Python 3.12 x64 ve internet baglantisini kontrol edin.
pause
exit /b 1
