# 📦 Configuración de Variables de Entorno

## 🎯 Resumen Rápido

```mermaid
graph LR
    A[Obtener Token] --> B[Crear .env]
    B --> C[docker compose up]
    C --> D[Probar API]
    
    style A fill:#e1f5ff
    style B fill:#fff4e6
    style C fill:#e8f5e9
    style D fill:#f3e5f5
```

---

## 📝 Pasos

### 1️⃣ Obtener Token de DigitalOcean

🔗 **URL**: https://cloud.digitalocean.com/account/api/tokens

1. Click en **"Generate New Token"**
2. Configurar:
   - **Name**: `k8s-biometria-facial`
   - **Scopes**: ✅ Read + ✅ Write
3. **Copiar token** (se muestra solo una vez)

---

### 2️⃣ Configurar Variables

**Opción A - Script Automático** (Recomendado):
```powershell
# Windows
.\setup-env.ps1
```

**Opción B - Manual**:
```powershell
# 1. Copiar template
Copy-Item env.template .env

# 2. Editar .env con tu token
notepad .env
```

---

### 3️⃣ Levantar Servicios

```bash
docker compose up -d
```

---

### 4️⃣ Verificar

```powershell
# Ver estado de nodos potentes
$headers = @{"x-api-key"="3uREk@-_-SigMA.2025"}
Invoke-RestMethod -Uri "http://localhost:8000/api/nodo-potente/estado" -Headers $headers
```

Respuesta esperada:
```json
{
  "timestamp": "2026-01-13T...",
  "tiene_nodos_potentes": false,
  "pool_activo": null,
  "total_pools": 0,
  "total_nodos": 0,
  "pools": []
}
```

---

## 📂 Archivos Creados

| Archivo | Descripción | ¿Subir a Git? |
|---------|-------------|---------------|
| `env.template` | Plantilla con todas las variables | ✅ Sí |
| `.env` | **TUS VALORES REALES** | ❌ **NO** |
| `setup-env.ps1` | Script de configuración (Windows) | ✅ Sí |
| `setup-env.sh` | Script de configuración (Linux/Mac) | ✅ Sí |
| `CONFIGURACION.md` | Documentación completa | ✅ Sí |
| `INICIO-RAPIDO.md` | Guía rápida | ✅ Sí |

---

## 🔒 Seguridad

### ✅ Qué SÍ hacer:
- Usar `.env` para desarrollo local
- Usar Kubernetes Secrets para producción
- Rotar tokens cada 3-6 meses
- Dar permisos mínimos necesarios

### ❌ Qué NO hacer:
- ❌ Subir `.env` a git
- ❌ Compartir tokens por email/chat
- ❌ Hardcodear tokens en el código
- ❌ Usar el mismo token para todos los entornos

---

## 🐳 Para Producción (Docker Hub / Kubernetes)

No incluyas el token en la imagen. Usa Kubernetes Secrets:

```bash
# Crear secret en Kubernetes
kubectl create secret generic digitalocean-credentials \
  --from-literal=DIGITALOCEAN_ACCESS_TOKEN='dop_v1_xxx' \
  --from-literal=CLUSTER_ID='2a30d431...' \
  -n default
```

Actualiza tu deployment para usar el secret (ver `CONFIGURACION.md` para detalles).

---

## 🆘 Problemas Comunes

### ❌ Error: "DIGITALOCEAN_ACCESS_TOKEN no está configurado"

**Solución**:
```bash
# Verificar que .env existe
ls .env

# Reiniciar contenedor
docker compose restart
```

### ❌ Los cambios en .env no se aplican

**Solución**:
```bash
docker compose down
docker compose up -d
```

### ❌ "authentication credential" error

**Causa**: Token inválido o sin permisos.

**Solución**: Genera un nuevo token con permisos Read + Write.

---

## 📚 Documentación Adicional

- 📖 **Guía Completa**: [CONFIGURACION.md](CONFIGURACION.md)
- 🚀 **Inicio Rápido**: [INICIO-RAPIDO.md](INICIO-RAPIDO.md)
- 🔧 **Plan de Migración**: Fase 1-3 completadas con pydo
