# Script PowerShell para configurar variables de entorno

Write-Host "🔧 Configuración de variables de entorno para ek-biometria-facial" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host ""

# Verificar si ya existe .env
if (Test-Path .env) {
    $overwrite = Read-Host "⚠️  El archivo .env ya existe. ¿Deseas sobrescribirlo? (y/N)"
    if ($overwrite -ne 'y' -and $overwrite -ne 'Y') {
        Write-Host "❌ Configuración cancelada." -ForegroundColor Red
        exit 0
    }
}

# Copiar template
Copy-Item env.template .env
Write-Host "✅ Archivo .env creado desde template" -ForegroundColor Green
Write-Host ""

# Solicitar DIGITALOCEAN_ACCESS_TOKEN
Write-Host "📝 Configuración de DigitalOcean" -ForegroundColor Yellow
Write-Host "--------------------------------"
Write-Host "Para obtener tu token de acceso:"
Write-Host "1. Ve a: https://cloud.digitalocean.com/account/api/tokens"
Write-Host "2. Haz clic en 'Generate New Token'"
Write-Host "3. Marca permisos Read y Write"
Write-Host "4. Copia el token generado"
Write-Host ""
$token = Read-Host "DIGITALOCEAN_ACCESS_TOKEN"

if ([string]::IsNullOrWhiteSpace($token)) {
    Write-Host "❌ El token no puede estar vacío" -ForegroundColor Red
    Remove-Item .env -ErrorAction SilentlyContinue
    exit 1
}

# Reemplazar en .env
(Get-Content .env) -replace 'DIGITALOCEAN_ACCESS_TOKEN=tu_token_aqui', "DIGITALOCEAN_ACCESS_TOKEN=$token" | Set-Content .env

Write-Host ""
Write-Host "📝 ID del Cluster de Kubernetes" -ForegroundColor Yellow
Write-Host "--------------------------------"
Write-Host "Cluster ID actual: 2a30d431-978e-4919-a052-2170dfb8ec05"
$useDefault = Read-Host "¿Deseas usar este cluster ID? (Y/n)"

if ($useDefault -eq 'n' -or $useDefault -eq 'N') {
    $clusterId = Read-Host "Ingresa tu CLUSTER_ID"
    if (![string]::IsNullOrWhiteSpace($clusterId)) {
        (Get-Content .env) -replace 'CLUSTER_ID=2a30d431-978e-4919-a052-2170dfb8ec05', "CLUSTER_ID=$clusterId" | Set-Content .env
    }
}

Write-Host ""
Write-Host "✅ Configuración completada!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Próximos pasos:" -ForegroundColor Cyan
Write-Host "1. Verificar configuración: Get-Content .env | Select-String -NotMatch 'ACCESS_TOKEN'"
Write-Host "2. Levantar servicios: docker compose up -d"
Write-Host "3. Ver logs: docker compose logs -f"
Write-Host "4. Probar API:"
Write-Host "   Invoke-WebRequest -Uri 'http://localhost:8000/api/nodo-potente/estado' -Headers @{'x-api-key'='3uREk@-_-SigMA.2025'}"
Write-Host ""
Write-Host "⚠️  IMPORTANTE: Nunca subas el archivo .env a git" -ForegroundColor Yellow
