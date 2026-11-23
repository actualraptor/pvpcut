@echo off
title pvpcut - oldschool WoW PvP movie editor
cd /d "%~dp0"

rem ---- find Python (3.10+) ----
set "PY="
where py >nul 2>nul && (py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=py -3")
if not defined PY (
  where python >nul 2>nul && (python -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=python")
)
if not defined PY (
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
)

if not defined PY (
  echo.
  echo  Python is not installed. pvpcut needs it to run.
  where winget >nul 2>nul || goto nowinget
  choice /m " Install Python 3.12 now"
  if errorlevel 2 goto nowinget
  winget install --id Python.Python.3.12 -e --silent --accept-source-agreements --accept-package-agreements
  for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
  if not defined PY (
    echo.
    echo  Python was installed. Close this window and double-click pvpcut.bat again.
    pause
    exit /b
  )
)

rem ---- run (the menu checks and installs ffmpeg and numpy) ----
if "%PY:~1,1%"==":" (
  "%PY%" -m pvpcut %*
) else (
  %PY% -m pvpcut %*
)
echo.
pause
exit /b

:nowinget
echo.
echo  Please install Python 3.10 or newer from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH"), then double-click pvpcut.bat again.
start "" https://www.python.org/downloads/
pause
exit /b
