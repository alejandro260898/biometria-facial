from typing import Optional
from pydantic import Field, validator, BaseModel as PydBaseModel
from fastapi import APIRouter, Header, HTTPException
from datetime import timezone, datetime
import subprocess
import tempfile
import yaml
import os


API_KEY = os.getenv("API_KEY", "")
CLUSTER_ID = os.getenv("CLUSTER_ID", "")

router = APIRouter(tags=["infra"])

# ---- NUEVO: Modelo para activar por duración ----
class ActivarPorDuracion(PydBaseModel):
    event_id: str
    duration_minutes: int = Field(..., ge=15, le=60)

    # Overrides opcionales
    replicas: int = 1
    workers: int = 12
    slug: Optional[str] = "c-48-intel"
    cpus: str = "44vcpu"   # formato esperado: "<n>vcpu"
    memory: str = "90gb"   # formato esperado: "<n>gb"
    count: int = 1

    @validator("cpus")
    def _val_cpus(cls, v):
        assert v.endswith("vcpu") and v[:-4].isdigit(), "cpus debe ser como '44vcpu'"
        return v

    @validator("memory")
    def _val_mem(cls, v):
        assert v.endswith("gb") and v[:-2].isdigit(), "memory debe ser como '90gb'"
        return v


def _compute_resource_bounds(cpus: str, memory: str):
    cpu_int = int(cpus.replace("vcpu", ""))
    mem_int = int(memory.replace("gb", ""))
    cpu_val = str(cpu_int)
    mem_val = f"{mem_int}Gi"
    cpu_req = str(max(cpu_int - 2, 1))
    mem_req = f"{max(mem_int - 4, 1)}Gi"
    return cpu_val, mem_val, cpu_req, mem_req


def _ensure_unique_name(base: str, event_id: str) -> str:
    # Nombre con sufijo epoch para evitar colisiones
    epoch = int(datetime.now(timezone.utc).timestamp())
    return f"{base}-{event_id}-{epoch}"


def _build_activate_job_manifest(payload: ActivarPorDuracion, patch_command: str):
    """
    Job one-shot que:
      - asegura CM highpower-state
      - crea/asegura pool highpower del evento
      - espera nodo y etiqueta
      - ++contador
      - exporta WORKERS y hace patch al deployment
      - reinicia pods
    """
    size = payload.slug or "c-48-intel"
    job_name = _ensure_unique_name("activate-highpower", payload.event_id)

    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": job_name, "namespace": "kube-system"},
        "spec": {
            "backoffLimit": 0,
            "template": {
                "spec": {
                    "serviceAccountName": "highpower-runner",
                    "restartPolicy": "Never",
                    "containers": [{
                        "name": "doctl",
                        "image": "alex2698/doctl:1.101.0",
                        "command": ["/bin/sh", "-c"],
                        "args": [f'''
set -e

# 0) Asegurar ConfigMap de estado
kubectl get cm highpower-state -n default >/dev/null 2>&1 || \
kubectl create cm highpower-state -n default --from-literal=active=0

# 1) Crear/asegurar node pool por evento
if ! doctl kubernetes cluster node-pool get {CLUSTER_ID} highpower-event-pool-{payload.event_id} >/dev/null 2>&1; then
  doctl kubernetes cluster node-pool create {CLUSTER_ID} \
    --name highpower-event-pool-{payload.event_id} \
    --count {payload.count} \
    --size {size} \
    --tag highpower \
    --auto-scale=false
fi

# 2) Esperar al menos 1 nodo del pool y etiquetar
until [ "$(kubectl get nodes -l doks.digitalocean.com/node-pool=highpower-event-pool-{payload.event_id} --no-headers | wc -l)" -ge 1 ]; do
  echo "Esperando nodo potente listo..."
  sleep 10
done
for node in $(kubectl get nodes --template='{{{{range .items}}}}{{{{if eq (index .metadata.labels "doks.digitalocean.com/node-pool") "highpower-event-pool-{payload.event_id}"}}}}{{{{.metadata.name}}}}{{{{"\\n"}}}}{{{{end}}}}{{{{end}}}}'); do
  kubectl label node "$node" doks.digitalocean.com/tag=highpower --overwrite
done

# 3) ++contador global
A=$(kubectl get cm highpower-state -n default -o jsonpath='{{{{.data.active}}}}' 2>/dev/null || echo "0")
NEW_A=$((A+1))
kubectl create cm highpower-state -n default --dry-run=client -o yaml \
  --from-literal=active="$NEW_A" | kubectl apply -f -

# 4) Patch despliegue y reinicio
doctl kubernetes cluster kubeconfig save {CLUSTER_ID} && \
kubectl set env deployment/biometria-facial-deployment -n default WORKERS="{payload.workers}" && \
{patch_command}
                        '''],
                        "env": [{
                            "name": "DIGITALOCEAN_ACCESS_TOKEN",
                            "valueFrom": {"secretKeyRef": {"name": "do-token", "key": "access-token"}}
                        }]
                    }]
                }
            }
        }
    }


def _build_delete_cronjob_manifest(end_dt_utc: datetime, payload: ActivarPorDuracion, workers_default: int = 2):
    end_cron = f"{end_dt_utc.minute} {end_dt_utc.hour} {end_dt_utc.day} {end_dt_utc.month} *"
    cron_name = _ensure_unique_name("delete-highpower", payload.event_id)

    return {
        "apiVersion": "batch/v1",
        "kind": "CronJob",
        "metadata": {"name": cron_name, "namespace": "kube-system"},
        "spec": {
            "schedule": end_cron,
            "jobTemplate": {
                "spec": {
                    "template": {
                        "spec": {
                            "serviceAccountName": "highpower-runner",
                            "restartPolicy": "OnFailure",
                            "containers": [{
                                "name": "doctl",
                                "image": "alex2698/doctl:1.101.0",
                                "command": ["/bin/sh", "-c"],
                                "args": [f'''
set -e
doctl kubernetes cluster kubeconfig save {CLUSTER_ID}

# 1) Limpiar etiquetas de NODOS del evento y borrar pool del evento
for node in $(kubectl get nodes --template='{{{{range .items}}}}{{{{if eq (index .metadata.labels "doks.digitalocean.com/node-pool") "highpower-event-pool-{payload.event_id}"}}}}{{{{.metadata.name}}}}{{{{"\\n"}}}}{{{{end}}}}{{{{end}}}}'); do
  kubectl label node "$node" doks.digitalocean.com/tag- --overwrite || true
done
doctl kubernetes cluster node-pool delete {CLUSTER_ID} highpower-event-pool-{payload.event_id} --force || true

# 2) --contador global
A=$(kubectl get cm highpower-state -n default -o jsonpath='{{{{.data.active}}}}' 2>/dev/null || echo "0")
if [ -z "$A" ]; then A=0; fi
if [ "$A" -gt 0 ]; then NEW_A=$((A-1)); else NEW_A=0; fi
kubectl create cm highpower-state -n default --dry-run=client -o yaml \
  --from-literal=active="$NEW_A" | kubectl apply -f -

# 3) Revertir SOLO si ya no quedan eventos
if [ "$NEW_A" -eq 0 ]; then
  kubectl set env deployment/biometria-facial-deployment -n default WORKERS="{workers_default}" && \
  kubectl patch deployment biometria-facial-deployment -n default --type=json --patch="[
    {{\"op\": \"replace\", \"path\": \"/spec/replicas\", \"value\": 1}},
    {{\"op\": \"replace\", \"path\": \"/spec/template/spec/nodeSelector\", \"value\": null}},
    {{\"op\": \"replace\", \"path\": \"/spec/template/spec/containers/0/resources\", \"value\": {{
      \"requests\": {{\"cpu\": \"500m\", \"memory\": \"512Mi\"}},
      \"limits\":   {{\"cpu\": \"2\", \"memory\": \"2Gi\"}}
    }}}},
    {{\"op\": \"replace\", \"path\": \"/spec/template/metadata/annotations/evento-id\", \"value\": \"base\"}}
  ]" && \
  kubectl delete pod -l app=biometria-facial -n default --wait=true
fi
                                '''],
                                "env": [{
                                    "name": "DIGITALOCEAN_ACCESS_TOKEN",
                                    "valueFrom": {"secretKeyRef": {"name": "do-token", "key": "access-token"}}
                                }]
                            }]
                        }
                    }
                }
            }
        }
    }


@router.post("/eventos/activar-por-duracion")
async def activar_por_duracion(payload: ActivarPorDuracion, x_api_key: str = Header(...)):
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    if not CLUSTER_ID:
        raise HTTPException(status_code=500, detail="CLUSTER_ID no configurado en entorno")

    # 1) Validar y construir tiempos en UTC
    now_utc = datetime.now(timezone.utc)
    # Redondear inicio al siguiente minuto para el schedule del delete
    start_rounded = now_utc.replace(second=0, microsecond=0)
    if now_utc.second > 0 or now_utc.microsecond > 0:
        from datetime import timedelta
        start_rounded = start_rounded + timedelta(minutes=1)

    end_dt_utc = start_rounded + timedelta(minutes=payload.duration_minutes)

    # 2) Preparar patch resources y Job de activación inmediata
    cpu_val, mem_val, cpu_req, mem_req = _compute_resource_bounds(payload.cpus, payload.memory)
    patch_command = f'''
kubectl patch deployment biometria-facial-deployment -n default --type=json --patch="[
  {{\\"op\\": \\"replace\\", \\"path\\": \\"/spec/replicas\\", \\"value\\": {payload.replicas}}},
  {{\\"op\\": \\"replace\\", \\"path\\": \\"/spec/template/spec/nodeSelector\\", \\"value\\": {{\\"doks.digitalocean.com/tag\\": \\"highpower\\"}}}},
  {{\\"op\\": \\"replace\\", \\"path\\": \\"/spec/template/spec/containers/0/resources\\", \\"value\\": {{
    \\"requests\\": {{\\"cpu\\": \\"{cpu_req}\\", \\"memory\\": \\"{mem_req}\\"}},
    \\"limits\\":   {{\\"cpu\\": \\"{cpu_val}\\", \\"memory\\": \\"{mem_val}\\"}}
  }}}},
  {{\\"op\\": \\"replace\\", \\"path\\": \\"/spec/template/metadata/annotations/evento-id\\", \\"value\\": \\"evento-{payload.event_id}\\"}}
]" && \
kubectl delete pod -l app=biometria-facial -n default --wait=true
'''.strip()

    activate_job = _build_activate_job_manifest(payload, patch_command)
    delete_cron = _build_delete_cronjob_manifest(end_dt_utc, payload)

    # 3) Aplicar manifests
    try:
        with tempfile.NamedTemporaryFile('w', delete=False, suffix='.yaml') as f1:
            yaml.dump(activate_job, f1)
            p1 = f1.name
        with tempfile.NamedTemporaryFile('w', delete=False, suffix='.yaml') as f2:
            yaml.dump(delete_cron, f2)
            p2 = f2.name

        subprocess.run(["kubectl", "apply", "-f", p1], check=True)
        subprocess.run(["kubectl", "apply", "-f", p2], check=True)

        return {
            "mensaje": "Evento activado de inmediato; CronJob de eliminación programado",
            "event_id": payload.event_id,
            "delete_scheduled_utc": end_dt_utc.isoformat(),
            "replicas": payload.replicas,
            "workers": payload.workers,
            "slug": payload.slug or "c-48-intel",
            "cpus": payload.cpus,
            "memory": payload.memory,
            "count": payload.count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
