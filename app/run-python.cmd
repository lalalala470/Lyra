@echo off
setlocal
cd /d "%~dp0"
if not exist "..\work\tmp" mkdir "..\work\tmp"
set "TEMP=%~dp0..\work\tmp"
set "TMP=%TEMP%"
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "PY_ARGS=-B -s -X utf8"
set "PROBE=import sys,ssl,ctypes,http.server; sys.exit(sys.version_info[:2] < (3,10))"
if not exist "%SystemRoot%\py.exe" goto userlauncher
"%SystemRoot%\py.exe" -3 %PY_ARGS% -c "%PROBE%" >nul 2>&1
if errorlevel 1 goto userlauncher
"%SystemRoot%\py.exe" -3 %PY_ARGS% %*
exit /b %errorlevel%

:userlauncher
set "LAUNCHER=%LocalAppData%\Programs\Python\Launcher\py.exe"
if not exist "%LAUNCHER%" goto search
"%LAUNCHER%" -3 %PY_ARGS% -c "%PROBE%" >nul 2>&1
if errorlevel 1 goto search
"%LAUNCHER%" -3 %PY_ARGS% %*
exit /b %errorlevel%

:search
for %%P in (py.exe) do set "LAUNCHER=%%~$PATH:P"
if not defined LAUNCHER goto interpreter
"%LAUNCHER%" -3 %PY_ARGS% -c "%PROBE%" >nul 2>&1
if errorlevel 1 goto interpreter
"%LAUNCHER%" -3 %PY_ARGS% %*
exit /b %errorlevel%

:interpreter
for %%P in (python.exe) do set "INTERPRETER=%%~$PATH:P"
if not defined INTERPRETER goto missing
if /i "%INTERPRETER%"=="%LocalAppData%\Microsoft\WindowsApps\python.exe" goto missing
"%INTERPRETER%" %PY_ARGS% -c "%PROBE%" >nul 2>&1
if errorlevel 1 goto missing
"%INTERPRETER%" %PY_ARGS% %*
exit /b %errorlevel%

:missing
echo Lyra needs a working Python 3.10 or newer. No usable interpreter was found.
exit /b 1
