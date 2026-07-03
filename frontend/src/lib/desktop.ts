export interface PyWebViewApi {
  choose_save_folder: () => Promise<string | null>;
  get_save_folder: () => Promise<string | null>;
  save_image: (
    relativePath: string,
    destDir?: string | null
  ) => Promise<{ saved_path?: string; filename?: string; error?: string }>;
}

declare global {
  interface Window {
    pywebview?: {
      api: PyWebViewApi;
    };
  }
}

export function hasDesktopApi(): boolean {
  return typeof window.pywebview?.api?.save_image === "function";
}

export async function chooseSaveFolder(): Promise<string | null> {
  if (hasDesktopApi()) {
    return window.pywebview!.api.choose_save_folder();
  }
  return null;
}

export async function getSaveFolder(): Promise<string | null> {
  if (hasDesktopApi()) {
    return window.pywebview!.api.get_save_folder();
  }
  return localStorage.getItem("image_save_dir");
}

export async function saveImageToFolder(
  relativePath: string,
  destDir?: string | null
): Promise<{ saved_path?: string; filename?: string; error?: string }> {
  if (hasDesktopApi()) {
    return window.pywebview!.api.save_image(relativePath, destDir ?? null);
  }
  const folder = destDir || localStorage.getItem("image_save_dir");
  if (!folder) {
    return { error: "请先设置保存文件夹" };
  }
  const { api } = await import("../api");
  try {
    return await api.exportFile(relativePath, folder);
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  }
}
