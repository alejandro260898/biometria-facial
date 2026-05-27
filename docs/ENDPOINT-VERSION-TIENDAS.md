# Endpoint: Versión en Tiendas (Android + iOS)

Consulta la versión más reciente de la app publicada en **Google Play** (Android)
y **App Store** (iOS), para que la app Flutter pueda detectar actualizaciones
sin depender de una base de datos manual.

---

## Ruta

```
GET /api/latest-store-version
```

No requiere autenticación ni parámetros.

---

## URLs en producción

La API está desplegada en dos dominios. Usa cualquiera de estas URLs para consultar la versión en tiendas:

| Dominio | URL completa | Entorno |
|---------|--------------|---------|
| **facerecognition** | `http://facerecognition.eurekasigma.com:8000/api/latest-store-version` | Docker Compose |
| **k8face** | `https://k8face.eurekasigma.com/api/latest-store-version` | Kubernetes |

### Ejemplo con curl

```bash
# Desde facerecognition (Docker Compose)
curl http://facerecognition.eurekasigma.com:8000/api/latest-store-version

# Desde k8face (Kubernetes)
curl https://k8face.eurekasigma.com/api/latest-store-version
```

### Uso desde la app Flutter

Configura la URL base según el entorno y realiza un `GET` a `/api/latest-store-version`:

```dart
// Ejemplo: usar k8face en producción
final response = await http.get(
  Uri.parse('https://k8face.eurekasigma.com/api/latest-store-version'),
);
final data = jsonDecode(response.body);
// data['android_version'], data['android_version_code'], data['ios_version']
```

---

## Respuesta

Siempre devuelve **HTTP 200**. Si una plataforma falla, su campo de versión
es `null` y el campo de error contiene el mensaje descriptivo.

### Respuesta exitosa

```json
{
  "android_version": "1.2.2602139",
  "android_version_code": 122602139,
  "android_error": null,
  "ios_version": "1.2.2601231",
  "ios_error": null
}
```

### Respuesta con fallo parcial en Android

```json
{
  "android_version": null,
  "android_version_code": null,
  "android_error": "Error al consultar Google Play Publisher API: 403 ...",
  "ios_version": "1.2.2601231",
  "ios_error": null
}
```

### Respuesta con fallo en ambas plataformas

```json
{
  "android_version": null,
  "android_version_code": null,
  "android_error": "Configuración no disponible: La variable de entorno GOOGLE_APPLICATION_CREDENTIALS_PLAY no está definida.",
  "ios_version": null,
  "ios_error": "Configuración no disponible: La variable de entorno GOOGLE_APPLICATION_CREDENTIALS_PLAY no está definida."
}
```

---

## Caché

Las respuestas se almacenan en memoria con un TTL de **5 minutos**.
Si el caché es válido, se devuelve sin llamar a las APIs externas.
El caché solo se actualiza si al menos una plataforma respondió correctamente
(para forzar reintento cuando ambas fallan).

---

## Arquitectura interna

```
GET /api/latest-store-version
        │
        ▼
app/routes/version_tiendas/version_tiendas.py  (router FastAPI)
        │
        ▼
app/services/version_tiendas_service.py         (lógica + caché)
        │
        ├── Google Play Publisher API  (edits.insert + edits.tracks.get)
        └── iTunes Lookup API          (GET https://itunes.apple.com/lookup)
```

---

## Archivos involucrados

| Archivo | Rol |
|---------|-----|
| `app/routes/version_tiendas/version_tiendas.py` | Router FastAPI, endpoint GET |
| `app/services/version_tiendas_service.py` | Lógica de negocio, caché, llamadas a APIs |
| `services/check_version_recommend.json` | Credenciales de cuenta de servicio + config de la app |
| `app/main.py` | Registro del router con `try/except` protector |

---

## Configuración

### Variable de entorno

| Variable | Descripción |
|----------|-------------|
| `GOOGLE_APPLICATION_CREDENTIALS_PLAY` | Ruta absoluta al archivo JSON de la cuenta de servicio de Google Play |

Valor en desarrollo (docker-compose):
```
GOOGLE_APPLICATION_CREDENTIALS_PLAY=/app/services/check_version_recommend.json
```

### Archivo JSON: `services/check_version_recommend.json`

El archivo combina las **credenciales de la cuenta de servicio de Google Play** con
la **configuración de la app**. Estructura esperada:

```json
{
  "type": "service_account",
  "project_id": "...",
  "private_key_id": "...",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_email": "play-version-checker@<proyecto>.iam.gserviceaccount.com",
  "client_id": "...",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
  "client_x509_cert_url": "...",
  "universe_domain": "googleapis.com",

  "android_package": "eurekasigma.recommend.recommendnetwork",
  "ios_app_id": "6470967635",
  "ios_country": "mx"
}
```

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `android_package` | string | Package name de la app en Google Play |
| `ios_app_id` | string | ID numérico de la app en App Store |
| `ios_country` | string | Código de país ISO 3166-1 alpha-2 para iTunes Lookup |

> **Seguridad:** Este archivo contiene la llave privada de la cuenta de servicio.
> Está en `.gitignore` (`services/` está excluido del repo).
> **Nunca** subir este archivo al repositorio.

---

## Despliegue en producción

### Docker Compose (ej. facerecognition.eurekasigma.com)

En el servidor donde se ejecuta con Docker Compose, sube el archivo `check_version_recommend.json` y configura el `docker-compose.yml`:

**Estructura en el servidor:**
```
public_html/
├── docker-compose.yml
└── services/
    └── check_version_recommend.json
```

**Fragmento de `docker-compose.yml`:**
```yaml
services:
  ek-api-biometria-facial:
    image: alex2698/ek-biometria-facial:v1.8.2602231-kubectl
    ports:
      - "8000:8000"
    environment:
      - GOOGLE_APPLICATION_CREDENTIALS_PLAY=/app/services/check_version_recommend.json
    volumes:
      - ./services/check_version_recommend.json:/app/services/check_version_recommend.json:ro
    restart: unless-stopped
```

---

### Kubernetes (ej. k8face.eurekasigma.com)

En el clúster, el archivo no se copia en la imagen Docker. Se monta como un
**Secret** de Kubernetes en la ruta `/app/services/check_version_recommend.json`.

### Crear el secret

```bash
kubectl create secret generic play-version-checker-secret \
  --from-file=check_version_recommend.json=./services/check_version_recommend.json \
  -n <namespace>
```

### Montar el secret en `k8s/deployment.yaml`

```yaml
spec:
  containers:
    - name: api-ek-biometria-facial
      env:
        - name: GOOGLE_APPLICATION_CREDENTIALS_PLAY
          value: /app/services/check_version_recommend.json
      volumeMounts:
        - name: play-version-checker-secret
          mountPath: /app/services
          readOnly: true
  volumes:
    - name: play-version-checker-secret
      secret:
        secretName: play-version-checker-secret
```

---

## Dependencia de Google API

Se agregó a `requirements.txt`:

```
google-api-python-client==2.108.0
```

Compatible con `firebase-admin==6.5.0` y el resto de dependencias del contenedor.
La autenticación usa `google.oauth2.service_account.Credentials` (ya incluida en
`google-auth`, dependencia transitiva de `firebase-admin`).

---

## Cuenta de servicio de Google Play

- **Proyecto GCP:** `recommend-network`
- **Email:** `play-version-checker@recommend-network.iam.gserviceaccount.com`
- **Permisos requeridos en Google Play Console:** acceso de lectura a la app
  `eurekasigma.recommend.recommendnetwork` (rol "Visualizador" o superior).
- **Scope de OAuth:** `https://www.googleapis.com/auth/androidpublisher`

> Esta cuenta de servicio es **diferente** a la de Firebase
> (`firebase-adminsdk-rgmac@recommend-network.iam.gserviceaccount.com`).
> No se debe mezclar ni modificar la configuración de Firebase.
