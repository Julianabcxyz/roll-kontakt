# Build the offline Windows app using only the .NET Framework tools in Windows.
# From the repository root: pwsh -NoProfile -File ./desktop/build.ps1
# Keep this file ASCII for Windows PowerShell 5.1. C# sources are read as UTF-8.
param([string]$OutputPath)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if (!(Test-Path -LiteralPath $compiler)) {
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
}
if (!(Test-Path -LiteralPath $compiler)) {
    throw 'Windows .NET Framework 4.8 with csc.exe is required.'
}

# Compile to a private staging directory so a failed build leaves the last EXE intact.
$stage = Join-Path ([IO.Path]::GetTempPath()) ('RollKontakt-' + [Guid]::NewGuid().ToString('N'))
$icon = Join-Path $stage 'app.ico'
$exe = Join-Path $stage 'RollKontakt.exe'
if (!$OutputPath) { $OutputPath = Join-Path $root 'RollKontakt.exe' }
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
if ([IO.Path]::GetExtension($target) -ne '.exe') { throw 'OutputPath must end with .exe' }
Push-Location -LiteralPath $root
try {
    [void][IO.Directory]::CreateDirectory($stage)
    & (Join-Path $PSScriptRoot 'icon.ps1') -Path $icon
    $options = @(
        '/nologo', '/target:winexe', '/platform:anycpu', '/optimize+', '/codepage:65001',
        '/win32manifest:desktop\app.manifest', "/win32icon:$icon", "/out:$exe",
        '/reference:System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll',
        '/reference:System.Web.Extensions.dll,System.Data.dll',
        '/resource:app\data.js,studies.js', '/resource:app\projection-data.js,maps.js',
        'desktop\*.cs'
    )
    & $compiler @options
    if ($LASTEXITCODE -ne 0) { throw "C# compiler exited with code $LASTEXITCODE." }
    [IO.File]::Copy($exe, $target, $true)
    Write-Output "Built $target"
} finally {
    Pop-Location
    [IO.File]::Delete($icon)
    [IO.File]::Delete($exe)
    if ([IO.Directory]::Exists($stage)) { [IO.Directory]::Delete($stage) }
}
