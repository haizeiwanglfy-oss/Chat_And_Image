import { useEffect, useState } from "react";
import { api, ComfyUIBackend, PresetConfig, PresetMeta, SkillMeta, WorkflowMeta } from "../api";

const emptyPreset = (): PresetConfig => ({
  meta: { id: "", name: "新预设", description: "" },
  llm: { provider: "openai", model: "", temperature: 0.7 },
  skill_ids: [],
  allowed_workflow_ids: [],
  system_prompt_extra: "",
});

const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  deepseek: "DeepSeek",
  gemini: "Gemini",
  openai_compatible: "OpenAI 兼容",
};

export default function PresetsPage() {
  const [presets, setPresets] = useState<PresetMeta[]>([]);
  const [skills, setSkills] = useState<SkillMeta[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowMeta[]>([]);
  const [backends, setBackends] = useState<ComfyUIBackend[]>([]);
  const [config, setConfig] = useState<PresetConfig>(emptyPreset());
  const [modelOptions, setModelOptions] = useState<string[]>([]);
  const [fetchingModels, setFetchingModels] = useState(false);
  const [modelsError, setModelsError] = useState("");

  const load = async () => {
    const [p, s, w, b] = await Promise.all([
      api.listPresets(),
      api.listSkills(),
      api.listWorkflows(),
      api.listBackends(),
    ]);
    setPresets(p);
    setSkills(s);
    setWorkflows(w);
    setBackends(b);
  };

  useEffect(() => { load(); }, []);

  const select = async (id: string) => {
    const preset = await api.getPreset(id);
    setConfig(preset);
    setModelOptions(preset.llm.model ? [preset.llm.model] : []);
    setModelsError("");
  };

  const save = async () => {
    if (!config.llm.model) {
      alert("请先拉取并选择模型");
      return;
    }
    if (config.llm.provider === "openai_compatible" && !config.llm.base_url?.trim()) {
      alert("OpenAI 兼容接口需要填写 Base URL");
      return;
    }
    if (config.meta.id) {
      await api.updatePreset(config.meta.id, config);
    } else {
      const created = await api.createPreset({ ...config, meta: { ...config.meta, id: crypto.randomUUID().slice(0, 8) } });
      setConfig(created);
    }
    await load();
  };

  const toggleSkill = (id: string) => {
    const ids = config.skill_ids.includes(id)
      ? config.skill_ids.filter((s) => s !== id)
      : [...config.skill_ids, id];
    setConfig({ ...config, skill_ids: ids });
  };

  const toggleWorkflow = (id: string) => {
    const ids = config.allowed_workflow_ids.includes(id)
      ? config.allowed_workflow_ids.filter((w) => w !== id)
      : [...config.allowed_workflow_ids, id];
    setConfig({ ...config, allowed_workflow_ids: ids });
  };

  const onProviderChange = (provider: string) => {
    setConfig({
      ...config,
      llm: {
        ...config.llm,
        provider,
        model: "",
        base_url: provider === "openai_compatible" ? config.llm.base_url || "" : undefined,
      },
    });
    setModelOptions([]);
    setModelsError("");
  };

  const fetchModels = async () => {
    if (!config.llm.api_key?.trim()) {
      setModelsError("请先填写 API Key");
      return;
    }
    if (config.llm.provider === "openai_compatible" && !config.llm.base_url?.trim()) {
      setModelsError("请先填写 Base URL");
      return;
    }
    setFetchingModels(true);
    setModelsError("");
    try {
      const res = await api.fetchLlmModels(
        config.llm.provider,
        config.llm.api_key,
        config.llm.base_url
      );
      setModelOptions(res.models);
      if (res.models.length === 0) {
        setModelsError("未获取到模型");
      } else if (!config.llm.model || !res.models.includes(config.llm.model)) {
        setConfig({ ...config, llm: { ...config.llm, model: res.models[0] } });
      }
    } catch (e) {
      setModelsError(e instanceof Error ? e.message : String(e));
      setModelOptions([]);
    } finally {
      setFetchingModels(false);
    }
  };

  const isOpenAICompatible = config.llm.provider === "openai_compatible";

  return (
    <div className="page split-page">
      <header className="page-header">
        <h1>预设</h1>
        <button className="btn primary" onClick={() => { setConfig(emptyPreset()); setModelOptions([]); setModelsError(""); }}>
          新建预设
        </button>
      </header>

      <div className="split">
        <div className="panel list-panel">
          {presets.map((p) => (
            <button
              key={p.id}
              className={`list-item ${config.meta.id === p.id ? "active" : ""}`}
              onClick={() => select(p.id)}
            >
              <strong>{p.name}</strong>
              <span>{p.description || "无描述"}</span>
            </button>
          ))}
        </div>

        <div className="panel detail-panel preset-form">
          <h2>预设配置</h2>
          <label>
            名称
            <input
              value={config.meta.name}
              onChange={(e) => setConfig({ ...config, meta: { ...config.meta, name: e.target.value } })}
            />
          </label>
          <label>
            描述
            <input
              value={config.meta.description}
              onChange={(e) => setConfig({ ...config, meta: { ...config.meta, description: e.target.value } })}
            />
          </label>

          <fieldset>
            <legend>LLM 配置</legend>
            <div className="form-row">
              <label>
                提供商
                <select value={config.llm.provider} onChange={(e) => onProviderChange(e.target.value)}>
                  {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label>
                API Key
                <input
                  type="password"
                  value={config.llm.api_key || ""}
                  onChange={(e) => setConfig({ ...config, llm: { ...config.llm, api_key: e.target.value } })}
                  placeholder="sk-..."
                />
              </label>
            </div>

            {isOpenAICompatible && (
              <label>
                Base URL
                <input
                  value={config.llm.base_url || ""}
                  onChange={(e) => setConfig({ ...config, llm: { ...config.llm, base_url: e.target.value } })}
                  placeholder="https://api.example.com/v1"
                />
                <span className="hint">OpenAI 兼容接口地址，例如 Ollama: http://127.0.0.1:11434/v1</span>
              </label>
            )}

            <div className="model-fetch-row">
              <button
                className="btn"
                type="button"
                onClick={fetchModels}
                disabled={fetchingModels}
              >
                {fetchingModels ? "拉取中…" : "拉取模型列表"}
              </button>
              <label className="model-select-label">
                模型
                <select
                  value={config.llm.model}
                  onChange={(e) => setConfig({ ...config, llm: { ...config.llm, model: e.target.value } })}
                  disabled={modelOptions.length === 0}
                >
                  {modelOptions.length === 0 ? (
                    <option value="">请先拉取模型</option>
                  ) : (
                    modelOptions.map((m) => (
                      <option key={m} value={m}>{m}</option>
                    ))
                  )}
                </select>
              </label>
            </div>
            {modelsError && <p className="error">{modelsError}</p>}
            {!isOpenAICompatible && (
              <p className="hint">填写 API Key 后点击「拉取模型列表」，从下拉框中选择模型。</p>
            )}
          </fieldset>

          <fieldset>
            <legend>ComfyUI / RunningHub 后端</legend>
            <label>
              生图后端
              <select
                value={config.comfyui_backend_id || ""}
                onChange={(e) =>
                  setConfig({ ...config, comfyui_backend_id: e.target.value || undefined })
                }
              >
                <option value="">默认（本地 127.0.0.1:8188）</option>
                {backends.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.base_url.slice(0, 48)}
                    {b.base_url.length > 48 ? "…" : ""})
                  </option>
                ))}
              </select>
            </label>
            <p className="hint">
              使用 RunningHub 云端请在「后端」页填写 API Key 和 workflow URL，并在此选择该后端。
              换装/编辑类工作流需先在聊天中上传参考图。
            </p>
          </fieldset>

          <fieldset>
            <legend>绑定 Skill</legend>
            {skills.map((s) => (
              <label key={s.id} className="checkbox-label">
                <input type="checkbox" checked={config.skill_ids.includes(s.id)} onChange={() => toggleSkill(s.id)} />
                {s.name}
              </label>
            ))}
          </fieldset>

          <fieldset>
            <legend>允许 LLM 使用的工作流</legend>
            {workflows.map((w) => (
              <label key={w.id} className="checkbox-label">
                <input type="checkbox" checked={config.allowed_workflow_ids.includes(w.id)} onChange={() => toggleWorkflow(w.id)} />
                {w.name}
              </label>
            ))}
          </fieldset>

          <label>
            额外 System Prompt
            <textarea
              value={config.system_prompt_extra}
              onChange={(e) => setConfig({ ...config, system_prompt_extra: e.target.value })}
              rows={4}
            />
          </label>

          <button className="btn primary" onClick={save}>保存预设</button>
        </div>
      </div>
    </div>
  );
}
