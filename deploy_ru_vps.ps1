param(
    [string]$SshUser = $(if ($env:VPS_USER) { $env:VPS_USER } else { "ubuntu" }),
    [string]$SshHost = $env:VPS_IP,
    [string]$DestDir = "/app/executive-agent"
)

if (-not $SshHost) {
    Write-Host "❌ Ошибка: Укажите -SshHost <IP> или задайте переменную окружения VPS_IP" -ForegroundColor Red
    exit 1
}

$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$tempZip = Join-Path $ProjectRoot "deploy_temp.zip"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " 🚀 ДЕПЛОЙ PERSONAL EXECUTIVE AGENT НА РОССИЙСКИЙ СЕРВЕР" -ForegroundColor Cyan
Write-Host " Target: ${SshUser}@${SshHost}:${DestDir}" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Проверка .env
$envPath = Join-Path $ProjectRoot ".env"
if (-not (Test-Path $envPath)) {
    Write-Host "❌ Ошибка: Файл .env не найден в $ProjectRoot" -ForegroundColor Red
    exit 1
}

# 2. Создание архива
Write-Host "📦 Упаковка проекта в архив..." -ForegroundColor Yellow
if (Test-Path $tempZip) { Remove-Item $tempZip -Force }

$excludeList = @(
    "\.git",
    "__pycache__",
    "\.venv",
    "venv",
    "downloads\\.*",
    "deploy_temp\.zip"
)

$files = Get-ChildItem -Path $ProjectRoot -Recurse | Where-Object {
    $rel = $_.FullName.Substring($ProjectRoot.Length + 1)
    $skip = $false
    foreach ($ex in $excludeList) {
        if ($rel -match $ex) { $skip = $true; break }
    }
    -not $skip
}

# Временная папка сборки
$stageDir = Join-Path $ProjectRoot "deploy_staging"
if (Test-Path $stageDir) { Remove-Item $stageDir -Recurse -Force }
New-Item -ItemType Directory -Path $stageDir | Out-Null

foreach ($f in $files) {
    if (-not $f.PSIsContainer) {
        $rel = $f.FullName.Substring($ProjectRoot.Length + 1)
        $dest = Join-Path $stageDir $rel
        $parent = Split-Path $dest -Parent
        if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
        Copy-Item -Path $f.FullName -Destination $dest -Force
    }
}

Compress-Archive -Path "$stageDir\*" -DestinationPath $tempZip -Force
Remove-Item $stageDir -Recurse -Force
Write-Host "✅ Архив создан: $([math]::Round((Get-Item $tempZip).Length / 1KB, 1)) KB" -ForegroundColor Green

# 3. Доставка на сервер
Write-Host "📡 Копирование архива на сервер ${SshHost}..." -ForegroundColor Yellow
scp -o BatchMode=yes -o StrictHostKeyChecking=no $tempZip "${SshUser}@${SshHost}:/tmp/executive_deploy.zip"
Remove-Item $tempZip -Force

# 4. Распаковка и запуск Docker
Write-Host "🐳 Развертывание и сборка Docker-контейнера..." -ForegroundColor Yellow
$remoteScript = @"
set -e
mkdir -p $DestDir
unzip -o /tmp/executive_deploy.zip -d $DestDir
rm -f /tmp/executive_deploy.zip
cd $DestDir
mkdir -p downloads
docker compose down || true
docker compose up -d --build
echo '--- Docker status ---'
docker ps --filter name=executive-agent-bot
"@

ssh -o BatchMode=yes -o StrictHostKeyChecking=no "${SshUser}@${SshHost}" $remoteScript

Write-Host "==========================================================" -ForegroundColor Green
Write-Host " ✅ АГЕНТ УСПЕШНО РАЗВЕРНУТ И ЗАПУЩЕН НА РОССИЙСКОМ VPS!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
