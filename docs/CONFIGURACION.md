# Configuración de Variables de Entorno

## 📋 Obtener el Token de DigitalOcean

### Paso 1: Crear el token

1. Ve a [DigitalOcean API Tokens](https://cloud.digitalocean.com/account/api/tokens)
2. Haz clic en **"Generate New Token"**
3. Configuración:
   - **Token name**: `k8s-biometria-facial` (o el nombre que prefieras)
   - **Expiration**: `No expiry` (o según tu política de seguridad)
   - **Scopes**: Marca **Read** y **Write**
4. Haz clic en **"Generate Token"**
5. **⚠️ IMPORTANTE**: Copia el token inmediatamente (solo se muestra una vez)

### Paso 2: Obtener el Cluster ID

Opción A - Desde la consola de DigitalOcean:
1. Ve a [Kubernetes Clusters](https://cloud.digitalocean.com/kubernetes/clusters)
2. Haz clic en tu cluster
3. En la URL verás el ID: `https://cloud.digitalocean.com/kubernetes/clusters/{CLUSTER_ID}`

Opción B - Con doctl (CLI):
```bash
doctl kubernetes cluster list
# Copia el ID de tu cluster
```

---

## 🔧 Configuración Local (Docker Compose)

### 1. Crear archivo .env

```bash
# Copiar el template
cp env.template .env

# Editar con tu editor favorito
nano .env  # o code .env, vim .env, etc.
```

### 2. Completar las variables

Edita `.env` y completa al menos estas variables **requeridas**:

```env
DIGITALOCEAN_ACCESS_TOKEN=dop_v1_xxxxxxxxxxxxxxxxxxxxx
CLUSTER_ID=2a30d431-978e-4919-a052-2170dfb8ec05
```

### 3. Levantar el servicio

```bash
docker compose up -d
```

### 4. Verificar que las variables se cargaron

```bash
# Ver logs
docker compose logs -f

# Verificar variables dentro del contenedor
docker exec biometria-facial env | grep DIGITALOCEAN
```

---

## 🐳 Configuración para Docker Hub / Kubernetes

### Opción 1: Variables de entorno en Kubernetes (Recomendado)

Crear un Secret en Kubernetes:

```bash
kubectl create secret generic digitalocean-token \
  --from-literal=DIGITALOCEAN_ACCESS_TOKEN='dop_v1_xxxxxxxxxxxxxxxxxxxxx' \
  --from-literal=CLUSTER_ID='2a30d431-978e-4919-a052-2170dfb8ec05' \
  -n default
```

Luego actualizar tu deployment para usar el secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: biometria-facial-deployment
spec:
  template:
    spec:
      containers:
      - name: biometria-facial
        image: alex2698/ek-biometria-facial:v1.4.19
        env:
        - name: DIGITALOCEAN_ACCESS_TOKEN
          valueFrom:
            secretKeyRef:
              name: digitalocean-token
              key: DIGITALOCEAN_ACCESS_TOKEN
        - name: CLUSTER_ID
          valueFrom:
            secretKeyRef:
              name: digitalocean-token
              key: CLUSTER_ID
```

### Opción 2: Build args (NO recomendado para tokens sensibles)

Si necesitas que las variables estén en la imagen (menos seguro):

```bash
docker build \
  --build-arg DIGITALOCEAN_ACCESS_TOKEN='tu_token' \
  --build-arg CLUSTER_ID='tu_cluster_id' \
  -t alex2698/ek-biometria-facial:v1.4.19 .
```

⚠️ **IMPORTANTE**: Nunca subas tokens en variables de entorno de la imagen a Docker Hub público.

---

## 🧪 Probar la configuración

### Test 1: Verificar servicio de nodos potentes

```bash
curl -H "x-api-key: 3uREk@-_-SigMA.2025" \
  http://localhost:8000/api/nodo-potente/estado
```

Respuesta esperada:
```json
{
  "timestamp": "2026-01-...",
  "tiene_nodos_potentes": false,
  "pool_activo": null,
  "total_pools": 0,
  "total_nodos": 0,
  "pools": []
}
```

### Test 2: Activar un nodo potente

```bash
curl -X POST \
  -H "x-api-key: 3uREk@-_-SigMA.2025" \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "test-123",
    "size": "s-4vcpu-8gb",
    "count": 1,
    "cpus": "4vcpu",
    "memory": "8gb"
  }' \
  http://localhost:8000/api/nodo-potente/activar
```

---

## 🔒 Seguridad

### ✅ Buenas prácticas

1. **NUNCA** subas `.env` a git (ya está en `.gitignore`)
2. **NUNCA** incluyas tokens en la imagen de Docker
3. Usa Kubernetes Secrets para producción
4. Rota los tokens periódicamente
5. Usa tokens con permisos mínimos necesarios

### ❌ Qué NO hacer

- ❌ Hardcodear tokens en el código
- ❌ Subir `.env` a repositorios públicos
- ❌ Compartir tokens por email/chat
- ❌ Usar el mismo token para múltiples entornos

---

## 📚 Variables de entorno disponibles

| Variable | Requerido | Default | Descripción |
|----------|-----------|---------|-------------|
| `DIGITALOCEAN_ACCESS_TOKEN` | ✅ Sí | - | Token de API de DigitalOcean |
| `CLUSTER_ID` | ✅ Sí | `2a30d...` | ID del cluster de Kubernetes |
| `GOOGLE_APPLICATION_CREDENTIALS` | No | `/app/service-account.json` | Ruta al service account de Firebase |
| `BIOMETRIA_V2_ENABLED` | No | `true` | Habilita la API v2 de biometría |
| `MODEL_NAME` | No | `ArcFace` | Modelo de embeddings |
| `DETECTOR_BACKEND` | No | `retinaface` | Detector de rostros |
| `THRESHOLD` | No | `0.82` | Umbral de similitud |
| `WORKERS` | No | `2` | Número de workers de Gunicorn |

---

## 🆘 Solución de problemas

### Error: "DIGITALOCEAN_ACCESS_TOKEN no está configurado"

**Causa**: La variable de entorno no está disponible en el contenedor.

**Solución**:
```bash
# Verificar que .env existe
ls -la .env

# Verificar contenido (sin mostrar el token)
cat .env | grep DIGITALOCEAN | sed 's/=.*/=***/'

# Reiniciar el contenedor
docker compose down
docker compose up -d
```

### Error: "Request is missing required authentication credential"

**Causa**: El token es inválido o expiró.

**Solución**:
1. Genera un nuevo token en DigitalOcean
2. Actualiza el archivo `.env`
3. Reinicia el contenedor

### Los cambios en .env no se reflejan

**Solución**:
```bash
# Detener y eliminar contenedor
docker compose down

# Levantar de nuevo (recarga .env)
docker compose up -d
```
