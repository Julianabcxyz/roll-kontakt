# Registrerar en uppgift i Windows Schemaläggare som kör tools\autopush.py
# en gång i timmen. Kör så här (i projektmappen):
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\setup_hourly.ps1
# Vill du ta bort uppgiften igen:
#   schtasks.exe /Delete /TN "RollKontakt autopush" /F

$ErrorActionPreference = "Stop"

$script  = Join-Path $PSScriptRoot "autopush.py"
$taskNamn = "RollKontakt autopush"

if (-not (Test-Path $script)) {
    throw "Hittar inte $script"
}

# Hitta Python (py.exe eller python.exe) och gör sökvägen absolut.
$py = (& where.exe py.exe 2>$null | Select-Object -First 1)
if (-not $py) { $py = (& where.exe python.exe 2>$null | Select-Object -First 1) }
if (-not $py) { throw "Hittar inte Python. Installera Python först." }

# Kommandot som Schemaläggaren ska köra: "C:\...\py.exe" "C:\...\autopush.py"
$kommando = "`"$py`" `"$script`""

# Ta bort en gammal uppgift om den finns (misslyckas tyst om den inte finns).
$ErrorActionPreference = "Continue"
& schtasks.exe /Query /TN $taskNamn *> $null
if ($LASTEXITCODE -eq 0) {
    & schtasks.exe /Delete /TN $taskNamn /F *> $null
}

# Skapa uppgiften: en gång i timmen, varje timme, alla dagar.
$svar = & schtasks.exe /Create /TN $taskNamn /SC HOURLY /MO 1 /TR $kommando /F 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Output $svar
    throw "Kunde inte skapa uppgiften."
}

& schtasks.exe /Query /TN $taskNamn /FO LIST /V | Select-String -Pattern "TaskName|Status|Next Run Time|Task To Run|Granska|Status|Nu" | ForEach-Object { $_.Line }
Write-Output ""
Write-Output "Klart. Uppgiften '$taskNamn' kor varje timme."
Write-Output "Kommando: $kommando"
