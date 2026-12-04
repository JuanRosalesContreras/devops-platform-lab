#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHART="$ROOT/helm/devops-platform"

ARTIFACTS="${1:-$HOME/devops/artifacts/helm-ci}"

mkdir -p "$ARTIFACTS"
ARTIFACTS="$(cd "$ARTIFACTS" && pwd)"

TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT

VERSION="$(helm show chart "$CHART" | awk '$1 == "version:" {print $2}')"

test -n "$VERSION"

PACKAGE="$ARTIFACTS/devops-platform-${VERSION}.tgz"

echo "========================================"
echo "HELM CI - VALIDACION AUTOMATIZADA"
echo "========================================"

echo
echo "=== HELM VERSION ==="
helm version

echo
echo "=== CHART METADATA ==="
helm show chart "$CHART"

for env in dev qa prod; do

  echo
  echo "=== HELM LINT: ${env^^} ==="

  helm lint "$CHART" \
    -f "$CHART/values-${env}.yaml"

  echo
  echo "=== HELM TEMPLATE: ${env^^} ==="

  helm template "devops-${env}" "$CHART" \
    --namespace "helm-${env}" \
    -f "$CHART/values-${env}.yaml" \
    > "$TEMP_DIR/${env}-source.yaml"

  RENDERED="$TEMP_DIR/${env}-source.yaml"

  if [[ "$env" == "prod" ]]; then
    grep -Eq '^  replicas: 2$' "$RENDERED"
    grep -q 'topologySpreadConstraints:' "$RENDERED"
  else
    grep -Eq '^  replicas: 1$' "$RENDERED"

    if grep -q 'topologySpreadConstraints:' "$RENDERED"; then
      echo "ERROR: Topology Spread no esperado en $env"
      exit 1
    fi
  fi

  grep -Fq "value: \"$env\"" "$RENDERED"

  echo "VALIDACION ${env^^}: OK"

done

echo
echo "=== HELM PACKAGE ==="

helm package "$CHART" \
  --destination "$ARTIFACTS"

test -f "$PACKAGE"

echo
echo "=== CHECKSUM SHA256 ==="

(
  cd "$ARTIFACTS"

  sha256sum "$(basename "$PACKAGE")" \
    > "$(basename "$PACKAGE").sha256"

  sha256sum -c "$(basename "$PACKAGE").sha256"
)

echo
echo "=== CONTENIDO DEL PAQUETE ==="

tar -tzf "$PACKAGE"

tar -xzf "$PACKAGE" -C "$TEMP_DIR"

echo
echo "=== VALIDACION DEL PAQUETE ==="

for env in dev qa prod; do

  helm template "devops-${env}" "$PACKAGE" \
    --namespace "helm-${env}" \
    -f "$TEMP_DIR/devops-platform/values-${env}.yaml" \
    > "$TEMP_DIR/${env}-package.yaml"

  diff -u \
    "$TEMP_DIR/${env}-source.yaml" \
    "$TEMP_DIR/${env}-package.yaml"

  echo "MANIFIESTOS ${env^^}: IDENTICOS"

done

echo
echo "=== ARTEFACTOS GENERADOS ==="

ls -lh "$PACKAGE" "$PACKAGE.sha256"

echo
echo "========================================"
echo "HELM CI: OK"
echo "========================================"
