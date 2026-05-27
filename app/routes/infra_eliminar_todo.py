import os
import yaml
import tempfile
import subprocess
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException

router = APIRouter(tags=["infra"])

# Lee configuración desde variables de entorno (recomendado para no duplicar constantes)
API_KEY = os.getenv("API_KEY", "")
CLUSTER_ID = os.getenv("CLUSTER_ID", "")

def _unique_job_name(prefix: str = "reset-highpower") -> str:
    epoch = int(datetime.now(timezone.utc).timestamp())
    return f"{prefix}-{epoch}"

def _build_cleanup_job_manifest():
    job_name = _unique_job_name()
    # Script del Job: limpia todo y regresa a nodo pequeño
    script = f'''
set -eu

echo "[1/6] Cargando kubeconfig del cluster"
doctl kubernetes cluster kubeconfig save {CLUSTER_ID}

echo "[2/6] Asegurar ConfigMap de estado y forzar active=0"
kubectl get cm highpower-state -n default >/dev/null 2>&1 || \
kubectl create cm highpower-state -n default --from-literal=active=0
kubectl create cm highpower-state -n default --dry-run=client -o yaml \
  --from-literal=active="0" | kubectl apply -f -

echo "[3/6] Revertir deployment a nodo pequeño"
# WORKERS=2
kubectl set env deployment/biometria-facial-deployment -n default WORKERS="2" || true
# replicas=1, sin nodeSelector, resources normales
kubectl patch deployment biometria-facial-deployment -n default --type=json --patch='[
  {{"op":"replace","path":"/spec/replicas","value":1}},
  {{"op":"replace","path":"/spec/template/spec/nodeSelector","value":null}}, 
  {{"op":"replace","path":"/spec/template/spec/containers/0/resources","value":{{
    "requests": {{"cpu":"500m","memory":"512Mi"}},
    "limits":   {{"cpu":"2","memory":"2Gi"}}
  }}}}
]' || true

echo "[3.1] Esperar rollout listo (hasta 5m)"
kubectl rollout status deployment/biometria-facial-deployment -n default --timeout=5m || true

echo "[3.2] Reiniciar pods para relocalizar en nodo pequeño"
kubectl delete pod -l app=biometria-facial -n default --wait=true || true
kubectl rollout status deployment/biometria-facial-deployment -n default --timeout=5m || true

echo "[4/6] Detectar eventos activos (pools + nodos)"
POOLS=$(doctl kubernetes cluster node-pool list {CLUSTER_ID} --format Name --no-header | grep '^highpower-event-pool-' || true)
EVENT_IDS_POOLS=$(echo "$POOLS" | sed 's/^highpower-event-pool-//' | tr -d '\r' || true)

NODES_POOLS=$(kubectl get nodes -o jsonpath='{{range .items[*]}}{{.metadata.labels.doks\.digitalocean\.com/node-pool}}{{"\n"}}{{end}}' | grep '^highpower-event-pool-' || true)
EVENT_IDS_NODES=$(echo "$NODES_POOLS" | sed 's/^highpower-event-pool-//' | sort -u | tr -d '\r' || true)

EVENT_IDS=$(printf "%s\n%s\n" "$EVENT_IDS_POOLS" "$EVENT_IDS_NODES" | awk 'NF' | sort -u)

echo "[5/6] Eliminar SOLO CronJobs delete-highpower-* de eventos activos"
if [ -n "$EVENT_IDS" ]; then
  ALL_CJS=$(kubectl get cronjob -n kube-system -o jsonpath='{{range .items[*]}}{{.metadata.name}}{{"\n"}}{{end}}' || true)
  for EID in $EVENT_IDS; do
    MATCHES=$(echo "$ALL_CJS" | grep "^delete-highpower-${{EID}}-" || true)
    if [ -n "$MATCHES" ]; then
      for CJ in $MATCHES; do
        echo "  - Borrando CronJob: $CJ"
        kubectl delete cronjob -n kube-system "$CJ" || true
      done
    fi
  done
fi


echo "[6/6] Quitar labels de nodos potentes y borrar pools"
# Quitar label highpower en nodos del pool
NODES=$(kubectl get nodes -o jsonpath='{{{{range .items[*]}}}}{{{{.metadata.name}}}} {{{{.metadata.labels.doks\\.digitalocean\\.com/node-pool}}}}{{"\\n"}}{{{{end}}}}' | awk '/ highpower-event-pool-/'{{'{'}}print $1{{'}'}} || true)
for N in $NODES; do
  echo "  - Quitando label highpower de nodo: $N"
  kubectl label node "$N" doks.digitalocean.com/tag- --overwrite || true
done

# Borrar pools highpower-event-pool-*
if [ -n "$POOLS" ]; then
  for P in $POOLS; do
    echo "  - Borrando node pool: $P"
    doctl kubernetes cluster node-pool delete {CLUSTER_ID} "$P" --force || true
  done
fi

echo "Limpieza completada."
'''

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
                        "args": [script],
                        "env": [{
                            "name": "DIGITALOCEAN_ACCESS_TOKEN",
                            "valueFrom": {
                                "secretKeyRef": {"name": "do-token", "key": "access-token"}
                            }
                        }]
                    }]
                }
            }
        }
    }

@router.post("/eventos/eliminar-todos")
async def eliminar_todos(x_api_key: str = Header(...)):
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")

    if not CLUSTER_ID:
        raise HTTPException(status_code=500, detail="CLUSTER_ID no configurado en entorno")

    manifest = _build_cleanup_job_manifest()

    try:
        with tempfile.NamedTemporaryFile('w', delete=False, suffix='.yaml') as f:
            yaml.dump(manifest, f)
            path = f.name

        subprocess.run(["kubectl", "apply", "-f", path], check=True)

        return {
            "mensaje": "Job de limpieza aplicado. Revirtiendo a nodo pequeño y removiendo recursos de eventos activos.",
            "job_name": manifest["metadata"]["name"],
            "namespace": manifest["metadata"]["namespace"]
        }
    except subprocess.CalledProcessError as e:
        raise HTTPException(status_code=500, detail=f"kubectl apply falló: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
