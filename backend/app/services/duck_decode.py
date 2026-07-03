"""Built-in 黄鸭图 (SuperSecureMediaProtection) decode — based on SS_tools open-source algorithm."""

from __future__ import annotations

import hashlib
import struct
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.config import settings

WATERMARK_SKIP_W_RATIO = 0.40
WATERMARK_SKIP_H_RATIO = 0.08


class DuckDecodeError(Exception):
    pass


@dataclass
class DuckDecodeResult:
    success: bool
    relative_path: str | None = None
    media_type: str = "unknown"  # image | video | text | binary
    error: str | None = None
    source_path: str | None = None


def _extract_payload_with_k(arr: np.ndarray, k: int) -> bytes:
    h, w, c = arr.shape
    skip_w = int(w * WATERMARK_SKIP_W_RATIO)
    skip_h = int(h * WATERMARK_SKIP_H_RATIO)
    mask2d = np.ones((h, w), dtype=bool)
    if skip_w > 0 and skip_h > 0:
        mask2d[:skip_h, :skip_w] = False
    mask3d = np.repeat(mask2d[:, :, None], c, axis=2)
    flat = arr.reshape(-1)
    idxs = np.flatnonzero(mask3d.reshape(-1))
    vals = (flat[idxs] & ((1 << k) - 1)).astype(np.uint8)
    ub = np.unpackbits(vals, bitorder="big").reshape(-1, 8)[:, -k:]
    bits = ub.reshape(-1)
    if len(bits) < 32:
        raise DuckDecodeError("图像数据不足，可能不是黄鸭加密图")
    len_bits = bits[:32]
    length_bytes = np.packbits(len_bits, bitorder="big").tobytes()
    header_len = struct.unpack(">I", length_bytes)[0]
    total_bits = 32 + header_len * 8
    if header_len <= 0 or total_bits > len(bits):
        raise DuckDecodeError("载荷长度异常，可能不是黄鸭加密图")
    payload_bits = bits[32 : 32 + header_len * 8]
    return np.packbits(payload_bits, bitorder="big").tobytes()


def _generate_key_stream(password: str, salt: bytes, length: int) -> bytes:
    key_material = (password + salt.hex()).encode("utf-8")
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(key_material + str(counter).encode("utf-8")).digest())
        counter += 1
    return bytes(out[:length])


def _parse_header(header: bytes, password: str) -> tuple[bytes, str]:
    idx = 0
    if len(header) < 1:
        raise DuckDecodeError("文件头损坏")
    has_pwd = header[0] == 1
    idx += 1
    pwd_hash = b""
    salt = b""
    if has_pwd:
        if len(header) < idx + 32 + 16:
            raise DuckDecodeError("文件头损坏")
        pwd_hash = header[idx : idx + 32]
        idx += 32
        salt = header[idx : idx + 16]
        idx += 16
    if len(header) < idx + 1:
        raise DuckDecodeError("文件头损坏")
    ext_len = header[idx]
    idx += 1
    if len(header) < idx + ext_len + 4:
        raise DuckDecodeError("文件头损坏")
    ext = header[idx : idx + ext_len].decode("utf-8", errors="ignore")
    idx += ext_len
    data_len = struct.unpack(">I", header[idx : idx + 4])[0]
    idx += 4
    data = header[idx:]
    if len(data) != data_len:
        raise DuckDecodeError("数据长度不匹配")
    if not has_pwd:
        return data, ext
    if not password:
        raise DuckDecodeError("该图片需要密码才能解码")
    check_hash = hashlib.sha256((password + salt.hex()).encode("utf-8")).digest()
    if check_hash != pwd_hash:
        raise DuckDecodeError("密码错误")
    ks = _generate_key_stream(password, salt, len(data))
    plain = bytes(a ^ b for a, b in zip(data, ks))
    return plain, ext


def _binpng_bytes_to_mp4_bytes(png_path: Path) -> bytes:
    img = Image.open(png_path).convert("RGB")
    arr = np.array(img).astype(np.uint8)
    flat = arr.reshape(-1, 3).reshape(-1)
    return flat.tobytes().rstrip(b"\x00")


def _media_type_for_ext(ext: str) -> str:
    e = ext.lower().lstrip(".")
    if e in ("png", "jpg", "jpeg", "webp", "bmp", "gif"):
        return "image"
    if e in ("mp4", "webm", "mov", "avi"):
        return "video"
    if e == "txt":
        return "text"
    return "binary"


def extract_duck_password_from_workflow(workflow: dict[str, Any]) -> str:
    for node in workflow.values():
        if not isinstance(node, dict):
            continue
        class_type = str(node.get("class_type", ""))
        if "DuckHide" in class_type or class_type in ("DuckHideNode", "duck_encode_node"):
            inputs = node.get("inputs", {})
            if isinstance(inputs, dict):
                pwd = inputs.get("password", "")
                if pwd:
                    return str(pwd)
    return ""


def decode_duck_image(
    source_path: Path,
    output_dir: Path | None = None,
    password: str = "",
    output_stem: str | None = None,
) -> DuckDecodeResult:
    rel_source = None
    try:
        rel_source = str(source_path.resolve().relative_to(settings.data_dir.resolve()))
    except ValueError:
        rel_source = str(source_path)

    if not source_path.is_file():
        return DuckDecodeResult(False, error="源文件不存在", source_path=rel_source)

    try:
        pil = Image.open(source_path).convert("RGB")
    except Exception as e:
        return DuckDecodeResult(False, error=f"无法读取图片: {e}", source_path=rel_source)

    arr = np.array(pil).astype(np.uint8)
    raw = None
    ext = None
    last_err: Exception | None = None
    for k in (2, 6, 8):
        try:
            header = _extract_payload_with_k(arr, k)
            raw, ext = _parse_header(header, password)
            break
        except Exception as e:
            last_err = e
            continue

    if raw is None:
        msg = str(last_err) if last_err else "解析失败，可能不是黄鸭加密图"
        return DuckDecodeResult(False, error=msg, source_path=rel_source)

    ext = ext or "bin"
    if ext.startswith("."):
        ext = ext[1:]

    out_dir = output_dir or source_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = output_stem or f"decoded_{source_path.stem}"
    final_ext = ext

    if ext.endswith("binpng"):
        with tempfile.NamedTemporaryFile(suffix=".binpng", delete=False) as tf:
            tmp_png = Path(tf.name)
        try:
            tmp_png.write_bytes(raw)
            mp4_bytes = _binpng_bytes_to_mp4_bytes(tmp_png)
            out_path = out_dir / f"{stem}.mp4"
            out_path.write_bytes(mp4_bytes)
            final_ext = "mp4"
        finally:
            tmp_png.unlink(missing_ok=True)
    else:
        out_path = out_dir / f"{stem}.{ext}"
        out_path.write_bytes(raw)

    try:
        rel_out = str(out_path.resolve().relative_to(settings.data_dir.resolve()))
    except ValueError:
        rel_out = str(out_path)

    media_type = _media_type_for_ext(final_ext)
    return DuckDecodeResult(
        success=True,
        relative_path=rel_out,
        media_type=media_type,
        source_path=rel_source,
    )


def decode_duck_file(relative_path: str, password: str = "") -> DuckDecodeResult:
    full = (settings.data_dir / relative_path).resolve()
    data_root = settings.data_dir.resolve()
    if not str(full).startswith(str(data_root)):
        return DuckDecodeResult(False, error="无效路径", source_path=relative_path)
    return decode_duck_image(full, output_dir=full.parent, password=password)
