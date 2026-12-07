@echo off
setlocal EnableExtensions
chcp 65001 >nul
title TMS EXPRESS 5.0 - Installation Serveur de Production

cd /d "%~dp0"

echo =======================================================================
echo          TMS EXPRESS 5.0 - INSTALLATEUR SERVEUR DE PRODUCTION
echo =======================================================================
echo.
echo Ce script installe et configure l'application pour la mise en production :
echo   1. Verification des prerequis systeme (Python 3.10+, Node.js, PostgreSQL)
echo   2. Creation de l'environnement virtuel Python (backend\.venv)
echo   3. Installation de toutes les dependances (packages Python et npm)
echo   4. Initialisation et amorcage propre de la base PostgreSQL (schema, 9 axes urbains, 16 livreurs, comptes Hub)
echo   5. Compilation de production optimisee du Frontend (Next.js)
echo   6. Configuration du pare-feu et raccourci sur le Bureau
echo.
echo =======================================================================
echo.

:: -------------------------------------------------------------------------
:: 1. RECHERCHE ET VERIFICATION DE PYTHON 3.10+
:: -------------------------------------------------------------------------
echo [1/4] Verification de l'interpreteur Python...

set "PYTHON_CMD="

:: A. Test de la commande standard 'python'
python -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    goto python_trouve
)

:: B. Test du lanceur officiel Windows 'py -3'
py -3 -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
    goto python_trouve
)

:: C. Recherche dans les dossiers standards d'installation Windows
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python314\python.exe" & goto python_trouve
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python313\python.exe" & goto python_trouve
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe" & goto python_trouve
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python311\python.exe" & goto python_trouve
if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python310\python.exe" & goto python_trouve

if exist "C:\Program Files\Python314\python.exe" set "PYTHON_CMD=C:\Program Files\Python314\python.exe" & goto python_trouve
if exist "C:\Program Files\Python313\python.exe" set "PYTHON_CMD=C:\Program Files\Python313\python.exe" & goto python_trouve
if exist "C:\Program Files\Python312\python.exe" set "PYTHON_CMD=C:\Program Files\Python312\python.exe" & goto python_trouve
if exist "C:\Program Files\Python311\python.exe" set "PYTHON_CMD=C:\Program Files\Python311\python.exe" & goto python_trouve
if exist "C:\Program Files\Python310\python.exe" set "PYTHON_CMD=C:\Program Files\Python310\python.exe" & goto python_trouve

:: Python introuvable ou < 3.10
goto erreur_python

:python_trouve
for /f "usebackq tokens=*" %%v in (`%PYTHON_CMD% -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"`) do set "PY_VER=%%v"
echo   [OK] Python detecte : %PY_VER% (commande: %PYTHON_CMD%)
echo.

:: -------------------------------------------------------------------------
:: 2. RECHERCHE ET VERIFICATION DE NODE.JS ET NPM
:: -------------------------------------------------------------------------
echo [2/4] Verification de Node.js et npm...

:: Ajouter C:\Program Files\nodejs au PATH si present
if exist "C:\Program Files\nodejs\node.exe" (
    set "PATH=C:\Program Files\nodejs;%PATH%"
)

where node >nul 2>&1
if errorlevel 1 goto erreur_node

where npm >nul 2>&1
if errorlevel 1 goto erreur_node

for /f "usebackq tokens=*" %%v in (`node -v`) do set "NODE_VER=%%v"
for /f "usebackq tokens=*" %%v in (`npm -v`) do set "NPM_VER=%%v"
echo   [OK] Node.js detecte : %NODE_VER%
echo   [OK] npm detecte     : %NPM_VER%
echo.

:: -------------------------------------------------------------------------
:: 3. VERIFICATION DU SERVICE POSTGRESQL (Port 5432)
:: -------------------------------------------------------------------------
echo [3/4] Verification de la disponibilite de PostgreSQL...
netstat -ano | findstr /R /C:":5432 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo   [OK] Service PostgreSQL actif sur le port 5432.
) else (
    echo   [ATTENTION] Aucun service PostgreSQL en ecoute sur le port 5432.
    echo               Assurez-vous que PostgreSQL est installe et demarre.
    echo               (Pour demarrer : Win+R -^> services.msc -^> PostgreSQL -^> Demarrer)
    echo.
)
echo.

:: -------------------------------------------------------------------------
:: 4. EXECUTION DU SCRIPT D'INSTALLATION COMPLET
:: -------------------------------------------------------------------------
echo [4/4] Lancement du deploiement automatise de production...
echo.

%PYTHON_CMD% setup_server.py %*
if errorlevel 1 goto erreur_installation

echo.
echo =======================================================================
echo          INSTALLATION DE PRODUCTION TERMINEE AVEC SUCCES !
echo =======================================================================
echo.
echo La base de donnees de production a ete initialisee proprement :
echo   - 9 axes logistiques urbains et province
echo   - 16 livreurs reels de production seedes sans axe par defaut
echo   - Comptes d'acces Hub operationnels (les livreurs n'ont aucun compte web)
echo.
echo Prochaines etapes :
echo   - Pour demarrer les serveurs : double-cliquez sur 'start.bat'
echo     (ou utilisez le raccourci 'Demarrer TMS EXPRESS' sur votre Bureau)
echo   - Pour arreter les serveurs  : double-cliquez sur 'stop.bat'
echo   - Pour verifier le statut    : double-cliquez sur 'status.bat'
echo.
pause
exit /b 0

:: -------------------------------------------------------------------------
:: MESSAGES D'ERREURS ET GUIDES D'INSTALLATION
:: -------------------------------------------------------------------------
:erreur_python
echo.
echo =======================================================================
echo   [ERREUR CRITIQUE] Python 3.10+ est manquant ou non detecte !
echo =======================================================================
echo.
echo Pour installer Python sur cette machine :
echo   1. Rendez-vous sur : https://www.python.org/downloads/
echo   2. Telechargez la version LTS de Python (3.11 ou 3.12 recommandee).
echo   3. IMPORTANT lors de l'installation :
echo      - Cochez OBLIGATOIREMENT la case :
echo        [X] "Add Python to PATH" (Ajouter Python au PATH)
echo      - Cliquez sur "Install Now".
echo   4. Relancez ensuite 'install.bat'.
echo.
set /p OPEN_PY="Voulez-vous ouvrir le site de telechargement de Python maintenant ? (O/N) : "
if /i "%OPEN_PY%"=="O" start https://www.python.org/downloads/
echo.
pause
exit /b 1

:erreur_node
echo.
echo =======================================================================
echo   [ERREUR CRITIQUE] Node.js ou npm est manquant !
echo =======================================================================
echo.
echo Pour installer Node.js sur cette machine :
echo   1. Rendez-vous sur : https://nodejs.org/
echo   2. Telechargez la version LTS (v20+ LTS).
echo   3. Installez le fichier .msi avec les options par defaut.
echo   4. Relancez ensuite 'install.bat'.
echo.
set /p OPEN_NODE="Voulez-vous ouvrir le site de telechargement de Node.js maintenant ? (O/N) : "
if /i "%OPEN_NODE%"=="O" start https://nodejs.org/
echo.
pause
exit /b 1

:erreur_installation
echo.
echo =======================================================================
echo   [ERREUR] Une erreur est survenue lors de l'installation.
echo =======================================================================
echo Veuillez verifier les messages d'erreur ci-dessus, corriger le probleme
echo (mot de passe PostgreSQL, port occupe, connexion reseau) puis relancer install.bat.
echo.
pause
exit /b 1
