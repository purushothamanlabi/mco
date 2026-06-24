param(
    [switch]$Installer
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PortableOutput = Join-Path $Root "release\portable"
$BuildOutput = Join-Path $Root "build\pyinstaller"

& python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --name mylangc `
    --paths (Join-Path $Root "src") `
    --distpath $PortableOutput `
    --workpath $BuildOutput `
    --specpath (Join-Path $Root "build") `
    (Join-Path $Root "scripts\pyinstaller_entry.py")

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$CompilerExe = Join-Path $PortableOutput "mylangc.exe"
if (-not (Test-Path -LiteralPath $CompilerExe)) {
    throw "Release compiler was not created: $CompilerExe"
}

if ($Installer) {
    $Iscc = Get-Command ISCC -ErrorAction SilentlyContinue
    if (-not $Iscc) {
        $DefaultIscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
        if (Test-Path -LiteralPath $DefaultIscc) {
            $Iscc = Get-Item -LiteralPath $DefaultIscc
        }
    }
    if (-not $Iscc) {
        throw "Inno Setup 6 is required for -Installer. Install it or use the GitHub release workflow."
    }
    $IsccPath = $Iscc.Source
    if (-not $IsccPath) {
        $IsccPath = $Iscc.Path
    }
    if (-not $IsccPath) {
        $IsccPath = $Iscc.FullName
    }
    & $IsccPath (Join-Path $Root "installer\mylangc.iss")
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup failed with exit code $LASTEXITCODE"
    }
}
