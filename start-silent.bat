@echo off
cd /d "%~dp0"
if exist .venv\Scripts\pythonw.exe (start "" .venv\Scripts\pythonw app\main.py) else (start "" pythonw app\main.py)
