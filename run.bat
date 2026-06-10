@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo Встановлення залежностей...
pip install -r requirements.txt --quiet
echo Запуск МІС Медичний кабінет...
python main.py
pause
