@echo off
cd /d "%~dp0"
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name ImageSimilarityAnalyzer image_compare_app.py
echo Built executable: dist\ImageSimilarityAnalyzer.exe
pause

