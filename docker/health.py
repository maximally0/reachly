"""Check the shared status endpoint without exposing data or following redirects."""

import http.client
import json
import os
import sys
from urllib.parse import urlsplit


def ready():
    worker = sys.argv[1:] == ["worker"]
    server = "api" if worker else "127.0.0.1"
    host = urlsplit(os.getenv("REACHLY_ORIGIN", "http://127.0.0.1:7788")).netloc
    conn = http.client.HTTPConnection(server, 7788, timeout=3)
    try:
        conn.request("GET", "/api/health", headers={"Host": host})
        response = conn.getresponse()
        status = json.loads(response.read(4096)) if response.status == 200 else {}
        return status.get("status") == "ok" and (not worker or status.get("worker") is True)
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(0 if ready() else 1)
