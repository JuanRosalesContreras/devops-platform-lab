"""Read-only Kubernetes evidence collector."""

import json
import subprocess
import tempfile

from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlsplit

from ai_diagnostics.sanitizer import (
    sanitize_pod,
    sanitize_logs,
    sanitize_events
)

CONTEXT = "kind-devops-lab-multi"
NAMESPACE = "helm-dev"
SERVICE_ACCOUNT = "ai-diagnostics"

WORKLOAD = "devops-dev-api"
CONTAINER = "api"

IDENTITY = (
    f"system:serviceaccount:"
    f"{NAMESPACE}:{SERVICE_ACCOUNT}"
)

SELECTOR = (
    "app.kubernetes.io/instance=devops-dev,"
    "app=devops-platform-api"
)

MAX_PODS = 5

ADMIN_COMMAND = [
    "kubectl",
    "--context", CONTEXT,
    "--request-timeout=15s"
]


class KubernetesError(RuntimeError):
    """Kubernetes operation failed."""


# =========================================
# EJECUCION CONTROLADA DE KUBECTL
# =========================================

def run_command(command):

    try:

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=30,
            shell=False
        )

    except (
        subprocess.TimeoutExpired,
        OSError
    ):

        raise KubernetesError(
            "Kubernetes command unavailable"
        ) from None

    if result.returncode != 0:
        raise KubernetesError(
            "Kubernetes operation failed"
        )

    return result.stdout.strip()


def restricted_command(kubeconfig):

    return [
        "kubectl",
        f"--kubeconfig={kubeconfig}",
        f"--context={SERVICE_ACCOUNT}",
        "--request-timeout=15s"
    ]


def validate_identity(command):

    actual = run_command(
        command + [
            "auth", "whoami",
            "-o",
            "jsonpath={.status.userInfo.username}"
        ]
    )

    if actual != IDENTITY:
        raise KubernetesError(
            "Unexpected Kubernetes identity"
        )

    return actual


# =========================================
# AUTENTICACION TEMPORAL DEL LABORATORIO
# =========================================

@contextmanager
def temporary_kubeconfig():

    server = run_command(
        ADMIN_COMMAND + [
            "config", "view",
            "--minify", "--flatten", "--raw",
            "-o",
            "jsonpath={.clusters[0].cluster.server}"
        ]
    )

    ca = run_command(
        ADMIN_COMMAND + [
            "config", "view",
            "--minify", "--flatten", "--raw",
            "-o",
            "jsonpath={.clusters[0].cluster.certificate-authority-data}"
        ]
    )

    endpoint = urlsplit(server)

    if (
        endpoint.scheme != "https"
        or endpoint.hostname != "127.0.0.1"
        or not endpoint.port
        or endpoint.username is not None
        or endpoint.password is not None
        or endpoint.path not in ("", "/")
        or endpoint.query
        or endpoint.fragment
    ):
        raise KubernetesError(
            "Unexpected Kubernetes API server"
        )

    if not ca:
        raise KubernetesError(
            "Certificate authority unavailable"
        )

    with tempfile.TemporaryDirectory(
        prefix="ai-collector-"
    ) as directory:

        token = run_command(
            ADMIN_COMMAND + [
                "create", "token",
                SERVICE_ACCOUNT,
                "-n", NAMESPACE,
                "--duration=10m"
            ]
        )

        if not token:
            raise KubernetesError(
                "Empty service account token"
            )

        config = {
            "apiVersion": "v1",
            "kind": "Config",
            "clusters": [{
                "name": "local-lab",
                "cluster": {
                    "server": server,
                    "certificate-authority-data": ca
                }
            }],
            "users": [{
                "name": SERVICE_ACCOUNT,
                "user": {
                    "token": token
                }
            }],
            "contexts": [{
                "name": SERVICE_ACCOUNT,
                "context": {
                    "cluster": "local-lab",
                    "user": SERVICE_ACCOUNT,
                    "namespace": NAMESPACE
                }
            }],
            "current-context": SERVICE_ACCOUNT
        }

        path = Path(directory) / "kubeconfig.json"

        path.touch(mode=0o600)

        path.write_text(
            json.dumps(config),
            encoding="utf-8"
        )

        path.chmod(0o600)

        del token
        del config

        yield path


# =========================================
# VALIDACION DE PERMISOS
# =========================================

def validate_permissions(kubeconfig):

    command = restricted_command(kubeconfig)

    validate_identity(command)

    checks = [
        ("yes", NAMESPACE, ["list", "pods"]),
        ("yes", NAMESPACE, ["get", "deployments.apps"]),
        ("yes", NAMESPACE, ["get", "pods", "--subresource=log"]),
        ("yes", NAMESPACE, ["list", "events"]),
        ("no", NAMESPACE, ["list", "secrets"]),
        ("no", NAMESPACE, ["get", "secrets"]),
        ("no", NAMESPACE, ["create", "pods"]),
        ("no", NAMESPACE, ["delete", "pods"]),
        ("no", NAMESPACE, ["patch", "deployments.apps"]),
        ("no", "helm-qa", ["list", "pods"]),
        ("no", "helm-prod", ["list", "pods"])
    ]

    for expected, namespace, operation in checks:

        result = subprocess.run(
            command
            + ["auth", "can-i"]
            + operation
            + ["-n", namespace],
            capture_output=True,
            text=True,
            timeout=30,
            shell=False
        )

        actual = result.stdout.strip()
        expected_rc = 0 if expected == "yes" else 1

        if (
            actual != expected
            or result.returncode != expected_rc
        ):
            raise KubernetesError(
                "Unexpected RBAC permissions"
            )

    return len(checks)


# =========================================
# RECOLECCION DE LOGS
# =========================================

def collect_logs(command, pod_name, previous=False):

    args = [
        "logs", pod_name,
        "-n", NAMESPACE,
        "-c", CONTAINER,
        "--tail=50",
        "--limit-bytes=16384"
    ]

    if previous:
        args.append("--previous")

    try:

        raw = run_command(command + args)

    except KubernetesError:

        return {
            "available": False,
            "data": None
        }

    return {
        "available": True,
        "data": sanitize_logs(raw)
    }


# =========================================
# RECOLECCION DE EVENTOS
# =========================================

def collect_events(command, pod_uid):

    try:

        raw = run_command(
            command + [
                "get", "events",
                "-n", NAMESPACE,
                "--field-selector",
                f"involvedObject.uid={pod_uid}",
                "-o", "json"
            ]
        )

    except KubernetesError:

        return {
            "available": False,
            "data": None
        }

    events = json.loads(raw)["items"]

    return {
        "available": True,
        "data": sanitize_events(events)
    }


# =========================================
# ESTADO DEL DEPLOYMENT
# =========================================

def replica_count(value):

    if type(value) is int and value >= 0:
        return value

    return None


def collect_deployment(command):

    raw = run_command(
        command + [
            "get", "deployment", WORKLOAD,
            "-n", NAMESPACE,
            "-o", "json"
        ]
    )

    deployment = json.loads(raw)

    spec = deployment.get("spec", {})
    status = deployment.get("status", {})

    return {
        "desired_replicas": replica_count(
            spec.get("replicas")
        ),
        "ready_replicas": replica_count(
            status.get("readyReplicas")
        ),
        "available_replicas": replica_count(
            status.get("availableReplicas")
        ),
        "updated_replicas": replica_count(
            status.get("updatedReplicas")
        )
    }


# =========================================
# RECOLECTOR PRINCIPAL
# =========================================

def collect_workload(kubeconfig):

    command = restricted_command(kubeconfig)

    validate_identity(command)

    deployment = collect_deployment(command)

    raw = run_command(
        command + [
            "get", "pods",
            "-n", NAMESPACE,
            "-l", SELECTOR,
            "-o", "json"
        ]
    )

    pods = json.loads(raw)["items"]

    if not isinstance(pods, list):
        raise KubernetesError(
            "Invalid pod response"
        )

    if len(pods) > MAX_PODS:
        raise KubernetesError(
            "Pod limit exceeded"
        )

    evidence = {
        "source": "real_local_kubernetes",
        "namespace": NAMESPACE,
        "workload": WORKLOAD,
        "deployment": deployment,
        "pod_count": len(pods),
        "pods": []
    }

    for index, pod in enumerate(pods, start=1):

        metadata = pod["metadata"]

        pod_name = metadata["name"]
        pod_uid = metadata["uid"]

        # Los nombres y UID solo se utilizan
        # localmente para consultar Kubernetes.

        sanitized = sanitize_pod(pod, index)

        sanitized["current_logs"] = collect_logs(
            command,
            pod_name
        )

        if sanitized["restart_count"] > 0:

            sanitized["previous_logs"] = collect_logs(
                command,
                pod_name,
                previous=True
            )

        else:

            sanitized["previous_logs"] = {
                "available": False,
                "data": None,
                "reason": "NOT_REQUESTED_NO_RESTARTS"
            }

        sanitized["events"] = collect_events(
            command,
            pod_uid
        )

        evidence["pods"].append(sanitized)

    return evidence


# =========================================
# VALIDACION LOCAL SIN OPENAI
# =========================================

def main():

    with temporary_kubeconfig() as kubeconfig:

        checks = validate_permissions(kubeconfig)

        print(f"RBAC_CHECKS={checks}/{checks}")
        print(f"IDENTIDAD_REAL={IDENTITY}")
        print("RBAC_VALIDADO=OK")

        evidence = collect_workload(kubeconfig)

        print("\n=== EVIDENCIAS SANITIZADAS ===")

        print(
            json.dumps(
                evidence,
                indent=2,
                ensure_ascii=False
            )
        )

        print("REAL_KUBERNETES_ACCESS=OK")
        print("EVIDENCE_ALLOWLIST=OK")
        print("LLM_API_REQUESTS=0")
        print("WORKLOAD_MODIFICATIONS=0")

    if kubeconfig.exists():
        raise KubernetesError(
            "Temporary credentials remain"
        )

    print("CREDENCIALES_TEMPORALES_ELIMINADAS=OK")
    print("KUBERNETES_COLLECTOR=OK")


if __name__ == "__main__":
    main()
