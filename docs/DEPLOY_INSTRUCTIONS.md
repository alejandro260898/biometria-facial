# 🚀 Instrucciones de Deployment - v1.7.2601161

## 📝 Cambios Realizados

### Cambio Mayor: Estrategia Acumulativa para Eventos Simultáneos ⭐
- **Problema:** Eventos simultáneos pisaban las réplicas y nodos de otros eventos
- **Causa:** Cada activación sobrescribía el estado anterior en lugar de sumarse
- **Solución:** Implementación de lógica acumulativa/decremental con tracking en annotations

### Archivos Modificados:
1. ✅ `app/services/nodo_potente_service.py` - Lógica acumulativa/decremental completa
   - Nuevos métodos: `_obtener_eventos_activos()`, `_guardar_eventos_activos()`, `_calcular_totales_eventos()`
   - `crear_o_replicar_nodo_potente()` ahora SUMA réplicas y nodos
   - `eliminar_nodo_potente_evento()` ahora RESTA réplicas y nodos
   - Tracking de eventos en annotations del deployment
2. ✅ `app/main.py` - Versión actualizada a `1.7.2601161`
3. ✅ `Dockerfile.kubectl` - Referencia a nueva versión

---

## 🔨 Comandos para Construir y Desplegar

### Paso 1: Construir imagen base
```bash
docker build -t alex2698/ek-biometria-facial:v1.7.2601161 .
```

### Paso 2: Subir imagen base a Docker Hub
```bash
docker push alex2698/ek-biometria-facial:v1.7.2601161
```

### Paso 3: Construir imagen con kubectl
```bash
docker build -t alex2698/ek-biometria-facial:v1.7.2601161-kubectl -f Dockerfile.kubectl .
```

### Paso 4: Subir imagen con kubectl
```bash
docker push alex2698/ek-biometria-facial:v1.7.2601161-kubectl
```

### Paso 5: Actualizar deployment en Kubernetes
```bash
kubectl set image deployment/biometria-facial-deployment api-biometria=alex2698/ek-biometria-facial:v1.7.2601161-kubectl -n default
```

### Paso 6: Verificar el despliegue
```bash
# Ver estado del rollout
kubectl rollout status deployment/biometria-facial-deployment -n default

# Ver pods
kubectl get pods -n default -l app=biometria-facial

# Ver logs del nuevo pod
kubectl logs -f deployment/biometria-facial-deployment -n default
```

---

## ✅ Verificación Post-Deployment

### 1. Probar activación inmediata con payload complejo
```bash
curl -X POST "https://k8face.eurekasigma.com/api/nodo-potente/activar" \
  -H "x-api-key: 3uREk@-_-SigMA.2025" \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "test-complejo",
    "size": "c-48-intel",
    "cpus": "44vcpu",
    "memory": "90gb",
    "count": 1,
    "workers": 12,
    "replicas": 1
  }'
```

Respuesta esperada:
```json
{
  "status": "processing",
  "mensaje": "Activación del nodo para evento 'test-complejo' iniciada en background",
  ...
}
```

### 2. Crear CronJob con payload complejo
```bash
curl -X POST "https://k8face.eurekasigma.com/api/eventos/crear-cronjob" \
  -H "x-api-key: 3uREk@-_-SigMA.2025" \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "test-cronjob-complejo",
    "start": "2026-01-16T10:00:00Z",
    "end": "2026-01-16T12:00:00Z",
    "size": "c-48-intel",
    "cpus": "44vcpu",
    "memory": "90gb",
    "count": 1,
    "workers": 12,
    "replicas": 1
  }'
```

### 3. Verificar CronJob creado correctamente
```bash
# Listar CronJobs
kubectl get cronjobs -n kube-system | grep test-cronjob-complejo

# Ver detalle del CronJob de activación
kubectl describe cronjob activate-event-test-cronjob-complejo -n kube-system
```

**Verificar que el comando curl en el CronJob use comillas simples:**
```yaml
spec:
  containers:
  - args:
    - |
      curl -X POST "..." \
        -d '{"event_id":"test-cronjob-complejo",...}' \  # <-- Comillas simples aquí
        -v
```

### 4. Monitorear ejecución del CronJob (cuando se dispare)
```bash
# Ver Jobs creados por el CronJob
kubectl get jobs -n kube-system | grep activate-event-test-cronjob-complejo

# Ver logs del Job (reemplazar JOB_NAME)
kubectl logs job/JOB_NAME -n kube-system
```

Debe ver:
```
Activando nodo potente para evento: test-cronjob-complejo
* Connection #0 to host biometria-facial-service.default.svc.cluster.local left intact
{"status":"processing",...}
Activación completada
```

### 5. Limpiar pruebas
```bash
# Desactivar nodo de prueba
curl -X DELETE "https://k8face.eurekasigma.com/api/nodo-potente/desactivar/test-complejo" \
  -H "x-api-key: 3uREk@-_-SigMA.2025"

# Cancelar CronJob de prueba
curl -X DELETE "https://k8face.eurekasigma.com/api/eventos/cronjob/test-cronjob-complejo" \
  -H "x-api-key: 3uREk@-_-SigMA.2025"
```

---

## 🎯 Diferencia Técnica del Fix

### ANTES (Problemático):
```python
payload_json = json.dumps(payload).replace('"', '\\"')
# Resultado: {\"size\": \"c-48-intel\", \"cpus\": \"44vcpu\"...}

curl -d "{payload_json}"  # Comillas dobles → bash interpreta escapes
```

**Problema:** Bash interpreta `\"` dentro de comillas dobles de forma inconsistente. Con payloads complejos se corrompe el JSON.

### DESPUÉS (Robusto):
```python
payload_json = json.dumps(payload)
# Resultado: {"size": "c-48-intel", "cpus": "44vcpu"...}

curl -d '{payload_json}'  # Comillas simples → bash NO interpreta NADA
```

**Solución:** Comillas simples en bash pasan el contenido literalmente. El JSON llega intacto al endpoint.

---

## 🔍 Troubleshooting

### Si el build de la imagen base falla:
```bash
# Verificar que estés en el directorio correcto
pwd  # Debe mostrar: .../ek-biometria-facial

# Verificar que el Dockerfile existe
ls -la Dockerfile
```

### Si el push falla con "unauthorized":
```bash
# Login a Docker Hub
docker login

# Reintentar push
docker push alex2698/ek-biometria-facial:v1.6.2601148
```

### Si el CronJob sigue sin crear nodos:
```bash
# Ver logs del pod del CronJob Job cuando se ejecute
kubectl get jobs -n kube-system -w  # Watch para ver cuando se crea

# Una vez creado el Job, ver sus logs
kubectl logs job/<JOB_NAME> -n kube-system

# El log debe mostrar la respuesta 200 de la API con {"status":"processing"}
```

---

## 📊 Prueba Final Completa

Para asegurar que todo funciona, ejecuta este test end-to-end:

```bash
# 1. Crear evento programado para dentro de 5 minutos
FECHA_INICIO=$(date -u -d '+5 minutes' +"%Y-%m-%dT%H:%M:%SZ")
FECHA_FIN=$(date -u -d '+10 minutes' +"%Y-%m-%dT%H:%M:%SZ")

curl -X POST "https://k8face.eurekasigma.com/api/eventos/crear-cronjob" \
  -H "x-api-key: 3uREk@-_-SigMA.2025" \
  -H "Content-Type: application/json" \
  -d "{
    \"event_id\": \"final-test\",
    \"start\": \"$FECHA_INICIO\",
    \"end\": \"$FECHA_FIN\",
    \"size\": \"c-48-intel\",
    \"cpus\": \"44vcpu\",
    \"memory\": \"90gb\",
    \"count\": 1,
    \"workers\": 12,
    \"replicas\": 1
  }"

# 2. Esperar 5-6 minutos

# 3. Verificar que el nodo se creó
curl -X GET "https://k8face.eurekasigma.com/api/nodo-potente/estado" \
  -H "x-api-key: 3uREk@-_-SigMA.2025" | jq '.pool_activo.name'

# Debe mostrar: "highpower-event-final-test"

# 4. Limpiar
curl -X DELETE "https://k8face.eurekasigma.com/api/eventos/cronjob/final-test" \
  -H "x-api-key: 3uREk@-_-SigMA.2025"

curl -X DELETE "https://k8face.eurekasigma.com/api/nodo-potente/desactivar/final-test" \
  -H "x-api-key: 3uREk@-_-SigMA.2025"
```

---

## ✅ Checklist de Deployment

- [ ] Construir imagen base `v1.6.2601148`
- [ ] Push imagen base a Docker Hub
- [ ] Construir imagen kubectl `v1.6.2601148-kubectl`
- [ ] Push imagen kubectl a Docker Hub
- [ ] Actualizar deployment en Kubernetes
- [ ] Verificar pods levantados correctamente
- [ ] Probar activación inmediata con payload complejo
- [ ] Crear CronJob de prueba con payload complejo
- [ ] Verificar comando curl en CronJob usa comillas simples
- [ ] Monitorear ejecución del CronJob (si es pronto)
- [ ] Limpiar recursos de prueba

---

## 🆕 **Explicación de la Nueva Estrategia Acumulativa**

### **¿Qué cambió?**

**ANTES (v1.6.x - PROBLEMA):**
```javascript
// Evento A: 3 puertas (18:00-20:00)
POST /activar → {replicas: 3, count: 1}
// Estado: 3 réplicas totales

// Evento B: 4 puertas (19:00-22:00)
POST /activar → {replicas: 4, count: 2}
// ❌ Estado: 4 réplicas totales (sobrescribió las 3 anteriores)
```

**AHORA (v1.7.x - SOLUCIÓN):**
```javascript
// Evento A: 3 puertas (18:00-20:00)
POST /activar → {replicas: 3, count: 1}
// ✅ Estado: 3 réplicas totales
// ✅ Guardado en annotations: {"evento-a": {replicas: 3, count: 1}}

// Evento B: 4 puertas (19:00-22:00)
POST /activar → {replicas: 4, count: 2}
// ✅ Estado: 7 réplicas totales (3 + 4)
// ✅ Guardado en annotations: {"evento-a": {...}, "evento-b": {replicas: 4, count: 2}}
```

### **Flujo Completo:**

```bash
18:00 → Evento A activa (3 réplicas, 1 nodo)
        Backend suma: 0 + 3 = 3 réplicas totales

19:00 → Evento B activa (4 réplicas, 2 nodos)
        Backend suma: 3 + 4 = 7 réplicas totales
        Nodos: 1 + 2 = 3 nodos totales

20:00 → Evento A desactiva
        Backend resta: 7 - 3 = 4 réplicas totales
        Nodos: 3 - 1 = 2 nodos totales

22:00 → Evento B desactiva
        Backend resta: 4 - 4 = 0 eventos activos
        → Revertir a configuración base
```

### **Beneficios:**

1. ✅ **Tracking preciso:** Cada evento mantiene su metadata
2. ✅ **Desactivación gradual:** Recursos se liberan cuando cada evento termina
3. ✅ **Sin sobre-provisión:** Solo los recursos necesarios en cada momento
4. ✅ **Frontend simple:** Solo crear CronJobs individuales, el backend gestiona todo
5. ✅ **Ahorro de costos:** No hay desperdicio de recursos entre eventos

### **Nuevo Endpoint de Estado:**

```bash
curl -X GET "https://k8face.eurekasigma.com/api/nodo-potente/estado" \
  -H "x-api-key: 3uREk@-_-SigMA.2025"
```

**Respuesta ahora incluye:**
```json
{
  "eventos_activos": 2,
  "eventos": ["evento-a", "evento-b"],
  "replicas_totales": 7,
  "nodos_totales": 3,
  "eventos_detalle": {
    "evento-a": {
      "replicas": 3,
      "count": 1,
      "size": "c-48-intel",
      "activado_en": "2026-01-16T18:00:00Z"
    },
    "evento-b": {
      "replicas": 4,
      "count": 2,
      "size": "c-48-intel",
      "activado_en": "2026-01-16T19:00:00Z"
    }
  }
}
```

---

**🎉 ¡Listo para desplegar! La estrategia acumulativa está completa.**
