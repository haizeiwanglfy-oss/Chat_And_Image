"""
Desktop entry point — starts the backend and opens a native window.
Double-click ChatAndImage.exe to run (no command line needed).
"""

from __future__ import annotations

import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


def _setup_logging(data_dir: Path) -> None:
    log_path = data_dir / "app.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler() if os.environ.get("CHAT_IMAGE_DEBUG") else logging.NullHandler(),
        ],
    )


def _setup_env() -> None:
    os.environ["CHAT_IMAGE_DESKTOP"] = "1"
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        os.chdir(sys._MEIPASS)
    # PyInstaller windowed exe has stdout/stderr = None; uvicorn requires them.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def _find_free_port(host: str, start: int = 8765, attempts: int = 20) -> int:
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No free port in range {start}-{start + attempts - 1}")


def _wait_for_server(host: str, port: int, timeout: float | None = None) -> bool:
    if timeout is None:
        timeout = 120.0 if getattr(sys, "frozen", False) else 45.0
    url = f"http://{host}:{port}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as resp:
                if resp.status != 200:
                    time.sleep(0.2)
                    continue
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("desktop") and data.get("static_ready"):
                    return True
                if data.get("desktop") and not data.get("static_ready"):
                    logging.error("Server started but static UI not ready: %s", data)
                    return False
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            pass
        time.sleep(0.25)
    return False


def _start_server(host: str, port: int) -> None:
    log = logging.getLogger("desktop.server")
    try:
        import uvicorn

        log.info("Importing app...")
        from app.main import app

        log.info("Uvicorn starting on %s:%s", host, port)
        uvicorn.run(
            app,
            host=host,
            port=port,
            log_config=None,
            access_log=False,
        )
    except Exception:
        log.exception("Server crashed")
        raise


def _show_error(message: str) -> None:
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, "Chat & Image", 0x10)  # type: ignore[attr-defined]
    except Exception:
        print(message, file=sys.stderr)


def main() -> None:
    _setup_env()

    from app.config import settings

    _setup_logging(settings.data_dir)
    log = logging.getLogger("desktop")
    log.info("Starting Chat & Image desktop (frozen=%s)", getattr(sys, "frozen", False))
    log.info("Data dir: %s", settings.data_dir)
    log.info("MEIPASS: %s", getattr(sys, "_MEIPASS", None))

    host = settings.host

    try:
        port = _find_free_port(host, settings.port)
    except RuntimeError as e:
        _show_error(str(e))
        sys.exit(1)

    if port != settings.port:
        log.warning("Port %s busy, using %s instead", settings.port, port)

    url = f"http://{host}:{port}"
    os.environ["CHAT_IMAGE_PORT"] = str(port)

    server_thread = threading.Thread(target=_start_server, args=(host, port), daemon=True)
    server_thread.start()

    if not _wait_for_server(host, port):
        _show_error(
            f"应用服务启动失败。\n\n"
            f"请确认端口 {port} 可用，或查看日志：\n{settings.data_dir / 'app.log'}"
        )
        sys.exit(1)

    log.info("Opening window at %s", url)

    import webview

    from app.desktop_api import DesktopApi

    window = webview.create_window(
        settings.app_name,
        url,
        width=1280,
        height=840,
        min_size=(900, 600),
        js_api=DesktopApi(),
    )
    webview.start(debug=bool(os.environ.get("CHAT_IMAGE_DEBUG")))


if __name__ == "__main__":
    main()
