@echo off
if exist "%~dp0Build\Windows\GTA_MUNDI_Entrar.exe" (
 start "GTA MUNDI - Entrar" "%~dp0Build\Windows\GTA_MUNDI_Entrar.exe"
 exit /b 0
)
python "%~dp0Tools\Network\client_launcher.py"
