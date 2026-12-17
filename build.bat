@echo off
rem Build Scrinium:  build.bat            -> scrinium_x86_64_portable.exe
rem                  build.bat --test     -> run tests first
rem                  build.bat installer  -> also build scrinium_x86_64_installer.exe
setlocal
cd /d "%~dp0"

rem important: PYTHONPATH/PYTHONHOME must be empty.
rem with an agent path in the global PATH, pyinstaller bundles that cffi
rem and the exe dies with "Version mismatch: cffi 2.0.0 ... 2.1.1".
set "PYTHONPATH="
set "PYTHONHOME="

rem Use the project venv when present, else whatever python is on PATH.
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

if /i "%~1"=="--test" (
    echo Running tests ...
    "%PY%" -m pytest tests\ -q --tb=short || exit /b 1
)

rem A running portable exe would lock dist\.
taskkill /F /IM scrinium_x86_64_portable.exe /T >nul 2>&1

if not exist "assets\scrinium.ico" "%PY%" -m scrinium.icons

echo Building scrinium_x86_64_portable.exe ...
"%PY%" -m PyInstaller --noconfirm --clean Scrinium.spec || exit /b 1
if not exist "dist\scrinium_x86_64_portable.exe" (
    echo [ERROR] dist\scrinium_x86_64_portable.exe missing.
    exit /b 1
)

if /i not "%~1"=="installer" goto done

echo Building scrinium_x86_64_installer.exe ...
"%PY%" -m PyInstaller --noconfirm --clean Installer.spec || exit /b 1

:done
echo.
echo OK:
for %%F in (dist\*.exe) do echo   %%~zF bytes  %%~nxF
endlocal