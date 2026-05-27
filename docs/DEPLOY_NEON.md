# Configuración de Neon en producción

Guía para configurar `DATABASE_URL` (Neon PostgreSQL) en los dos entornos de despliegue.

---

## 1. Docker Compose — Registro (facerecognition.eurekasigma.com:8000)

### Pasos en el servidor (vía SSH)

1. **Conectarte al servidor:**
   ```bash
   ssh root@eurekasigma  # o tu comando de conexión
   cd /home/facerecognition.eurekasigma.com/public_html
   ```

2. **Crear archivo `.env` con la URL de Neon:**
   ```bash
   # Si no existe .env, créalo:
   echo 'DATABASE_URL=postgresql://user:password@host.neon.tech/database?sslmode=require' > .env
   
   # O edita manualmente:
   nano .env
   ```
   Sustituye la URL por tu `DATABASE_URL` real de Neon Console.

3. **Actualizar `docker-compose.yml`** para que use el `.env`:
   ```yaml
   services:
     ek-api-biometria-facial:
       image: alex2698/ek-biometria-facial:v1.8.2603091-kubectl
       env_file:
         - .env
       environment:
         - GOOGLE_APPLICATION_CREDENTIALS_PLAY=/app/services/check_version_recommend.json
       # ... resto igual
   ```
   Si no tienes `env_file: - .env`, añádelo. El contenedor leerá `DATABASE_URL` desde `.env`.

4. **Reiniciar:**
   ```bash
   docker-compose down
   docker-compose up -d
   ```

### Alternativa: variable en el compose

Si prefieres no usar `.env`, puedes poner la URL directamente en `environment` (menos seguro si el archivo se comparte):

```yaml
environment:
  - DATABASE_URL=postgresql://...
  - GOOGLE_APPLICATION_CREDENTIALS_PLAY=/app/services/check_version_recommend.json
```

---

## 2. Kubernetes — Identificar (k8face.eurekasigma.com)

### Crear el Secret (una sola vez)

**Opción A — Con kubectl (recomendado):**
```bash
kubectl create secret generic biometria-neon-credentials \
  --from-literal=DATABASE_URL='postgresql://user:password@host.neon.tech/database?sslmode=require' \
  -n default
```

**Opción B — Con archivo YAML:**
```bash
# 1. Copia la plantilla
cp k8s/secret-neon.yaml.example k8s/secret-neon.yaml

# 2. Edita y reemplaza TU_URL_NEON por tu URL real
# 3. Aplica
kubectl apply -f k8s/secret-neon.yaml
```

### Actualizar el deployment

El `deployment.yaml` ya incluye la referencia al Secret:

```yaml
env:
  - name: DATABASE_URL
    valueFrom:
      secretKeyRef:
        name: biometria-neon-credentials
        key: DATABASE_URL
```

### Aplicar cambios

```bash
kubectl apply -f k8s/deployment.yaml
```

---

## Verificación

- **Registro:** `POST http://facerecognition.eurekasigma.com:8000/api/biometria/facial/registrar_v2` debe registrar sin errores de base de datos.
- **Identificar:** `POST https://k8face.eurekasigma.com/api/biometria/facial/identificar_v2` debe identificar sin errores de base de datos.
- **Dashboard:** `GET http://.../api/dashboard` debe mostrar métricas si la tabla `biometria_metricas` existe.

---

## Seguridad

- No subas `.env` ni `secret-neon.yaml` (con la URL real) a git.
- Usa la misma `DATABASE_URL` que Face-Ticket-Web (ambos servicios comparten Neon).
- Asegúrate de que la tabla `biometria_metricas` exista en Neon (ver `scripts/crear_biometria_metricas.sql`).
