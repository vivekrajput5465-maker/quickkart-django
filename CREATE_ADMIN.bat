@echo off
cd /d "%~dp0"
python manage.py migrate --noinput
if errorlevel 1 exit /b 1
python manage.py createsuperuser
pause
