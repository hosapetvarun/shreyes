@echo off
echo ========================================
echo ?? CAD to 2D Drawing System
echo ========================================
echo.
echo Activating environment...
call conda activate pyoccenv
echo.
echo Starting server...
start "Server" cmd /k "python server.py"
echo.
echo Waiting for server to start...
timeout /t 5 /nobreak > nul
echo.
echo Opening frontend...
start index.html
echo.
echo ========================================
echo ? System Ready!
echo ?? Upload STEP files to generate 2D views
echo ========================================
pause
