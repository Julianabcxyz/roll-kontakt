@echo off
setlocal
set "RK=%~dp0RollKontakt.exe"
if not exist "%RK%" (
  where pwsh.exe >nul 2>&1
  if errorlevel 1 (
    powershell.exe -NoProfile -File "%~dp0desktop\build.ps1"
  ) else (
    pwsh.exe -NoProfile -File "%~dp0desktop\build.ps1"
  )
)
if not exist "%RK%" (
  echo Kunde inte bygga programmet. Hamta RollKontakt.exe fran GitHub Releases.
  echo https://github.com/Julianabcxyz/roll-kontakt/releases/tag/v0.7.0-alpha
  pause
  exit /b 1
)
start "" /max "%RK%"
