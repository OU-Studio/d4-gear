@echo off
cd /d "%~dp0"
set PY=python
set PYW=pythonw
where py >nul 2>nul && set PY=py
where pyw >nul 2>nul && set PYW=pyw
%PY% -c "import PIL, numpy, cv2" >nul 2>nul || (
  echo First run: installing the screen reading libraries...
  %PY% -m pip install -r requirements.txt
)
start "" %PYW% gear_live.py
