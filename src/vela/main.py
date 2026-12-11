from __future__ import annotations

import argparse
import socket
import threading
import time

import uvicorn

from .server import create_mcp
from .state import Store
from .web import create_app


def main():
    parser = argparse.ArgumentParser(description="Start Vela MCP and its local browser server.")
    parser.add_argument("--port", type=int, default=8765, help="Local browser port (0 for an available port)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be in 0–65535")

    # Bind before launching MCP so a port conflict fails clearly. Only loopback.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", args.port))
        sock.listen(128)
        port = sock.getsockname()[1]
        store = Store(f"http://127.0.0.1:{port}")
        server = uvicorn.Server(uvicorn.Config(create_app(store), log_level="warning", access_log=False))
        web_thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        web_thread.start()
        deadline = time.monotonic() + 5
        while not server.started:
            if not web_thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Vela browser server failed to start")
            time.sleep(0.01)
        try:
            create_mcp(store).run(transport="stdio")
        finally:
            server.should_exit = True
            web_thread.join(timeout=2)


if __name__ == "__main__":
    main()
