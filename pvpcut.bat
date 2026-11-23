@echo off
cd /d "%~dp0"
echo.
echo  ==== pvpcut - oldschool WoW PvP movie editor ====
echo.
set /p PROJ=Drag your project folder here and press Enter: 
set PROJ=%PROJ:"=%
echo.
python -m pvpcut check "%PROJ%"
echo.
choice /m "Render the movie now"
if errorlevel 2 goto end
python -m pvpcut render "%PROJ%"
:end
echo.
pause
