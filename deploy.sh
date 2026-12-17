#!/usr/bin/env bash
set -euo pipefail

RELEASE_NAME="webapp"
CHART_PATH="./helm/webapp"
NAMESPACE="k7y6ja"

if ! command -v helm >/dev/null 2>&1; then
    echo "Hiba: a Helm nincs telepítve vagy nem található a PATH-ban."
    exit 1
fi

echo "Helm chart ellenőrzése..."
helm lint "$CHART_PATH"

echo "Alkalmazás telepítése / frissítése ($RELEASE_NAME -> $NAMESPACE)..."
helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
    --namespace "$NAMESPACE" \
    --create-namespace

echo "Helm release állapota:"
helm status "$RELEASE_NAME" -n "$NAMESPACE"
