@echo off
rem Start PyMathPad fra mappen, som denne fil ligger i
cd /d "%~dp0"
python main.py %*
if errorlevel 1 pause
