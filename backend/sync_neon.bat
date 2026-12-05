@echo off
cd /d "%~dp0"
venv\Scripts\python.exe -c "import os,sys,subprocess; from dotenv import dotenv_values; os.environ['DATABASE_URL']=dotenv_values('.env')['NEON_URL']; sys.exit(subprocess.run([sys.executable,'telegram_sync.py','sync']).returncode)"
pause
