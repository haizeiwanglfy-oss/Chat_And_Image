import { useEffect, useRef, useState } from "react";
import { api } from "../api";

interface ImageLightboxProps {
  src: string;
  alt?: string;
  relativePath: string;
  rawPath: string;
  taskId?: string;
  mediaType?: string;
  saveFolder: string | null;
  onClose: () => void;
  onChooseFolder: () => void;
  onSave: (relativePath: string) => Promise<{ ok: boolean; message: string }>;
  onDecode: (rawPath: string, taskId?: string) => Promise<{ ok: boolean; message: string; decodedPath?: string; mediaType?: string }>;
  onDecoded?: (decodedPath: string, mediaType: string) => void;
}

function isVideoPath(path: string) {
  return /\.(mp4|webm|mov|avi)$/i.test(path);
}

export default function ImageLightbox({
  src,
  alt = "output",
  relativePath,
  rawPath,
  taskId,
  mediaType,
  saveFolder,
  onClose,
  onChooseFolder,
  onSave,
  onDecode,
  onDecoded,
}: ImageLightboxProps) {
  const backdropRef = useRef<HTMLDivElement>(null);
  const [decoding, setDecoding] = useState(false);
  const [displaySrc, setDisplaySrc] = useState(src);
  const [displayPath, setDisplayPath] = useState(relativePath);
  const [displayType, setDisplayType] = useState(mediaType || (isVideoPath(relativePath) ? "video" : "image"));

  useEffect(() => {
    setDisplaySrc(src);
    setDisplayPath(relativePath);
    setDisplayType(mediaType || (isVideoPath(relativePath) ? "video" : "image"));
  }, [src, relativePath, mediaType]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const handleSave = async () => {
    const result = await onSave(displayPath);
    alert(result.message);
  };

  const handleDecode = async () => {
    setDecoding(true);
    try {
      const result = await onDecode(rawPath, taskId);
      if (result.ok && result.decodedPath) {
        setDisplayPath(result.decodedPath);
        setDisplaySrc(api.fileUrl(result.decodedPath));
        setDisplayType(result.mediaType || "image");
        onDecoded?.(result.decodedPath, result.mediaType || "image");
      }
      alert(result.message);
    } finally {
      setDecoding(false);
    }
  };

  const showVideo = displayType === "video" || isVideoPath(displayPath);

  return (
    <div
      className="lightbox-backdrop"
      ref={backdropRef}
      onClick={(e) => e.target === backdropRef.current && onClose()}
      role="dialog"
      aria-modal="true"
    >
      <div className="lightbox-panel">
        <button type="button" className="lightbox-close" onClick={onClose} aria-label="关闭">
          ×
        </button>
        {showVideo ? (
          <video src={displaySrc} className="lightbox-image lightbox-video" controls autoPlay />
        ) : (
          <img src={displaySrc} alt={alt} className="lightbox-image" />
        )}
        <div className="lightbox-actions">
          <button type="button" className="btn primary" onClick={handleSave}>
            保存
          </button>
          <button type="button" className="btn" onClick={handleDecode} disabled={decoding}>
            {decoding ? "解码中…" : "黄鸭解码"}
          </button>
          <button type="button" className="btn" onClick={onChooseFolder}>
            {saveFolder ? "更改保存文件夹" : "选择保存文件夹"}
          </button>
          {saveFolder && <span className="lightbox-folder hint">当前：{saveFolder}</span>}
        </div>
      </div>
    </div>
  );
}

export function taskDisplayPath(task: { output_images?: string[]; decoded_images?: Record<string, string> }, raw: string) {
  return task.decoded_images?.[raw] ?? raw;
}

export function taskMediaType(path: string) {
  return isVideoPath(path) ? "video" : "image";
}
