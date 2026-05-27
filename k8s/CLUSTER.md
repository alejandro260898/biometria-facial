# Conexión y configuración de clúster Kubernetes – DigitalOcean

Este documento explica cómo conectar tu máquina con Windows al clúster de Kubernetes en DigitalOcean.

---

## 🧰 Requisitos previos

- Tener una cuenta en DigitalOcean con un clúster ya creado
- Tener acceso a un token de API (desde tu cuenta)

---

## 🖥️ Herramientas que debes instalar en tu máquina (Windows 11)

1. **kubectl** – Cliente oficial para Kubernetes
2. **doctl** – CLI oficial de DigitalOcean
3. (Opcional pero recomendado) **WSL** – Subsistema Linux en Windows

---

## 🔐 Paso 1: Obtener un token de acceso en DigitalOcean

1. Ve a [https://cloud.digitalocean.com/account/api/tokens](https://cloud.digitalocean.com/account/api/tokens)
2. Crea un nuevo token de acceso personal (guárdalo temporalmente)
3. Abre tu terminal (Git Bash o WSL)

---

## 📦 Paso 2: Instalar herramientas necesarias

### A. `kubectl` en WSL o Git Bash

```bash
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
sudo mv kubectl /usr/local/bin/
```

### B. `doctl` (CLI DigitalOcean)

#### En Windows (PowerShell con Chocolatey):
```bash
choco install doctl
```

#### En WSL (Ubuntu):
```bash
sudo snap install doctl
```

---

## 🔗 Paso 3: Conectar tu cuenta DigitalOcean

```bash
doctl auth init
```

Pega el token de API que generaste cuando te lo pida.

---

## ☁️ Paso 4: Conectar con tu clúster de Kubernetes

```bash
doctl kubernetes cluster kubeconfig save c07b00be-9e74-4498-bccb-a8a889a7c0d3
```

---

## ✅ Paso 5: Probar conexión

```bash
kubectl get nodes
```

Deberías ver algo como:

```
NAME                  STATUS   ROLES    AGE   VERSION
pool-xxx-node-1       Ready    <none>   2d    v1.29.0
```

¡Listo! Ahora puedes aplicar tus YAMLs.

---

## 🚀 Desplegar tu API

```bash
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
```

---

¿Problemas? Asegúrate que:
- El clúster está activo
- El token tiene permisos correctos
- `kubectl` esté en el PATH