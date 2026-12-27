#!/bin/sh
set -eu

port=${PORT:-10000}
case "$port" in
    *[!0-9]*) echo "PORT must be an integer between 1 and 65535." >&2; exit 1 ;;
esac
if ! [ "$port" -ge 1 ] || ! [ "$port" -le 65535 ]; then
    echo "PORT must be an integer between 1 and 65535." >&2
    exit 1
fi

exec .venv/bin/uvicorn app.hosted:create_hosted_app --factory \
    --host 0.0.0.0 --port "$port" --workers 1 --no-proxy-headers \
    --timeout-keep-alive 5 --timeout-graceful-shutdown 30 --no-access-log \
    --log-config app/hosted_logging.json
