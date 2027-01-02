@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  py -3.12 -m venv .venv || exit /b 1
)
if exist "cache\wheels\" (
  "%PY%" -m pip install --no-index --find-links cache\wheels -r requirements.txt || exit /b 1
) else (
  "%PY%" -m pip install -r requirements.txt || exit /b 1
)
"%PY%" -m pip check || exit /b 1
"%PY%" harita.py onizle || exit /b 1
"%PY%" harita.py indir || exit /b 1
"%PY%" harita.py kaya || exit /b 1
"%PY%" harita.py sastav || exit /b 1
"%PY%" harita.py shader || exit /b 1
"%PY%" harita.py test || exit /b 1
echo MAESTRAL - Harita hazir. Onizleme: work\preview\base.png
