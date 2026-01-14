@echo off
REM Скрипт для сборки исполняемого файла с помощью PyInstaller
REM Для Windows

echo Установка PyInstaller...
pip install pyinstaller

echo Сборка исполняемого файла...
pyinstaller --onefile --windowed --name UnrealProjectCleaner --icon=NONE unreal_project_cleaner.py

echo.
echo Готово! Исполняемый файл находится в папке dist\
pause
