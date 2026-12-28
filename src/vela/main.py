from __future__ import annotations

import argparse
import socket
import sys
import threading
import time

import uvicorn

from .server import create_mcp
from .state import Store
from .web import DEFAULT_ALLOWED_HOSTS, EMBED_FRAME_ANCESTORS, create_app


def main():
    parser = argparse.ArgumentParser(description="Start Vela MCP and its local browser server.")
    parser.add_argument("--port", type=int, default=8765, help="Local browser port (0 for an available port)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Address to serve the browser interface on. Defaults to 127.0.0.1, "
                             "this machine only. Pass a private address, such as a Tailscale or "
                             "VPN one, to open a dashboard from another device. Not 0.0.0.0, "
                             "which would expose it on every network this machine joins.")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be in 0–65535")
    if not args.host:
        parser.error("Host must not be empty")
    if args.host == "0.0.0.0":  # noqa: S104 - rejected, never bound
        parser.error("Refusing to serve on 0.0.0.0; name the one private address to serve on")

    # Bind before launching MCP so a port or address conflict fails clearly.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((args.host, args.port))
        except OSError as error:
            parser.error(f"Cannot serve on {args.host}:{args.port} — {error.strerror}")
        sock.listen(128)
        host, port = sock.getsockname()
        if host not in DEFAULT_ALLOWED_HOSTS:
            print(f"Vela is serving on http://{host}:{port}, reachable by anything that can route "
                  f"to {host}. A dashboard URL is the only secret protecting it.", file=sys.stderr)
        store = Store(f"http://{host}:{port}")
        # A chart may be framed from a screen on the same machine -- which is
        # the address Vela was told to serve on, whatever that is. Nothing
        # wider: the dashboard page itself is still framed by nobody.
        app = create_app(store, allowed_hosts=[*DEFAULT_ALLOWED_HOSTS, host],
                         embed_frame_ancestors=[*EMBED_FRAME_ANCESTORS, f"http://{host}:*"])
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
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
