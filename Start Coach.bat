@echo off
rem Double-click to open the Team 8 Q&A Coach in your browser. Close this window to stop it.
cd /d "%~dp0"
where py >nul 2>nul && (py web.py) || (python web.py)
pause
