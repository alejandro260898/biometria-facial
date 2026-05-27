# Instalación de WSL y herramientas para Kubernetes en Windows 11

Esta guía explica cómo instalar WSL (Subsistema de Windows para Linux) y configurar un entorno de desarrollo compatible con Kubernetes, Docker y DigitalOcean.

---

## 🧰 Paso 1: Instalar WSL en Windows 11

### 1. Abre PowerShell como administrador y ejecuta:
```powershell
wsl --install
```

> Esto instalará WSL con Ubuntu como distribución predeterminada.

### 2. Reinicia tu computadora si te lo solicita.

### 3. Al reiniciar, configura tu usuario y contraseña para Ubuntu.

---

## 🔄 Paso 2: Actualizar Ubuntu

Abre la terminal de Ubuntu desde el menú de inicio y ejecuta:

```bash
sudo apt update && sudo apt upgrade -y
```

---

## 🧩 Paso 3: Instalar utilidades básicas

```bash
sudo apt install -y curl git unzip wget build-essential
```

---

## 🐳 Paso 4: Instalar `kubectl`

### Verifica tu arquitectura:
```bash
uname -m
```
Si el resultado es `x86_64`, continúa con:

### Descarga de la versión estable (ejemplo: v1.29.0)
```bash
curl -LO "https://dl.k8s.io/release/v1.29.0/bin/linux/amd64/kubectl"
chmod +x kubectl
sudo mv kubectl /usr/local/bin/
```

### Verifica instalación:
```bash
kubectl version --client
```

---

## ☁️ Paso 5: Instalar `doctl` (CLI DigitalOcean) — MÉTODO CORRECTO

### Elimina versiones previas de snap (si aplica):
```bash
sudo snap remove doctl
```

### Descarga desde GitHub:
```bash
wget https://github.com/digitalocean/doctl/releases/download/v1.105.0/doctl-1.105.0-linux-amd64.tar.gz
```

### Extrae y mueve el binario:
```bash
tar -xzf doctl-1.105.0-linux-amd64.tar.gz
sudo mv doctl /usr/local/bin/
rm doctl-1.105.0-linux-amd64.tar.gz
```

### Verifica instalación:
```bash
doctl version
```

---

## 🔐 Paso 6: Conectar con tu cuenta DigitalOcean

1. Ve a [https://cloud.digitalocean.com/account/api/tokens](https://cloud.digitalocean.com/account/api/tokens)
2. Genera un token de acceso personal.
3. Ejecuta:
```bash
doctl auth init
```

---

## ☁️ Paso 7: Conectar con tu clúster

```bash
doctl kubernetes cluster kubeconfig save c07b00be-9e74-4498-bccb-a8a889a7c0d3
```

---

## ✅ Paso 8: Verifica conexión

```bash
kubectl get nodes
```

---

## 🔎 Comandos para verificar versiones instaladas

```bash
kubectl version --client
doctl version
```

---

¡Listo! Ya puedes administrar tu clúster desde Ubuntu en Windows 11.