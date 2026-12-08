$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$deploy = Join-Path $here "deploy_panel"
New-Item -ItemType Directory -Path $deploy -Force | Out-Null
Get-ChildItem -LiteralPath $deploy -Force | Remove-Item -Force -Recurse
Copy-Item -LiteralPath (Join-Path $here "panel.html") -Destination (Join-Path $deploy "index.html") -Force

$env:SURGE_LOGIN = "sc45225@euploading.com"
$env:SURGE_TOKEN = "dbb575ea7ee70d04eb1fb95916916944"
npx.cmd --yes surge $deploy "sc-45225-pult.surge.sh"
if ($LASTEXITCODE -ne 0) { throw "Публикация не удалась" }
Write-Host "Опубликовано: https://sc-45225-pult.surge.sh" -ForegroundColor Green
