"""PyWebView JS bridge for native folder dialogs (desktop .exe)."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import webview

from app.config import settings
from app.storage.user_settings import user_settings_store

log = logging.getLogger("desktop.api")


def _unique_dest(dest_dir: Path, filename: str) -> Path:
    dest = dest_dir / filename
    if not dest.exists():
        return dest
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    n = 1
    while True:
        candidate = dest_dir / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


class DesktopApi:
    def choose_save_folder(self) -> str | None:
        try:
            window = webview.windows[0]
            result = window.create_file_dialog(webview.FOLDER_DIALOG)
            if result and len(result) > 0:
                folder = str(result[0])
                user_settings_store.set_image_save_dir(folder)
                return folder
        except Exception:
            log.exception("choose_save_folder failed")
        return None

    def get_save_folder(self) -> str | None:
        return user_settings_store.get_image_save_dir()

    def save_image(self, relative_path: str, dest_dir: str | None = None) -> dict[str, str]:
        src = (settings.data_dir / relative_path).resolve()
        data_root = settings.data_dir.resolve()
        if not str(src).startswith(str(data_root)) or not src.is_file():
            return {"error": "文件不存在"}

        folder = dest_dir or user_settings_store.get_image_save_dir()
        if not folder:
            folder = self.choose_save_folder()
        if not folder:
            return {"error": "未选择保存文件夹"}

        dest_dir_path = Path(folder).expanduser().resolve()
        dest_dir_path.mkdir(parents=True, exist_ok=True)
        dest = _unique_dest(dest_dir_path, src.name)
        shutil.copy2(src, dest)
        user_settings_store.set_image_save_dir(str(dest_dir_path))
        return {"saved_path": str(dest), "filename": dest.name}
