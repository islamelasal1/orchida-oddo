#!/usr/bin/env bash
# Run the Orchida Odoo Connector (demo mode by default).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m uvicorn connector.app:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}" "$@"
