import { useEffect, useState } from "react";
import { api, LLMEditableParam, ParsedInput, WorkflowConfig, WorkflowMeta } from "../api";

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<WorkflowMeta[]>([]);
  const [selected, setSelected] = useState<WorkflowConfig | null>(null);
  const [parsed, setParsed] = useState<ParsedInput[]>([]);
  const [editable, setEditable] = useState<LLMEditableParam[]>([]);
  const [toolSchema, setToolSchema] = useState<string>("");
  const [saving, setSaving] = useState(false);

  const load = () => api.listWorkflows().then(setWorkflows).catch(console.error);

  useEffect(() => { load(); }, []);

  const select = async (id: string) => {
    const wf = await api.getWorkflow(id);
    const inputs = await api.parseInputs(id);
    const schema = await api.getToolSchema(id);
    setSelected(wf);
    setParsed(inputs);
    setEditable(wf.llm_editable_params.length ? wf.llm_editable_params : []);
    setToolSchema(JSON.stringify(schema, null, 2));
  };

  const onImport = async (file: File) => {
    const wf = await api.importWorkflowFile(file);
    await load();
    await select(wf.meta.id);
  };

  const toggleInput = (inp: ParsedInput) => {
    const key = `${inp.node_id}_${inp.field}`;
    const exists = editable.find((e) => e.key === key);
    if (exists) {
      setEditable(editable.filter((e) => e.key !== key));
    } else {
      setEditable([
        ...editable,
        {
          key,
          label: `${inp.node_type}.${inp.field}`,
          node_id: inp.node_id,
          field: `inputs.${inp.field}`,
          type: inp.value_type === "image" ? "image" : inp.value_type === "number" ? "number" : "string",
          required: inp.field === "text",
          description: "",
          llm_hint: "",
          enum_values: [],
        },
      ]);
    }
  };

  const save = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await api.updateLlmParams(selected.meta.id, editable, selected.locked_defaults);
      setSelected(updated);
      const schema = await api.getToolSchema(selected.meta.id);
      setToolSchema(JSON.stringify(schema, null, 2));
    } finally {
      setSaving(false);
    }
  };

  const isChecked = (inp: ParsedInput) =>
    editable.some((e) => e.node_id === inp.node_id && e.field === `inputs.${inp.field}`);

  return (
    <div className="page split-page">
      <header className="page-header">
        <h1>工作流</h1>
        <label className="btn primary file-btn">
          导入 API JSON
          <input type="file" accept=".json" hidden onChange={(e) => e.target.files?.[0] && onImport(e.target.files[0])} />
        </label>
      </header>

      <div className="split">
        <div className="panel list-panel">
          {workflows.map((w) => (
            <button
              key={w.id}
              className={`list-item ${selected?.meta.id === w.id ? "active" : ""}`}
              onClick={() => select(w.id)}
            >
              <strong>{w.name}</strong>
              <span className="mono">{w.id}</span>
            </button>
          ))}
          {workflows.length === 0 && <div className="empty-state">尚未导入工作流</div>}
        </div>

        {selected && (
          <div className="panel detail-panel">
            <h2>{selected.meta.name}</h2>
            <p className="subtitle">勾选 LLM 可修改的参数，其余节点保持锁定</p>

            <div className="input-table-wrap">
              <table className="input-table">
                <thead>
                  <tr>
                    <th>LLM</th>
                    <th>节点</th>
                    <th>类型</th>
                    <th>字段</th>
                    <th>当前值</th>
                  </tr>
                </thead>
                <tbody>
                  {parsed.map((inp, i) => (
                    <tr key={i} className={isChecked(inp) ? "checked" : ""}>
                      <td>
                        <input type="checkbox" checked={isChecked(inp)} onChange={() => toggleInput(inp)} />
                      </td>
                      <td className="mono">{inp.node_id}</td>
                      <td>{inp.node_type}</td>
                      <td>{inp.field}</td>
                      <td className="truncate">{String(inp.value).slice(0, 60)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {editable.length > 0 && (
              <div className="editable-config">
                <h3>已选参数配置</h3>
                {editable.map((p, i) => (
                  <div key={p.key} className="param-row">
                    <input
                      value={p.label}
                      onChange={(e) => {
                        const next = [...editable];
                        next[i] = { ...p, label: e.target.value };
                        setEditable(next);
                      }}
                      placeholder="显示名称"
                    />
                    <input
                      value={p.key}
                      onChange={(e) => {
                        const next = [...editable];
                        next[i] = { ...p, key: e.target.value };
                        setEditable(next);
                      }}
                      placeholder="key"
                    />
                    <input
                      value={p.llm_hint}
                      onChange={(e) => {
                        const next = [...editable];
                        next[i] = { ...p, llm_hint: e.target.value };
                        setEditable(next);
                      }}
                      placeholder="LLM 提示"
                    />
                    <label>
                      <input
                        type="checkbox"
                        checked={p.required}
                        onChange={(e) => {
                          const next = [...editable];
                          next[i] = { ...p, required: e.target.checked };
                          setEditable(next);
                        }}
                      />
                      必填
                    </label>
                  </div>
                ))}
              </div>
            )}

            <button className="btn primary" onClick={save} disabled={saving}>
              {saving ? "保存中…" : "保存 LLM 参数白名单"}
            </button>

            {toolSchema && (
              <div className="schema-preview">
                <h3>LLM Tool Schema 预览</h3>
                <pre>{toolSchema}</pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
