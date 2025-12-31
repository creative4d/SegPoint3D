@echo off
REM Script di avvio per Windows - Point Cloud Segmenter Web App

echo ========================================
echo   Point Cloud Segmenter - Avvio
echo ========================================
echo.

REM Verifica se Python è installato
python --version >nul 2>&1
if errorlevel 1 (
    echo ERRORE: Python non trovato!
    echo Installa Python 3.10+ da https://www.python.org
    pause
    exit /b 1
)

echo [1/4] Attivazione ambiente virtuale...
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo Ambiente virtuale non trovato. Creazione in corso...
    python -m venv venv
    call venv\Scripts\activate.bat
    
    echo [2/4] Installazione dipendenze...
    pip install -r requirements.txt
)

echo [3/4] Creazione cartelle...
if not exist "uploads" mkdir uploads
if not exist "outputs" mkdir outputs

echo [4/4] Avvio server Flask...
echo.
echo ========================================
echo   Server in esecuzione!
echo   API: http://localhost:5000/api
echo   Test: http://localhost:5000/api/health
echo ========================================
echo.
echo Premi CTRL+C per terminare
echo.

REM Avvia server
python app.py

pause
