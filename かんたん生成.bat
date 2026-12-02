@echo off
rem ============================================================
rem  Kantan UI launcher for ComfyUI + Anima
rem  Double-click this file. It starts ComfyUI (if needed) and
rem  opens a simple generation page in your browser.
rem ============================================================
cd /d %~dp0
title Kantan UI (Anima)
set PYEXE=
if exist "ComfyUI_windows_portable\python_embeded\python.exe" set PYEXE=ComfyUI_windows_portable\python_embeded\python.exe
if defined PYEXE goto run
for /d %%D in (*) do if exist "%%D\ComfyUI_windows_portable\python_embeded\python.exe" set PYEXE=%%D\ComfyUI_windows_portable\python_embeded\python.exe
if defined PYEXE goto run
where python >nul 2>nul
if %ERRORLEVEL%==0 set PYEXE=python
if defined PYEXE goto run
echo [ERROR] Python was not found.
echo Please run the setup first (see README.md), or install Python.
pause
exit /b 1
:run
echo Starting Kantan UI ...
echo A browser page will open: http://127.0.0.1:8190
echo To quit, close this window (and the ComfyUI window).
echo.
"%PYEXE%" "%~dp0kantan_ui.py"
pause
