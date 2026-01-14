#!/bin/bash
# Скрипт для сборки исполняемого файла с помощью PyInstaller
# Для Linux/macOS

echo "Установка PyInstaller..."
pip install pyinstaller

echo "Сборка исполняемого файла..."
pyinstaller --onefile --windowed --name UnrealProjectCleaner unreal_project_cleaner.py

echo ""
echo "Готово! Исполняемый файл находится в папке dist/"
