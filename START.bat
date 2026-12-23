@echo off
cd /d "%~dp0"
python -c "import django" >nul 2>&1
if errorlevel 1 (
  echo Install Django first: python -m pip install -r requirements.txt
  pause
  exit /b 1
)
python manage.py migrate --noinput
if errorlevel 1 goto failed
python manage.py seed_demo
if errorlevel 1 goto failed
echo QuickKart: http://127.0.0.1:8001/
echo Open the address above in your browser after the server starts.
python manage.py runserver 127.0.0.1:8001
exit /b %errorlevel%
:failed
echo Setup failed. Inspect the error above.
pause
exit /b 1
