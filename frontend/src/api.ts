const BASE = "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    try {
      const json = JSON.parse(text);
      if (json.detail) throw new Error(typeof json.detail === "string" ? json.detail : JSON.stringify(json.detail));
    } catch (e) {
      if (e instanceof Error && e.message !== text) throw e;
    }
    throw new Error(text || res.statusText);
  }
  return res.json();
}

export interface WorkflowMeta {
  id: string;
  name: string;
  description: string;
}

export interface LLMEditableParam {
  key: string;
  label: string;
  node_id: string;
  field: string;
  type: string;
  required: boolean;
  default?: unknown;
  description: string;
  llm_hint: string;
  min_value?: number;
  max_value?: number;
  enum_values: string[];
}

export interface WorkflowConfig {
  meta: WorkflowMeta;
  base_workflow: Record<string, unknown>;
  llm_editable_params: LLMEditableParam[];
  locked_defaults: Record<string, unknown>;
}

export interface ParsedInput {
  node_id: string;
  node_type: string;
  field: string;
  value: unknown;
  value_type: string;
}

export interface SkillMeta {
  id: string;
  name: string;
  description: string;
}

export interface SkillConfig {
  meta: SkillMeta;
  content: string;
}

export interface PresetMeta {
  id: string;
  name: string;
  description: string;
}

export interface PresetConfig {
  meta: PresetMeta;
  llm: {
    provider: string;
    model: string;
    api_key?: string;
    base_url?: string;
    temperature: number;
  };
  skill_ids: string[];
  comfyui_backend_id?: string;
  default_workflow_id?: string;
  allowed_workflow_ids: string[];
  system_prompt_extra: string;
}

export interface ComfyUIBackend {
  id: string;
  name: string;
  type: string;
  base_url: string;
  api_key?: string;
  enabled: boolean;
}

export interface ImageTask {
  id: string;
  workflow_id: string;
  backend_id: string;
  status: string;
  params: Record<string, unknown>;
  output_images: string[];
  decoded_images?: Record<string, string>;
  error?: string;
  created_at: string;
  source?: string;
}

export interface ChatSessionMeta {
  id: string;
  title: string;
  preset_id: string | null;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatSession {
  id: string;
  title: string;
  preset_id: string | null;
  messages: { id?: string; role: string; content: string; task_ids?: string[] }[];
  created_at: string;
  updated_at: string;
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  listWorkflows: () => request<WorkflowMeta[]>("/workflows"),
  getWorkflow: (id: string) => request<WorkflowConfig>(`/workflows/${id}`),
  importWorkflowFile: async (file: File, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    const res = await fetch(`${BASE}/workflows/import-file`, { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<WorkflowConfig>;
  },
  parseInputs: (id: string) => request<ParsedInput[]>(`/workflows/${id}/parse-inputs`),
  updateLlmParams: (id: string, params: LLMEditableParam[], locked: Record<string, unknown>) =>
    request<WorkflowConfig>(`/workflows/${id}/llm-params`, {
      method: "PUT",
      body: JSON.stringify({ llm_editable_params: params, locked_defaults: locked }),
    }),
  getToolSchema: (id: string) => request<Record<string, unknown>>(`/workflows/${id}/tool-schema`),
  deleteWorkflow: (id: string) => request(`/workflows/${id}`, { method: "DELETE" }),

  listSkills: () => request<SkillMeta[]>("/skills"),
  getSkill: (id: string) => request<SkillConfig>(`/skills/${id}`),
  uploadSkill: async (file: File, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    const res = await fetch(`${BASE}/skills/upload`, { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  createSkill: (name: string, content: string, description = "") =>
    request<SkillConfig>("/skills", { method: "POST", body: JSON.stringify({ name, content, description }) }),

  listPresets: () => request<PresetMeta[]>("/presets"),
  getPreset: (id: string) => request<PresetConfig>(`/presets/${id}`),
  savePreset: (config: PresetConfig) =>
    request<PresetConfig>(`/presets/${config.meta.id ? "" : ""}${config.meta.id ? "" : ""}`, {
      method: config.meta.id ? "PUT" : "POST",
      body: JSON.stringify(config),
    }).catch(() =>
      request<PresetConfig>(`/presets`, { method: "POST", body: JSON.stringify(config) })
    ),
  createPreset: (config: PresetConfig) =>
    request<PresetConfig>("/presets", { method: "POST", body: JSON.stringify(config) }),
  updatePreset: (id: string, config: PresetConfig) =>
    request<PresetConfig>(`/presets/${id}`, { method: "PUT", body: JSON.stringify(config) }),

  fetchLlmModels: (provider: string, api_key: string, base_url?: string) =>
    request<{ models: string[] }>("/llm/models", {
      method: "POST",
      body: JSON.stringify({ provider, api_key, base_url: base_url || null }),
    }),

  listBackends: () => request<ComfyUIBackend[]>("/backends"),
  saveBackend: (b: ComfyUIBackend) => request<ComfyUIBackend>("/backends", { method: "POST", body: JSON.stringify(b) }),
  deleteBackend: (id: string) => request<{ ok: boolean }>(`/backends/${id}`, { method: "DELETE" }),
  backendHealth: (id: string) => request<{ ok: boolean; url?: string; error?: string; status_code?: number }>(`/backends/${id}/health`),
  testBackend: (b: ComfyUIBackend) =>
    request<{ ok: boolean; url?: string; error?: string; status_code?: number }>("/backends/test", {
      method: "POST",
      body: JSON.stringify(b),
    }),

  listTasks: () => request<ImageTask[]>("/tasks"),
  submitTask: (workflow_id: string, params: Record<string, unknown>, backend_id?: string) =>
    request<ImageTask>("/tasks", {
      method: "POST",
      body: JSON.stringify({ workflow_id, params, backend_id }),
    }),

  chat: (messages: { role: string; content: string }[], preset_id?: string) =>
    request<{ content: string; tool_calls: unknown[]; image_task_ids: string[] }>("/chat", {
      method: "POST",
      body: JSON.stringify({ messages, preset_id }),
    }),

  listSessions: () => request<ChatSessionMeta[]>("/sessions"),
  createSession: (body: { preset_id?: string; title?: string }) =>
    request<ChatSession>("/sessions", { method: "POST", body: JSON.stringify(body) }),
  getSession: (id: string) => request<ChatSession>(`/sessions/${id}`),
  updateSession: (
    id: string,
    body: {
      title?: string;
      preset_id?: string | null;
      messages?: { id?: string; role: string; content: string; task_ids?: string[] }[];
    }
  ) => request<ChatSession>(`/sessions/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteSession: (id: string) => request<{ ok: boolean }>(`/sessions/${id}`, { method: "DELETE" }),

  getSettings: () => request<{ image_save_dir?: string; auto_duck_decode?: boolean }>("/settings"),
  updateSettings: (body: { image_save_dir?: string | null; auto_duck_decode?: boolean }) =>
    request<{ image_save_dir?: string; auto_duck_decode?: boolean }>("/settings", {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  duckDecode: (path: string, taskId?: string, password?: string) =>
    request<{ ok: boolean; decoded_path: string; media_type: string; source_path: string }>(
      "/files/duck-decode",
      {
        method: "POST",
        body: JSON.stringify({ path, task_id: taskId || null, password: password || "" }),
      }
    ),
  exportFile: (path: string, dest_dir?: string) =>
    request<{ saved_path: string; filename: string }>("/files/export", {
      method: "POST",
      body: JSON.stringify({ path, dest_dir: dest_dir || null }),
    }),

  uploadFile: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${BASE}/uploads`, { method: "POST", body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<{ id: string; path: string }>;
  },

  fileUrl: (path: string) => `/api/files/${path}`,
};

export function connectTaskWs(onUpdate: (task: ImageTask) => void, onSnapshot?: (tasks: ImageTask[]) => void) {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/tasks`);
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "task_update") onUpdate(msg.data);
    if (msg.type === "tasks_snapshot" && onSnapshot) onSnapshot(msg.data);
  };
  return ws;
}

export function connectChatWs() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return new WebSocket(`${proto}://${location.host}/ws/chat`);
}
