# Run from the repo root with pwsh -NoProfile -File ./tests/desktop.ps1.
# Add -Ui to render and verify WinForms controls on a Windows desktop.
param([switch]$Ui, [switch]$Screenshots)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if (!(Test-Path -LiteralPath $compiler)) {
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
}
if (!(Test-Path -LiteralPath $compiler)) { throw 'Windows .NET Framework 4.8 with csc.exe is required.' }
$exe = Join-Path ([IO.Path]::GetTempPath()) ('RollKontaktTests-' + [Guid]::NewGuid().ToString('N') + '.exe')
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $options = @(
        '/nologo', '/target:exe', '/platform:anycpu', '/optimize+', '/codepage:65001', "/out:$exe",
        '/reference:System.dll,System.Core.dll,System.Drawing.dll,System.Web.Extensions.dll,System.Data.dll',
        '/resource:app\data.js,studies.js', '/resource:app\projection-data.js,maps.js',
        'desktop\Model.cs', 'desktop\Alpha.cs', 'tests\DesktopTests.cs'
    )
    & $compiler @options
    if ($LASTEXITCODE -ne 0) { throw "Desktop test build failed ($LASTEXITCODE)." }
    & $exe
    if ($LASTEXITCODE -ne 0) { throw "Desktop tests failed ($LASTEXITCODE)." }
    if ($Ui -or $Screenshots) {
        $forms = @(
            '/nologo', '/target:exe', '/platform:anycpu', '/codepage:65001', "/out:$exe",
            '/main:RollKontakt.Workbench', '/win32manifest:desktop\app.manifest',
            '/reference:System.dll,System.Core.dll,System.Drawing.dll,System.Web.Extensions.dll,System.Data.dll,System.Windows.Forms.dll',
            '/resource:app\data.js,studies.js', '/resource:app\projection-data.js,maps.js',
            'desktop\*.cs', 'tests\WindowsUi.cs'
        )
        & $compiler @forms
        if ($LASTEXITCODE -ne 0) { throw "UI test build failed ($LASTEXITCODE)." }
        if ($Screenshots) {
            [void][IO.Directory]::CreateDirectory((Join-Path (Get-Location).Path 'rk_data'))
            & $exe --screenshots
        } else { & $exe }
        if ($LASTEXITCODE -ne 0) { throw "UI tests failed ($LASTEXITCODE)." }
    }
} finally {
    Pop-Location
    [IO.File]::Delete($exe)
}
