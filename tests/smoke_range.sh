#!/usr/bin/env bash
# Runtime smoke check for ID-addressed byte-range streaming (design D7).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
    PYTHON="python3"
fi

TMP="$(mktemp -d)"
SERVER_PID=""
cleanup() {
    if [[ -n "$SERVER_PID" ]]; then
        kill "$SERVER_PID" 2>/dev/null || true
        wait "$SERVER_PID" 2>/dev/null || true
    fi
    rm -rf "$TMP"
}
trap cleanup EXIT

fail() {
    echo "FAIL: $1" >&2
    exit 1
}

export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export DB_PATH="$TMP/range.db"
export VIDEO_ROOT="$TMP/videos"

"$PYTHON" - <<'PY'
import os
import sqlite3
from pathlib import Path

from app.db import init_db, register_video

root = Path(os.environ["VIDEO_ROOT"])
root.mkdir(parents=True, exist_ok=True)
(root / "clip.mp4").write_bytes(bytes(i % 251 for i in range(300)))
init_db(os.environ["DB_PATH"])
connection = sqlite3.connect(os.environ["DB_PATH"])
register_video(connection, "clip-id", "Clip", "clip.mp4", True)
connection.commit()
connection.close()
PY

PORT="$("$PYTHON" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
export PORT

"$PYTHON" - <<'PY' >"$TMP/server.log" 2>&1 &
import os

from app import create_app

app = create_app(overrides={
    "DB_PATH": os.environ["DB_PATH"],
    "VIDEO_ROOT": os.environ["VIDEO_ROOT"],
    "SESSION_SECRET": "smoke-secret",
})
app.run(host="127.0.0.1", port=int(os.environ["PORT"]), use_reloader=False, threaded=True)
PY
SERVER_PID=$!

URL="http://127.0.0.1:$PORT"
ready=0
for _ in $(seq 1 50); do
    code="$(curl -s --max-time 1 -o /dev/null -w '%{http_code}' "$URL/v/__ready" 2>/dev/null || true)"
    if [[ "$code" == "404" ]]; then
        ready=1
        break
    fi
    sleep 0.1
done
[[ "$ready" -eq 1 ]] || { cat "$TMP/server.log" >&2; fail "server did not start"; }

# Design D7: curl -i with the exact seek request from the spec scenario.
PARTIAL="$TMP/partial.txt"
curl -sS -i -H 'Range: bytes=100-199' "$URL/v/clip-id" > "$PARTIAL"
grep -qi '^HTTP/1.1 206 Partial Content' "$PARTIAL" || fail "expected 206"
grep -qi '^Accept-Ranges: bytes' "$PARTIAL" || fail "missing Accept-Ranges"
grep -qi '^Content-Range: bytes 100-199/300' "$PARTIAL" || fail "missing Content-Range"
grep -qi '^Content-Length: 100' "$PARTIAL" || fail "missing Content-Length"
grep -qi '^Content-Type: video/mp4' "$PARTIAL" || fail "missing Content-Type"
grep -qi '^X-Content-Type-Options: nosniff' "$PARTIAL" || fail "missing nosniff"

curl -sS -D "$TMP/h206" -o "$TMP/b206.bin" -H 'Range: bytes=100-199' "$URL/v/clip-id"
"$PYTHON" -c 'import sys; sys.stdout.buffer.write(bytes(i % 251 for i in range(100, 200)))' > "$TMP/expected206.bin"
cmp -s "$TMP/b206.bin" "$TMP/expected206.bin" || fail "206 body is not bytes 100-199"

CODE_416="$(curl -sS -D "$TMP/h416" -o "$TMP/b416" -w '%{http_code}' -H 'Range: bytes=400-499' "$URL/v/clip-id")"
[[ "$CODE_416" == "416" ]] || fail "expected 416, got $CODE_416"
grep -qi '^Content-Range: bytes \*/300' "$TMP/h416" || fail "416 missing Content-Range"
[[ ! -s "$TMP/b416" ]] || fail "416 body must be empty"

CODE_200="$(curl -sS -D "$TMP/h200" -o "$TMP/b200.bin" -w '%{http_code}' "$URL/v/clip-id")"
[[ "$CODE_200" == "200" ]] || fail "expected 200 without Range, got $CODE_200"
grep -qi '^Accept-Ranges: bytes' "$TMP/h200" || fail "200 missing Accept-Ranges"
grep -qi '^X-Content-Type-Options: nosniff' "$TMP/h200" || fail "200 missing nosniff"
"$PYTHON" -c 'import sys; sys.stdout.buffer.write(bytes(i % 251 for i in range(300)))' > "$TMP/expected200.bin"
cmp -s "$TMP/b200.bin" "$TMP/expected200.bin" || fail "200 body is not the full file"

for ID in missing-id clip.mp4 '..%2F..%2Foutside.mp4'; do
    code="$(curl -sS -o "$TMP/deny" -w '%{http_code}' "$URL/v/$ID")"
    [[ "$code" == "404" ]] || fail "expected denial for $ID, got $code"
    if grep -Fqi -e "$TMP" -e 'data/videos' -e 'stored_filename' -e 'clip.mp4' "$TMP/deny"; then
        fail "path or registry detail leaked for $ID"
    fi
done

echo "PASS: 206 exact bytes/headers, 416, 200, and opaque-ID denial (smoke_range.sh)"
