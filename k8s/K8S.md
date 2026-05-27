# Despliegue en Kubernetes – Biometría Facial

Este proyecto se despliega en un clúster Kubernetes de DigitalOcean usando tres manifiestos:

- `deployment.yaml`: configura la imagen, recursos y pods
- `service.yaml`: expone el API mediante una IP pública
- `hpa.yaml`: habilita autoescalado de pods basado en CPU

---

## 🧩 Requisitos previos

- Tener configurado `kubectl` y `doctl`
- Haber ejecutado:
  ```bash
  doctl auth init
  doctl kubernetes cluster kubeconfig save c07b00be-9e74-4498-bccb-a8a889a7c0d3
  ```

---

## 🚀 Comandos para aplicar los manifiestos

```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
kubectl apply -f hpa.yaml
```

---

## 🧪 Verificación

### Ver pods en ejecución
```bash
kubectl get pods
```

### Ver IP pública del servicio
```bash
kubectl get service biometria-facial-service
```

### Ver estado del escalador automático
```bash
kubectl get hpa
```

---

## 🔄 Actualizar imagen en el futuro

1. Construir nueva imagen:
```bash
docker build -t alex2698/ek-biometria-facial:v1.1.0 .
docker push alex2698/ek-biometria-facial:v1.1.0
```

2. Editar `deployment.yaml`:
```yaml
image: alex2698/ek-biometria-facial:v1.1.0
```

3. Aplicar cambios:
```bash
kubectl apply -f deployment.yaml
```

---

¡Listo para producción! 🚀