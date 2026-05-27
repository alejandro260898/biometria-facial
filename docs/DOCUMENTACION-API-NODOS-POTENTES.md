# 📚 Documentación API: Gestión de Nodos Potentes y Eventos Programados

**Base URL:** `https://k8face.eurekasigma.com/api`  
**Autenticación:** Header `x-api-key: 3uREk@-_-SigMA.2025`  
**Versión:** 1.7.2601161  
**Cambio Mayor:** Estrategia Acumulativa para Eventos Simultáneos ⭐

---

## 🎯 Índice

1. [Contexto y Arquitectura](#contexto-y-arquitectura)
2. [Endpoints de Nodo Potente (Control Inmediato)](#endpoints-de-nodo-potente)
3. [Endpoints de Eventos Programados (CronJobs)](#endpoints-de-eventos-programados)
4. [Monitoreo y Estados](#monitoreo-y-estados)
5. [Flujos de Uso Completos](#flujos-de-uso-completos)
6. [Manejo de Errores](#manejo-de-errores)
7. [Consideraciones Técnicas](#consideraciones-técnicas)

---

## 🏗️ Contexto y Arquitectura

### Propósito
API para gestionar nodos Kubernetes en DigitalOcean de forma dinámica. Escala recursos automáticamente para eventos de reconocimiento facial masivo.

### Tecnologías
- **pydo**: SDK oficial de DigitalOcean para gestionar node pools
- **kubernetes SDK**: Para gestionar deployments, pods y nodos
- **FastAPI**: Framework asíncrono con BackgroundTasks
- **Kubernetes CronJobs**: Para programación de eventos

### Arquitectura de Operaciones
```
┌─────────────────────────────────────────────────────────┐
│ Cliente HTTP                                            │
└───────────────────┬─────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│ FastAPI Endpoint (respuesta inmediata < 1 seg)         │
└───────────────────┬─────────────────────────────────────┘
                    │
                    ├──► Background Task (2-5 min)
                    │    ├──► pydo: Crear/eliminar node pool
                    │    ├──► kubernetes SDK: Etiquetar nodos
                    │    └──► kubernetes SDK: Actualizar deployment
                    │
                    └──► Response: {"status": "processing"}
```

### ⭐ Estrategia Acumulativa para Eventos Simultáneos (v1.7+)

**Concepto clave:** Cada evento mantiene sus propios CronJobs, el backend gestiona la suma/resta automática.

#### Funcionamiento:

**1. Tracking de Eventos Activos:**
- Cada evento que se activa se guarda en las **annotations del deployment**
- Formato: `{"event_id": {replicas, count, size, cpus, memory, workers, activado_en}}`

**2. Activación (Lógica Acumulativa):**
```
Evento A activa → +3 réplicas, +1 nodo
  Backend: 0 + 3 = 3 réplicas totales ✅
  
Evento B activa → +4 réplicas, +2 nodos
  Backend: 3 + 4 = 7 réplicas totales ✅
  Nodos: 1 + 2 = 3 nodos totales ✅
```

**3. Desactivación (Lógica Decremental):**
```
Evento A desactiva → -3 réplicas, -1 nodo
  Backend: 7 - 3 = 4 réplicas restantes ✅
  Nodos: 3 - 1 = 2 nodos restantes ✅
  
Evento B desactiva → -4 réplicas, -2 nodos
  Backend: 4 - 4 = 0 eventos activos → Revertir a base ✅
```

#### Beneficios:

✅ **Sin colisiones:** Eventos simultáneos no se pisan entre sí  
✅ **Desactivación gradual:** Recursos se liberan cuando cada evento termina  
✅ **Relación 1:1:** 1 réplica por puerta de acceso  
✅ **Ahorro de costos:** Solo los recursos necesarios en cada momento  
✅ **Frontend simple:** Solo crear CronJobs individuales por evento  

#### Ejemplo Práctico:

```javascript
// Evento 1: Fiesta con 3 puertas (18:00-20:00)
POST /eventos/crear-cronjob {
  event_id: "fiesta-salon-a",
  start: "2026-01-16T18:00:00Z",
  end: "2026-01-16T20:00:00Z",
  replicas: 3,  // 3 puertas = 3 réplicas
  count: 1      // 1 nodo c-48-intel
}

// Evento 2: Concierto con 5 puertas (19:00-22:00)
POST /eventos/crear-cronjob {
  event_id: "concierto-auditorio",
  start: "2026-01-16T19:00:00Z",
  end: "2026-01-16T22:00:00Z",
  replicas: 5,  // 5 puertas = 5 réplicas
  count: 2      // +2 nodos más
}

// Timeline:
// 18:00 → Fiesta activa: 3 réplicas, 1 nodo
// 19:00 → Concierto activa: 8 réplicas totales (3+5), 3 nodos (1+2)
// 20:00 → Fiesta desactiva: 5 réplicas (8-3), 2 nodos (3-1)
// 22:00 → Concierto desactiva: 0 eventos → revertir a base
```

---

## 🔧 Endpoints de Nodo Potente

### 1. POST `/nodo-potente/activar`

Activa nodos potentes **inmediatamente** para un evento.

**Características:**
- ✅ Respuesta inmediata (< 1 seg)
- ⏱️ Proceso completo: 2-5 minutos
- 🔄 **Lógica acumulativa:** SUMA réplicas y nodos al total actual
- 📝 Guarda metadata del evento en annotations del deployment
- 🔄 Si existe pool activo → escala (aumenta count)
- ➕ Si no existe → crea nuevo pool

#### Request

```http
POST /api/nodo-potente/activar
Content-Type: application/json
x-api-key: 3uREk@-_-SigMA.2025
```

```json
{
  "event_id": "concierto-2026",
  "size": "s-4vcpu-8gb",
  "count": 2,
  "cpus": "4vcpu",
  "memory": "8gb",
  "workers": 6,
  "replicas": 1
}
```

**Parámetros:**

| Campo | Tipo | Requerido | Default | Validación | Descripción |
|-------|------|-----------|---------|------------|-------------|
| `event_id` | string | ✅ Sí | - | Alfanumérico + guiones, max 30 chars | ID único del evento |
| `size` | string | No | `"s-4vcpu-8gb"` | Slug válido de DO | Tamaño del nodo |
| `count` | integer | No | `1` | 1-10 | Número de nodos a AGREGAR ⭐ |
| `cpus` | string | No | `"4vcpu"` | Formato: `{num}vcpu` | CPUs del nodo |
| `memory` | string | No | `"8gb"` | Formato: `{num}gb` | Memoria del nodo |
| `workers` | integer | No | `4` | 1-20 | Workers de la app |
| `replicas` | integer | No | `1` | 1-50 | Réplicas a AGREGAR (1 por puerta) ⭐ |

#### Response 200 OK

```json
{
  "status": "processing",
  "mensaje": "Activación del nodo para evento 'concierto-2026' iniciada en background",
  "event_id": "concierto-2026",
  "configuracion": {
    "size": "s-4vcpu-8gb",
    "count": 2,
    "cpus": "4vcpu",
    "memory": "8gb",
    "workers": 6,
    "replicas": 1
  },
  "monitor_endpoint": "/api/nodo-potente/estado",
  "tiempo_estimado": "2-5 minutos",
  "timestamp": "2026-01-15T10:00:00.000Z"
}
```

#### Proceso Background

1. **Crear Node Pool** (30-60 seg)
   - Llama a `pydo.kubernetes.add_node_pool()`
   - Crea pool con nombre: `highpower-event-{event_id}`
   - Tags: `["highpower"]`

2. **Esperar Nodos Listos** (60-180 seg)
   - Polling cada 10 seg (max 10 min)
   - Verifica condición `Ready = True` en Kubernetes

3. **Etiquetar Nodos** (5-10 seg)
   - Agrega label: `doks.digitalocean.com/tag: highpower`
   - Permite que deployment use nodeSelector

4. **Actualizar Deployment** (10-20 seg)
   - JSON Patch al deployment
   - Agrega `nodeSelector` para forzar uso de nodos potentes
   - Actualiza recursos (CPU/memoria)
   - Actualiza WORKERS
   - Cambia anotación `evento-id`

5. **Reiniciar Pods** (20-40 seg)
   - Elimina pods actuales
   - Kubernetes crea nuevos pods en nodos potentes

---

### 2. DELETE `/nodo-potente/desactivar/{event_id}`

Desactiva y elimina nodos potentes de un evento.

#### Request

```http
DELETE /api/nodo-potente/desactivar/concierto-2026
x-api-key: 3uREk@-_-SigMA.2025
```

#### Response 200 OK

```json
{
  "status": "processing",
  "mensaje": "Desactivación del nodo para evento 'concierto-2026' iniciada en background",
  "event_id": "concierto-2026",
  "monitor_endpoint": "/api/nodo-potente/estado",
  "tiempo_estimado": "1-3 minutos",
  "timestamp": "2026-01-15T12:00:00.000Z"
}
```

#### Proceso Background

1. **Limpiar Etiquetas** (5-10 seg)
   - Remueve label `doks.digitalocean.com/tag` de nodos

2. **Eliminar Pool** (30-60 seg)
   - Llama a `pydo.kubernetes.delete_node_pool()`
   - DigitalOcean destruye los droplets

3. **Revertir Configuración** (si es el último pool)
   - JSON Patch al deployment
   - Remueve `nodeSelector`
   - Reduce recursos a configuración base
   - WORKERS = 2
   - Anotación `evento-id` = "base"

---

### 3. GET `/nodo-potente/estado`

Obtiene estado actual de nodos potentes **(Endpoint nuevo con pydo)**.

**Ventajas:**
- ⚡ Muy rápido (< 1 seg)
- ✅ Verifica si pool se creó en DigitalOcean
- 📊 Información detallada de node pools

#### Request

```http
GET /api/nodo-potente/estado
x-api-key: 3uREk@-_-SigMA.2025
```

#### Response 200 OK

```json
{
  "timestamp": "2026-01-15T01:44:43.047628",
  "tiene_nodos_potentes": true,
  "pool_activo": {
    "id": "c827619f-e42e-4b91-80f8-b7bcd8656ea2",
    "name": "highpower-event-concierto-2026",
    "count": 2,
    "size": "s-4vcpu-8gb",
    "tags": ["highpower", "k8s", "k8s:worker"],
    "nodes": [
      {
        "id": "115ea9f3-b6d3-4e3d-9869-6d6c7cc48436",
        "name": "highpower-event-concierto-2026-k34vr",
        "status": {"state": "running"},
        "droplet_id": "544444882",
        "created_at": "2026-01-15T01:42:03Z",
        "updated_at": "2026-01-15T01:43:53Z"
      },
      {
        "id": "...",
        "name": "highpower-event-concierto-2026-k7x2w",
        "status": {"state": "running"},
        "droplet_id": "544444883",
        "created_at": "2026-01-15T01:42:03Z",
        "updated_at": "2026-01-15T01:43:53Z"
      }
    ],
    "auto_scale": false
  },
  "total_pools": 1,
  "total_nodos": 2,
  "pools": [...],
  "eventos_activos": 2,
  "eventos": ["fiesta-salon-a", "concierto-auditorio"],
  "replicas_totales": 8,
  "nodos_totales": 3,
  "eventos_detalle": {
    "fiesta-salon-a": {
      "replicas": 3,
      "count": 1,
      "size": "c-48-intel",
      "cpus": "44vcpu",
      "memory": "90gb",
      "workers": 12,
      "activado_en": "2026-01-16T18:00:00Z"
    },
    "concierto-auditorio": {
      "replicas": 5,
      "count": 2,
      "size": "c-48-intel",
      "cpus": "44vcpu",
      "memory": "90gb",
      "workers": 12,
      "activado_en": "2026-01-16T19:00:00Z"
    }
  },
  "kubernetes_disponible": true,
  "nota": null
}
```

**Campos Clave:**
- `tiene_nodos_potentes`: `true` si hay al menos 1 pool potente
- `pool_activo`: Pool con más nodos (el principal)
- `nodes[].status.state`: `"running"` cuando el nodo está activo
- `total_nodos`: Suma de nodos en todos los pools

---

### 4. GET `/infra/highpower/estatus`

Obtiene estado detallado de infraestructura **(Endpoint legacy)**.

**Ventajas:**
- ✅ Verifica deployment correctamente configurado
- ✅ Valida que pods estén en nodos potentes
- 📊 Estados claros: `ready`, `degraded`, `down`

#### Request

```http
GET /api/infra/highpower/estatus
x-api-key: 3uREk@-_-SigMA.2025
```

#### Response 200 OK

```json
{
  "node": {
    "found": true,
    "name": "highpower-event-concierto-2026-k34vr",
    "ready": true,
    "schedulable": true,
    "labels": {
      "doks.digitalocean.com/node-pool": "highpower-event-concierto-2026",
      "doks.digitalocean.com/tag": "highpower",
      "node.kubernetes.io/instance-type": "s-4vcpu-8gb"
    },
    "taints": [],
    "capacity": {
      "cpu": "4",
      "memory": "8131280Ki"
    },
    "allocatable": {
      "cpu": "3900m",
      "memory": "6694Mi"
    },
    "warnings": []
  },
  "deployment": {
    "name": "biometria-facial-deployment",
    "desired": 1,
    "available": 1,
    "podsOnHighpower": 1,
    "nodeAffinityOk": true,
    "tolerationsOk": true,
    "warnings": []
  },
  "service": {
    "name": "biometria-facial-service",
    "readyEndpoints": 1,
    "warnings": []
  },
  "overall": "ready",
  "suggestions": []
}
```

**Estados de `overall`:**

| Estado | Significado | Acción |
|--------|-------------|--------|
| `"ready"` | ✅ Todo funcionando correctamente | Continuar usando |
| `"degraded"` | ⚠️ Parcialmente funcional (warnings) | Revisar `warnings` |
| `"down"` | ❌ No funcional | Escalar o reiniciar |

**Posibles `warnings`:**
- `"No high-power nodes found"`: No hay nodos potentes
- `"Deployment has no pods on high-power nodes"`: Pods no migraron
- `"Service has no ready endpoints"`: Service sin endpoints
- `"Node is not ready"`: Nodo en estado no listo

---

## 📅 Endpoints de Eventos Programados

### 1. POST `/eventos/crear-cronjob`

Programa activación/desactivación automática para un evento futuro.

#### Request

```http
POST /api/eventos/crear-cronjob
Content-Type: application/json
x-api-key: 3uREk@-_-SigMA.2025
```

```json
{
  "event_id": "concierto-2026",
  "start": "2026-02-20T18:00:00Z",
  "end": "2026-02-20T23:00:00Z",
  "count": 3,
  "workers": 8,
  "size": "s-8vcpu-16gb"
}
```

**Validaciones:**
- `end` debe ser posterior a `start`
- Fechas deben ser ISO8601 con timezone (se convierten a UTC)

#### Response 200 OK

```json
{
  "status": "processing",
  "mensaje": "CronJobs para evento 'concierto-2026' en proceso de creación",
  "event_id": "concierto-2026",
  "start_time": "2026-02-20T18:00:00+00:00",
  "end_time": "2026-02-20T23:00:00+00:00",
  "monitor_endpoint": "/api/eventos/cronjobs",
  "timestamp": "2026-01-15T10:00:00.000Z"
}
```

#### CronJobs Creados

**Activación:** `activate-event-{event_id}`
- Schedule: `{min} {hour} {day} {month} *`
- Ejecuta: `curl POST /api/nodo-potente/activar`

**Desactivación:** `deactivate-event-{event_id}`
- Schedule: `{min} {hour} {day} {month} *`
- Ejecuta: `curl DELETE /api/nodo-potente/desactivar/{event_id}`

---

### 2. DELETE `/eventos/cronjob/{event_id}`

Cancela un evento programado (elimina CronJobs).

#### Response 200 OK

```json
{
  "mensaje": "Evento 'concierto-2026' cancelado exitosamente",
  "cronjobs_eliminados": 2,
  "detalles": [
    {"name": "activate-event-concierto-2026", "deleted": true},
    {"name": "deactivate-event-concierto-2026", "deleted": true}
  ],
  "timestamp": "2026-01-15T10:00:00.000Z"
}
```

---

### 3. PATCH `/eventos/cronjob/{event_id}/suspender`

Pausa CronJobs sin eliminarlos (útil para posponer).

#### Response 200 OK

```json
{
  "mensaje": "Evento 'concierto-2026' suspendido exitosamente",
  "cronjobs_suspendidos": 2,
  "detalles": [
    {"name": "activate-event-concierto-2026", "suspended": true},
    {"name": "deactivate-event-concierto-2026", "suspended": true}
  ],
  "timestamp": "2026-01-15T10:00:00.000Z"
}
```

---

### 4. PATCH `/eventos/cronjob/{event_id}/reactivar`

Reanuda CronJobs suspendidos.

---

### 5. GET `/eventos/cronjobs`

Lista todos los eventos programados.

#### Response 200 OK

```json
{
  "total_eventos": 2,
  "eventos": {
    "concierto-2026": {
      "activator": {
        "name": "activate-event-concierto-2026",
        "schedule": "0 18 20 2 *",
        "suspended": false,
        "last_schedule": null,
        "active": false
      },
      "deactivator": {
        "name": "deactivate-event-concierto-2026",
        "schedule": "0 23 20 2 *",
        "suspended": false,
        "last_schedule": "2026-02-20T23:00:00Z",
        "active": false
      }
    }
  },
  "timestamp": "2026-01-15T10:00:00.000Z"
}
```

---

### 6. GET `/eventos/cronjob/{event_id}`

Obtiene detalles de un evento específico.

---

## 📊 Monitoreo y Estados

### Estrategia de Monitoreo Dual

Para un monitoreo robusto, **usa AMBOS endpoints** en secuencia:

```
┌─────────────────────────────────────────────────────────┐
│ 1. POST /nodo-potente/activar                          │
│    Response: {"status": "processing"}                   │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│ 2. Polling: GET /nodo-potente/estado (cada 10s)       │
│    Objetivo: Verificar que pool se creó en DO          │
│    Condición: nodes[].status.state = "running"         │
│    Duración: 1-3 minutos                                │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│ 3. Esperar 503 Service Unavailable (30-60 seg)        │
│    Razón: Pods migrando a nodos potentes              │
│    Acción: Continuar polling, NO abortar              │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│ 4. Polling: GET /infra/highpower/estatus (cada 15s)   │
│    Objetivo: Verificar estado completo                 │
│    Condición: overall = "ready"                        │
│    Duración: 1-2 minutos                                │
└────────────────┬────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────┐
│ ✅ Sistema Listo - Usar API normalmente                │
└─────────────────────────────────────────────────────────┘
```

### Flujo de Estados Completo

#### Fase 1: Creación de Pool (1-3 min)

**Endpoint:** `/nodo-potente/estado`

```javascript
// Polling cada 10 segundos
const checkPoolCreated = setInterval(async () => {
  const estado = await fetch('/api/nodo-potente/estado', {headers});
  const data = await estado.json();
  
  if (data.tiene_nodos_potentes) {
    const myPool = data.pools.find(p => p.name.includes('mi-evento'));
    
    if (myPool && myPool.nodes.length > 0) {
      const allRunning = myPool.nodes.every(n => n.status.state === 'running');
      
      if (allRunning) {
        console.log('✅ Pool creado, nodos running');
        clearInterval(checkPoolCreated);
        // Pasar a Fase 2
      }
    }
  }
}, 10000);
```

#### Fase 2: Período de Indisponibilidad (30-60 seg)

**Estado Esperado:** HTTP 503 Service Unavailable

**Razón:**
- Deployment se está actualizando
- Pods antiguos terminando
- Pods nuevos iniciando en nodos potentes
- Probes (readiness/liveness) aún no pasan

**Acción:** **NO abortar**, es comportamiento normal.

```javascript
// Manejo del 503 temporal
async function fetchWithRetry(url, options, maxRetries = 6) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const response = await fetch(url, options);
      
      if (response.status === 503) {
        console.log(`⏳ Servicio temporalmente no disponible (${i+1}/${maxRetries})`);
        console.log('   Pods migrando a nodos potentes...');
        await sleep(10000); // Esperar 10 segundos
        continue;
      }
      
      return response;
      
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await sleep(10000);
    }
  }
  throw new Error('Max retries exceeded');
}
```

#### Fase 3: Verificación de Estado (1-2 min)

**Endpoint:** `/infra/highpower/estatus`

```javascript
// Polling cada 15 segundos
const checkInfraReady = setInterval(async () => {
  try {
    const response = await fetchWithRetry('/api/infra/highpower/estatus', {headers});
    
    if (response.ok) {
      const data = await response.json();
      
      console.log(`Estado infraestructura: ${data.overall}`);
      
      if (data.overall === 'ready') {
        console.log('✅ Sistema completamente listo');
        clearInterval(checkInfraReady);
        // Iniciar uso de API
        
      } else if (data.overall === 'degraded') {
        console.warn('⚠️ Sistema degradado:', data.warnings);
        // Decidir si continuar o esperar
        
      } else if (data.overall === 'down') {
        console.error('❌ Sistema caído:', data);
        clearInterval(checkInfraReady);
        // Manejar error
      }
    }
    
  } catch (error) {
    console.error('Error verificando infraestructura:', error);
  }
}, 15000);
```

### Tabla de Tiempos Esperados

| Fase | Endpoint | Duración | Polling | Condición Éxito |
|------|----------|----------|---------|-----------------|
| 1. Pool Creado | `/nodo-potente/estado` | 1-3 min | 10s | `nodes[].status.state = "running"` |
| 2. Migración | `/infra/highpower/estatus` | 30-60s | 10s | Tolerar 503 |
| 3. Verificación | `/infra/highpower/estatus` | 1-2 min | 15s | `overall = "ready"` |
| **Total** | - | **2-6 min** | - | - |

---

## 🔄 Flujos de Uso Completos

### Flujo 1: Activación Inmediata Robusta

```javascript
async function activarNodoPotente(eventId, config) {
  console.log('🚀 Iniciando activación de nodo potente...');
  
  // 1. Activar nodo
  const activarResp = await fetch('/api/nodo-potente/activar', {
    method: 'POST',
    headers: {
      'x-api-key': API_KEY,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      event_id: eventId,
      ...config
    })
  });
  
  const activarData = await activarResp.json();
  console.log('✅ Activación iniciada:', activarData.mensaje);
  
  // 2. FASE 1: Verificar pool creado (1-3 min)
  console.log('⏳ Fase 1: Esperando creación de pool...');
  
  await new Promise((resolve, reject) => {
    let intentos = 0;
    const maxIntentos = 30; // 5 minutos máximo
    
    const interval = setInterval(async () => {
      try {
        const estado = await fetch('/api/nodo-potente/estado', {
          headers: {'x-api-key': API_KEY}
        });
        const data = await estado.json();
        
        if (data.tiene_nodos_potentes) {
          const miPool = data.pools.find(p => p.name.includes(eventId));
          
          if (miPool && miPool.nodes.length > 0) {
            const todosRunning = miPool.nodes.every(
              n => n.status.state === 'running'
            );
            
            if (todosRunning) {
              console.log(`✅ Pool creado: ${miPool.nodes.length} nodos running`);
              clearInterval(interval);
              resolve();
              return;
            }
          }
        }
        
        intentos++;
        if (intentos >= maxIntentos) {
          clearInterval(interval);
          reject(new Error('Timeout esperando pool'));
        }
        
        console.log(`   Esperando... (${intentos}/${maxIntentos})`);
        
      } catch (error) {
        console.error('Error verificando estado:', error);
      }
    }, 10000); // Cada 10 segundos
  });
  
  // 3. FASE 2: Esperar migración (30-60 seg con posible 503)
  console.log('⏳ Fase 2: Esperando migración de pods...');
  await sleep(30000); // Esperar 30 segundos antes de verificar
  
  // 4. FASE 3: Verificar infraestructura lista (1-2 min)
  console.log('⏳ Fase 3: Verificando infraestructura completa...');
  
  await new Promise((resolve, reject) => {
    let intentos = 0;
    const maxIntentos = 12; // 3 minutos máximo
    
    const interval = setInterval(async () => {
      try {
        const response = await fetch('/api/infra/highpower/estatus', {
          headers: {'x-api-key': API_KEY}
        });
        
        if (response.status === 503) {
          console.log('   ⏳ Servicio temporalmente no disponible (pods migrando)');
          intentos++;
          return;
        }
        
        if (response.ok) {
          const data = await response.json();
          
          console.log(`   Estado: ${data.overall}`);
          
          if (data.overall === 'ready') {
            console.log('✅ Infraestructura completamente lista');
            clearInterval(interval);
            resolve(data);
            return;
          }
          
          if (data.overall === 'degraded') {
            console.warn('⚠️ Sistema degradado:', data.warnings);
          }
        }
        
        intentos++;
        if (intentos >= maxIntentos) {
          clearInterval(interval);
          reject(new Error('Timeout esperando infraestructura ready'));
        }
        
      } catch (error) {
        console.error('Error verificando infraestructura:', error);
        intentos++;
      }
    }, 15000); // Cada 15 segundos
  });
  
  console.log('🎉 Nodo potente completamente activo y listo para usar');
  return true;
}

// Uso
try {
  await activarNodoPotente('mi-evento', {
    count: 2,
    workers: 6
  });
  
  // Ahora puedes usar la API normalmente
  await procesarReconocimientoFacialMasivo();
  
} catch (error) {
  console.error('❌ Error activando nodo potente:', error);
}
```

### Flujo 2: Desactivación con Verificación

```javascript
async function desactivarNodoPotente(eventId) {
  console.log('🔄 Iniciando desactivación de nodo potente...');
  
  // 1. Desactivar
  const desactivarResp = await fetch(`/api/nodo-potente/desactivar/${eventId}`, {
    method: 'DELETE',
    headers: {'x-api-key': API_KEY}
  });
  
  const data = await desactivarResp.json();
  console.log('✅ Desactivación iniciada:', data.mensaje);
  
  // 2. Verificar eliminación (cada 15 seg, max 5 min)
  await new Promise((resolve) => {
    let intentos = 0;
    const maxIntentos = 20;
    
    const interval = setInterval(async () => {
      const estado = await fetch('/api/nodo-potente/estado', {
        headers: {'x-api-key': API_KEY}
      });
      const estadoData = await estado.json();
      
      const miPool = estadoData.pools.find(p => p.name.includes(eventId));
      
      if (!miPool) {
        console.log('✅ Pool eliminado exitosamente');
        clearInterval(interval);
        resolve();
        return;
      }
      
      intentos++;
      if (intentos >= maxIntentos) {
        console.warn('⚠️ Timeout, pero desactivación puede continuar en background');
        clearInterval(interval);
        resolve();
      }
      
      console.log(`   Pool aún existe, esperando... (${intentos}/${maxIntentos})`);
    }, 15000);
  });
  
  console.log('🎉 Nodo potente desactivado');
}
```

### Flujo 3: Evento Programado

```javascript
async function programarEvento(evento) {
  // 1. Crear CronJobs
  const response = await fetch('/api/eventos/crear-cronjob', {
    method: 'POST',
    headers: {
      'x-api-key': API_KEY,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      event_id: evento.id,
      start: evento.fechaInicio.toISOString(),
      end: evento.fechaFin.toISOString(),
      count: evento.nodosRequeridos,
      workers: evento.workersRequeridos
    })
  });
  
  const data = await response.json();
  console.log('✅ Evento programado:', data.mensaje);
  console.log(`   Inicio: ${data.start_time}`);
  console.log(`   Fin: ${data.end_time}`);
  
  // 2. Guardar en BD para seguimiento
  await db.eventos.create({
    id: evento.id,
    cronjobActivacion: `activate-event-${evento.id}`,
    cronjobDesactivacion: `deactivate-event-${evento.id}`,
    estado: 'programado'
  });
  
  return data;
}

// Cancelar evento
async function cancelarEvento(eventId) {
  const response = await fetch(`/api/eventos/cronjob/${eventId}`, {
    method: 'DELETE',
    headers: {'x-api-key': API_KEY}
  });
  
  const data = await response.json();
  console.log(`✅ ${data.cronjobs_eliminados} CronJobs eliminados`);
  
  await db.eventos.update(eventId, {estado: 'cancelado'});
}
```

---

## ⚠️ Manejo de Errores

### Errores Comunes

#### 1. HTTP 403 Forbidden

```json
{
  "detail": "API key inválida"
}
```

**Solución:** Verificar header `x-api-key`.

---

#### 2. HTTP 503 Service Unavailable (Temporal)

**Causa:** Pods migrando durante actualización del deployment.

**Duración:** 30-60 segundos.

**Solución:** Implementar retry con backoff.

```javascript
async function fetchWithRetry(url, options, maxRetries = 6) {
  for (let i = 0; i < maxRetries; i++) {
    const response = await fetch(url, options);
    
    if (response.status === 503) {
      console.log(`⏳ Retry ${i+1}/${maxRetries}: Servicio temporalmente no disponible`);
      await sleep(10000);
      continue;
    }
    
    return response;
  }
  
  throw new Error('Service unavailable after max retries');
}
```

---

#### 3. HTTP 500 Internal Server Error

**Causas posibles:**
- Error conectando con DigitalOcean
- Error en Kubernetes API
- Timeout en operación

**Response:**
```json
{
  "detail": "Error activando nodo potente: Connection timeout"
}
```

**Solución:**
- Verificar conectividad con DigitalOcean
- Revisar logs: `kubectl logs deployment/biometria-facial-deployment`
- Reintentar operación

---

#### 4. HTTP 404 Not Found

```json
{
  "detail": "No se encontraron CronJobs para el evento 'mi-evento'"
}
```

**Causas:**
- Evento no existe
- CronJobs ya fueron eliminados
- Error de tipeo en event_id

---

### Timeout Handling

```javascript
async function activarConTimeout(eventId, config, timeoutMs = 360000) {
  return Promise.race([
    activarNodoPotente(eventId, config),
    new Promise((_, reject) => 
      setTimeout(() => reject(new Error('Timeout')), timeoutMs)
    )
  ]);
}

// Uso
try {
  await activarConTimeout('mi-evento', {count: 2}, 6 * 60 * 1000); // 6 min
} catch (error) {
  if (error.message === 'Timeout') {
    console.error('❌ Operación excedió tiempo máximo de espera');
    // Verificar estado manualmente con /nodo-potente/estado
  }
}
```

---

## 🔧 Consideraciones Técnicas

### Tamaños de Nodos Disponibles

| Slug | vCPUs | RAM | Precio/hora | Uso Recomendado |
|------|-------|-----|-------------|-----------------|
| `s-2vcpu-4gb` | 2 | 4GB | $0.03 | < 100 personas |
| `s-4vcpu-8gb` | 4 | 8GB | $0.06 | 100-500 personas ⭐ |
| `s-8vcpu-16gb` | 8 | 16GB | $0.12 | 500-2000 personas |
| `s-16vcpu-32gb` | 16 | 32GB | $0.24 | > 2000 personas |

### Límites y Cuotas

- **Max nodos por pool:** 10
- **Max pools simultáneos:** Sin límite (limitado por cuota de DO)
- **Timeout creación pool:** 10 minutos
- **Timeout eliminación pool:** 5 minutos
- **Intervalo mínimo entre operaciones:** 30 segundos

### Mejores Prácticas

1. **Siempre usar monitoreo dual** (`/nodo-potente/estado` + `/infra/highpower/estatus`)
2. **Implementar retry logic** para manejar 503 temporal
3. **Usar timeouts generosos** (6-10 minutos para activación completa)
4. **Validar fechas** en eventos programados (timezone-aware)
5. **Sanitizar event_id** antes de enviar (alfanumérico + guiones)
6. **Guardar event_id en BD** para rastreo y limpieza
7. **Limpiar nodos potentes** después de eventos
8. **Monitorear costos** de DigitalOcean (nodos se cobran por hora)

### Variables de Entorno

```bash
# Para CronJobs (dentro del cluster)
API_INTERNAL_URL=http://biometria-facial-service.default.svc.cluster.local:80

# Para cliente externo
API_EXTERNAL_URL=https://k8face.eurekasigma.com/api

# Autenticación
X_API_KEY=3uREk@-_-SigMA.2025
```

---

## 📞 Soporte

**Versión Actual:** 1.7.2601161  
**Última Actualización:** 2026-01-16  
**Último Cambio:** Estrategia Acumulativa para Eventos Simultáneos (réplicas/nodos se suman y restan automáticamente)

Para reportar problemas o solicitar funcionalidades, revisar logs:

```bash
# Logs de la API
kubectl logs -f deployment/biometria-facial-deployment -n default

# Logs de CronJobs
kubectl logs -l app=biometria-facial -n kube-system

# Estado del cluster
kubectl get nodes -o wide
kubectl get pods -o wide
```

---

**🎉 ¡Listo para escalar dinámicamente tu infraestructura de reconocimiento facial!**
