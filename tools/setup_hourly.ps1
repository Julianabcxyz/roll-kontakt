# Registrerar en uppgift i Windows Schemaläggare som kör tools\autopush.py
# en gång i timmen. Kör så här (i PowerShell):
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\setup_hourly.ps1

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$script = Join-Path $PSScriptRoot "autopush.py"

if (-not (Test-Path $script)) {
    throw "Hittar inte $script"
}

# Hitta Python (py.exe eller python.exe)
$py = (Get-Command "py.exe" -ErrorAction SilentlyContinue).Source
if (-not $py) {
    $py = (Get-Command "python.exe" -ErrorAction SilentlyContinue).Source
}
if (-not $py) {
    throw "Hittar inte Python. Installera Python först."
}

$argument = "`"$script`""
$taskNamn = "RollKontakt autopush"

# Ta bort gammal uppgift om den finns
schtasks.exe /Delete /TN $taskNamn /F 2>$null | Out-Null

# Skapa uppgiften: varje timme, börjar om 1 minut, kör i bakgrunden
$skapa = schtasks.exe /Create /TN $taskNamn /SC HOURLY /MO 1 /TR "`"$py`" `"$argument`"" /F
if ($LASTEXITCODE -ne 0) {
    throw "Kunde inte skapa uppgiften: $skapa"
}

schtasks.exe /Query /TN $taskNamn /FO LIST
Write-Output ""
Write-Output "Klart. Uppgiften '$taskNamn' körs varje timme."
