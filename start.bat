@echo off
rem Scrinium starter.
rem
rem order:
rem   1. Scrinium.exe next to this file           (installed / unpacked)
rem   2. dist\Scrinium.exe                        (built from source)
rem   3. pythonw.exe + main.pyw                   (python on PATH required)
rem
rem no console window: start "" instead of calling it directly.
setlocal
cd /d "%~dp0"

rem empty on purpose: an agent path in the global PATH makes pyinstaller
rem bundle a foreign cffi and the exe crashes.
set "PYTHONPATH="

if exist "Scrinium.exe" (
    start "" "%~dp0Scrinium.exe"
    exit /b
)

if exist "dist\Scrinium.exe" (
    start "" "%~dp0dist\Scrinium.exe"
    exit /b
)

rem nothing built yet: run python on the source.
set "PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if exist "%PYW%" (
    start "" "%PYW%" "%~dp0main.pyw"
    exit /b
)

where pythonw >nul 2>&1
if %ERRORLEVEL%==0 (
    start "" pythonw "%~dp0main.pyw"
    exit /b
)

echo No Scrinium found and no python installed.
echo Build it with build.bat, or install it with Scrinium-Setup.exe.
pause
exit /b 1