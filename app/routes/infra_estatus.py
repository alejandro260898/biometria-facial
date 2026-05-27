from typing import Any, Dict, List, Tuple
from fastapi import APIRouter, Query
from kubernetes import client, config
import httpx
import os

# Defaults para k8face.eurekasigma.com
HP_NAMESPACE_DEF = os.getenv("HP_NAMESPACE", "default")
HP_DEPLOYMENT_DEF = os.getenv("HP_DEPLOYMENT", "biometria-facial-deployment")
HP_SERVICE_DEF    = os.getenv("HP_SERVICE", "biometria-facial-service")

# Ingress/health: desactivado por defecto para evitar 'degraded' si no hay ruta de salud
HP_INGRESS_HOST_DEF   = os.getenv("HP_INGRESS_HOST", "")         # "" = no checar Ingress
HP_HEALTH_PATH_DEF    = os.getenv("HP_HEALTH_PATH", "/health")   # úsalo si expones /health
HP_HEALTH_SCHEME_DEF  = os.getenv("HP_HEALTH_SCHEME", "https")
HP_HEALTH_VERIFY_DEF  = os.getenv("HP_HEALTH_VERIFY", "false").lower() == "true"

HP_MIN_READY_DEF      = int(os.getenv("HP_MIN_READY", "1"))

# Label real del nodo potente en DOKS
HP_NODE_LABEL_KEY_DEF   = os.getenv("HP_NODE_LABEL_KEY", "doks.digitalocean.com/tag")
HP_NODE_LABEL_VALUE_DEF = os.getenv("HP_NODE_LABEL_VALUE", "highpower")

HP_TIMEOUT_S_DEF = float(os.getenv("HP_TIMEOUT_S", "3"))

estatus_router = APIRouter(tags=["infra"])

# === Utilidades internas (funciones breves y cohesionadas) ===

def cargar_clientes() -> Tuple[client.CoreV1Api, client.AppsV1Api,
                               client.DiscoveryV1Api]:
    try:
        config.load_incluster_config()
    except Exception:
        config.load_kube_config()
    return client.CoreV1Api(), client.AppsV1Api(), client.DiscoveryV1Api()


def seleccionar_nodo_potente(core: client.CoreV1Api, label_key: str,
                             label_val: str) -> Tuple[Dict[str, Any], List[str]]:
    sel = f"{label_key}={label_val}"
    nodos = core.list_node(label_selector=sel).items
    info = {
        "found": bool(nodos), "name": None, "ready": False, "schedulable": False,
        "labels": {}, "taints": [], "capacity": {}, "allocatable": {}, "warnings": []
    }
    nombres = [n.metadata.name for n in nodos]
    for n in nodos:
        conds = {c.type: c.status for c in (n.status.conditions or [])}
        ready = conds.get("Ready") == "True"
        unsched = bool(n.spec.unschedulable)
        if ready:
            info["name"] = n.metadata.name
            info["ready"] = True
            info["schedulable"] = not unsched
            info["labels"] = n.metadata.labels or {}
            info["taints"] = [t.to_dict() for t in (n.spec.taints or [])]
            info["capacity"] = n.status.capacity or {}
            info["allocatable"] = n.status.allocatable or {}
            break
    if info["found"] and not info["ready"]:
        info["warnings"].append("Hay nodos potentes pero ninguno Ready.")
    if not info["found"]:
        info["warnings"].append("No se encontraron nodos con el label de highpower.")
    return info, nombres


def info_deployment(apps: client.AppsV1Api, core: client.CoreV1Api,
                    ns: str, dep_name: str, nodos_potentes: List[str],
                    min_ready: int, node_label_key: str, node_label_val: str,
                    nodo_tiene_taints: bool) -> Dict[str, Any]:
    dep = apps.read_namespaced_deployment(dep_name, ns)
    desired = dep.spec.replicas or 0
    available = dep.status.available_replicas or 0

    node_affinity_ok = False
    tolerations_ok = True

    sel = dep.spec.template.spec.node_selector or {}
    if sel.get(node_label_key) == node_label_val:
        node_affinity_ok = True

    tmpl_toler = dep.spec.template.spec.tolerations or []
    if nodo_tiene_taints and not tmpl_toler:
        tolerations_ok = False

    labels = dep.spec.selector.match_labels or {}
    label_selector = ",".join([f"{k}={v}" for k, v in labels.items()]) if labels else None
    pods = core.list_namespaced_pod(namespace=ns, label_selector=label_selector).items

    pods_on_hp = 0
    for p in pods:
        if p.spec.node_name in nodos_potentes:
            for c in (p.status.conditions or []):
                if c.type == "Ready" and c.status == "True":
                    pods_on_hp += 1
                    break

    info = {
        "name": dep_name, "desired": desired, "available": available,
        "podsOnHighpower": pods_on_hp, "nodeAffinityOk": node_affinity_ok,
        "tolerationsOk": tolerations_ok, "warnings": []
    }
    if available < min_ready:
        info["warnings"].append("Menos réplicas disponibles que el mínimo.")
    if not node_affinity_ok:
        info["warnings"].append("El deployment no fija afinidad a highpower.")
    if nodo_tiene_taints and not tolerations_ok:
        info["warnings"].append("Faltan tolerations para los taints del nodo.")
    if pods_on_hp < min_ready and available >= min_ready and nodos_potentes:
        info["warnings"].append("Pods listos pero no en nodo potente.")
    return info


def contar_endpoints_listos(core: client.CoreV1Api, disc: client.DiscoveryV1Api,
                            ns: str, svc: str) -> int:
    ready = 0
    try:
        sel = f"kubernetes.io/service-name={svc}"
        slices = disc.list_namespaced_endpoint_slice(ns, label_selector=sel).items
        for es in slices:
            for ep in es.endpoints or []:
                if str(getattr(ep.conditions, "ready", "false")).lower() == "true":
                    ready += 1
        return ready
    except Exception:
        ep = core.read_namespaced_endpoints(svc, ns)
        for subset in (ep.subsets or []):
            ready += len(subset.addresses or [])
        return ready


def checar_ingress(host: str, path: str, scheme: str, timeout_s: float,
                   verify_tls: bool) -> Dict[str, Any]:
    url = f"{scheme}://{host}{path}"
    status = None
    reachable = False
    warnings: List[str] = []
    try:
        with httpx.Client(timeout=timeout_s, verify=verify_tls) as cli:
            r = cli.get(url)
            status = r.status_code
            reachable = r.status_code < 500
            if r.status_code >= 400:
                warnings.append(f"Health check devolvió {r.status_code}")
    except Exception as e:
        warnings.append(f"No se pudo conectar: {e.__class__.__name__}")
    return {"host": host, "reachable": reachable, "statusCode": status,
            "warnings": warnings}


def construir_overall(status: Dict[str, Any], min_ready: int) -> str:
    criticos = []
    if (not status["node"]["found"] or
            not status["node"]["ready"] or
            not status["node"]["schedulable"]):
        criticos.append("node")
    if status["deployment"]["available"] < min_ready:
        criticos.append("deployment")
    if status["service"]["readyEndpoints"] < 1:
        criticos.append("service")
    if criticos:
        return "down"
    warns = (status["node"]["warnings"] + status["deployment"]["warnings"] +
             status["service"]["warnings"] +
             (status.get("ingress", {}).get("warnings", []) if status.get("ingress")
              else []))
    return "degraded" if warns else "ready"


def sugerencias(status: Dict[str, Any], min_ready: int, con_ingress: bool) -> List[str]:
    s: List[str] = []
    if not status["node"]["found"]:
        s.append("Asegura que el job create-highpower etiquete el nodo esperado.")
    if status["node"]["found"] and not status["node"]["ready"]:
        s.append("Revisar eventos del nodo y CNI (DaemonSets de red).")
    if not status["deployment"]["nodeAffinityOk"]:
        s.append("Agregar nodeSelector/affinity hacia el label de highpower.")
    if not status["deployment"]["tolerationsOk"]:
        s.append("Agregar tolerations que coincidan con los taints del nodo.")
    if status["service"]["readyEndpoints"] == 0:
        s.append("Verificar readinessProbe de pods y selector del Service.")
    if con_ingress and not status["ingress"]["reachable"]:
        s.append("Validar Ingress/LoadBalancer, DNS y certificados TLS.")
    return s


# === Endpoint público ===

@estatus_router.get("/infra/highpower/status")
def estatus_highpower(
    namespace: str = Query(HP_NAMESPACE_DEF),
    deployment: str = Query(HP_DEPLOYMENT_DEF),
    service: str = Query(HP_SERVICE_DEF),
    ingressHost: str | None = Query(HP_INGRESS_HOST_DEF),
    healthPath: str = Query(HP_HEALTH_PATH_DEF),
    healthScheme: str = Query(HP_HEALTH_SCHEME_DEF),
    minReadyReplicas: int = Query(HP_MIN_READY_DEF),
    nodeLabelKey: str = Query(HP_NODE_LABEL_KEY_DEF),
    nodeLabelValue: str = Query(HP_NODE_LABEL_VALUE_DEF),
    verifyTls: bool = Query(HP_HEALTH_VERIFY_DEF)
) -> Dict[str, Any]:
    core, apps, disc = cargar_clientes()

    nodo_info, nombres_hp = seleccionar_nodo_potente(core, nodeLabelKey, nodeLabelValue)
    dep_info = info_deployment(
        apps=apps, core=core, ns=namespace, dep_name=deployment,
        nodos_potentes=nombres_hp, min_ready=minReadyReplicas,
        node_label_key=nodeLabelKey, node_label_val=nodeLabelValue,
        nodo_tiene_taints=bool(nodo_info["taints"])
    )

    ready_eps = contar_endpoints_listos(core, disc, namespace, service)
    svc_info = {
        "name": service,
        "readyEndpoints": ready_eps,
        "warnings": [] if ready_eps > 0 else ["Service sin endpoints listos."]
    }

    ing_info = None
    if ingressHost:
        ing_info = checar_ingress(
            host=ingressHost, path=healthPath, scheme=healthScheme,
            timeout_s=HP_TIMEOUT_S_DEF, verify_tls=verifyTls
        )

    status: Dict[str, Any] = {
        "node": nodo_info,
        "deployment": dep_info,
        "service": svc_info
    }
    if ing_info:
        status["ingress"] = ing_info

    status["overall"] = construir_overall(status, minReadyReplicas)
    status["suggestions"] = sugerencias(status, minReadyReplicas, bool(ing_info))
    return status
