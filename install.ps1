# Chep mod BalatroBot vao thu muc Mods cua Balatro va kiem tra Lovely injector.
# Cach dung:  .\install.ps1 -GameDir "D:\Games\Balatro"
param([string]$GameDir)
$ErrorActionPreference = 'Stop'
$root   = Split-Path -Parent $MyInvocation.MyCommand.Path
$modDir = Join-Path $env:APPDATA 'Balatro\Mods\BalatroBot'

New-Item -ItemType Directory -Force $modDir | Out-Null
Copy-Item (Join-Path $root 'mod\*') $modDir -Force
Write-Host "Da chep mod vao $modDir"

if (-not $GameDir) { $GameDir = Join-Path (Split-Path -Parent $root) 'Balatro' }
if (Test-Path (Join-Path $GameDir 'winmm.dll')) {
    Write-Host 'Lovely injector (winmm.dll) da co trong thu muc game. San sang!'
} elseif (Test-Path (Join-Path $GameDir 'Balatro.exe')) {
    Write-Host 'CHUA CO Lovely injector. Tai ban Windows tai:' -ForegroundColor Yellow
    Write-Host '  https://github.com/ethangreen-dev/lovely-injector/releases'
    Write-Host "roi giai nen file winmm.dll vao: $GameDir"
} else {
    Write-Host 'Khong tim thay Balatro.exe. Chay lai voi -GameDir "<thu muc chua Balatro.exe>" de kiem tra Lovely.' -ForegroundColor Yellow
}
