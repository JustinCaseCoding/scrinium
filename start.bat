@echo off
rem Scrinium starter.
rem
rem order:
rem   1. scrinium_x86_64_portable.exe next to this file (installed / unpacked)
rem   2. dist\scrinium_x86_64_portable.exe              (built from source)
rem   3. pythonw.exe + main.pyw                         (python installed required)
rem
rem no console window: start "" instead of calling it directly.
setlocal
cd /d "%~dp0"

rem empty on purpose: an agent path in the global PATH makes pyinstaller
rem bundle a foreign cffi and the exe crashes.
set "PYTHONPATH="

if exist "scrinium_x86_64_portable.exe" (
    start "" "%~dp0scrinium_x86_64_portable.exe"
    exit /b
)

if exist "dist\scrinium_x86_64_portable.exe" (
    start "" "%~dp0dist\scrinium_x86_64_portable.exe"
    exit /b
)

rem nothing built yet: run python on the source.
rem any python 3.10+ works, so look for pythonw on PATH first, then for the
rem per-machine and per-user install folders of every supported version.
set "PYW="
for %%V in (313 312 311 310) do (
    if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\pythonw.exe" set "PYW=%LOCALAPPDATA%\Programs\Python\Python%%V\pythonw.exe"
    if not defined PYW if exist "%ProgramFiles%\Python%%V\pythonw.exe" set "PYW=%ProgramFiles%\Python%%V\pythonw.exe"
)
if not defined PYW (
    for %%P in (pythonw.exe) do (
        for /f "delims=" %%F in ('where %%P 2^>nul') do if not defined PYW set "PYW=%%F"
    )
)
if defined PYW (
    start "" "%PYW%" "%~dp0main.pyw"
    exit /b
)

echo No Scrinium found and no python installed.
echo Install python 3.10 or newer, or build with build.bat.
echo Or install it with scrinium_x86_64_installer.exe.
pause
exit /b 1
