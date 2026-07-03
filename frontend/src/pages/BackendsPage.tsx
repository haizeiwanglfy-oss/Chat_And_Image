import { useEffect, useState } from "react";
import { api, ComfyUIBackend } from "../api";

const emptyBackend = (): ComfyUIBackend => ({
  id: crypto.randomUUID().slice(0, 8),
  name: "新后端",
  type: "cloud",
  base_url: "https://",
  enabled: true,
});

function formatHealth(res: { ok: boolean; url?: string; error?: string; status_code?: number | null }) {
  if (res.ok) return `✓ 连接正常 (${res.url})`;
  const parts = ["✗ 无法连接"];
  if (res.url) parts.push(res.url);
  if (res.status_code) parts.push(`HTTP ${res.status_code}`);
  if (res.error) parts.push(res.error.slice(0, 120));
  return parts.join(" · ");
}

export default function BackendsPage() {
  const [backends, setBackends] = useState<ComfyUIBackend[]>([]);
  const [form, setForm] = useState<ComfyUIBackend>(emptyBackend());
  const [health, setHealth] = useState("");

  const load = () => api.listBackends().then(setBackends).catch(console.error);
  useEffect(() => { load(); }, []);

  const save = async () => {
    if (!form.base_url.trim()) {
      alert("请填写 Base URL");
      return;
    }
    await api.saveBackend(form);
    await load();
    setHealth("已保存");
  };

  const check = async () => {
    if (!form.base_url.trim()) {
      setHealth("✗ 请先填写 Base URL");
      return;
    }
    setHealth("检测中…");
    try {
      const res = await api.testBackend(form);
      setHealth(formatHealth(res));
    } catch (e) {
      setHealth(`✗ 检测失败: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  const remove = async (b: ComfyUIBackend) => {
    if (!confirm(`确定删除后端「${b.name}」？此操作不可恢复。`)) return;
    try {
      const res = await api.deleteBackend(b.id);
      if (!res.ok) {
        alert("删除失败：未找到该后端");
        return;
      }
      if (form.id === b.id) {
        setForm(emptyBackend());
        setHealth("");
      }
      await load();
    } catch (e) {
      alert(`删除失败: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  const isEditingExisting = backends.some((b) => b.id === form.id);

  return (
    <div className="page">
      <header className="page-header">
        <h1>ComfyUI 后端</h1>
        <p className="subtitle">支持本地与云端 ComfyUI 实例。检测连接会使用下方表单中的 URL，无需先保存。</p>
      </header>

      <div className="card">
        <h2>添加 / 编辑后端</h2>
        <div className="form-row">
          <label>
            名称
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </label>
          <label>
            类型
            <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              <option value="local">本地</option>
              <option value="cloud">云端</option>
            </select>
          </label>
          <label>
            Base URL
            <input
              value={form.base_url}
              onChange={(e) => setForm({ ...form, base_url: e.target.value })}
              placeholder="https://your-comfyui.example.com 或 http://127.0.0.1:8188"
            />
          </label>
          <label>
            API Key（可选）
            <input type="password" value={form.api_key || ""} onChange={(e) => setForm({ ...form, api_key: e.target.value })} />
          </label>
        </div>
        <p className="hint">
          标准 ComfyUI：填实例根地址，如 http://127.0.0.1:8188。
          RunningHub：填 API 页完整 URL，如 https://www.runninghub.ai/openapi/v2/run/workflow/1234567890，并填写 API Key。
        </p>
        <div className="header-actions">
          <button className="btn primary" onClick={save}>保存</button>
          <button className="btn" onClick={check}>检测连接</button>
          {isEditingExisting && (
            <button className="btn danger" onClick={() => remove(form)}>删除</button>
          )}
        </div>
        {health && <p className={`health-result ${health.startsWith("✓") ? "ok" : health.startsWith("已") ? "" : "error"}`}>{health}</p>}
      </div>

      <div className="backend-list">
        {backends.map((b) => (
          <div key={b.id} className="card">
            <strong>{b.name}</strong>
            <span className={`badge ${b.type}`}>{b.type}</span>
            <p className="mono">{b.base_url}</p>
            <div className="header-actions">
              <button className="btn" onClick={() => { setForm(b); setHealth(""); }}>编辑</button>
              <button className="btn danger" onClick={() => remove(b)}>删除</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
