# 🚀 Inicio Rápido - Configuración de Variables de Entorno

## Opción 1: Script Automático (Recomendado)

### Windows (PowerShell):
```powershell
.\setup-env.ps1
```

### Linux/Mac (Bash):
```bash
chmod +x setup-env.sh
./setup-env.sh
```

---

## Opción 2: Configuración Manual

### 1. Crear archivo .env

```bash
# Windows (PowerShell)
Copy-Item env.template .env

# Linux/Mac
cp env.template .env
```

### 2. Obtener Token de DigitalOcean

1. Ve a: https://cloud.digitalocean.com/account/api/tokens
2. Click en "Generate New Token"
3. Nombre: `k8s-biometria-facial`
4. Permisos: **Read** y **Write** ✅
5. Copia el token (solo se muestra una vez)

### 3. Editar .env

Abre `.env` y reemplaza:

```env
DIGITALOCEAN_ACCESS_TOKEN=dop_v1_tu_token_real_aqui
CLUSTER_ID=2a30d431-978e-4919-a052-2170dfb8ec05
```

---

## ✅ Verificar Configuración

```bash
# Ver variables (sin mostrar el token)
cat .env | grep -v "ACCESS_TOKEN"  # Linux/Mac
Get-Content .env | Select-String -NotMatch "ACCESS_TOKEN"  # Windows

# Levantar servicios
docker compose up -d

# Ver logs
docker compose logs -f

# Probar API
curl -H "x-api-key: 3uREk@-_-SigMA.2025" http://localhost:8000/api/nodo-potente/estado
```

---

## 📖 Documentación Completa

Para más detalles, consulta: [CONFIGURACION.md](CONFIGURACION.md)

---

## ⚠️ Importante

- ✅ El archivo `.env` ya está en `.gitignore`
- ✅ NUNCA subas `.env` a git
- ✅ Usa Kubernetes Secrets en producción
- ✅ Rota los tokens periódicamente
