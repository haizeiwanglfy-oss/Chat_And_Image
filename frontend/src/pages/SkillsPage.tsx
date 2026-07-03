import { useEffect, useState } from "react";
import { api, SkillConfig, SkillMeta } from "../api";

export default function SkillsPage() {
  const [skills, setSkills] = useState<SkillMeta[]>([]);
  const [selected, setSelected] = useState<SkillConfig | null>(null);
  const [editName, setEditName] = useState("");
  const [editContent, setEditContent] = useState("");

  const load = () => api.listSkills().then(setSkills).catch(console.error);
  useEffect(() => { load(); }, []);

  const select = async (id: string) => {
    const skill = await api.getSkill(id);
    setSelected(skill);
    setEditName(skill.meta.name);
    setEditContent(skill.content);
  };

  const onUpload = async (file: File) => {
    await api.uploadSkill(file);
    await load();
  };

  const createNew = async () => {
    const skill = await api.createSkill("新 Skill", "# 新 Skill\n\n在此编写 LLM 行为指令…");
    await load();
    await select(skill.meta.id);
  };

  const save = async () => {
    if (!selected) return;
    await fetch(`/api/skills/${selected.meta.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: editName, content: editContent, description: selected.meta.description }),
    });
    await load();
  };

  return (
    <div className="page split-page">
      <header className="page-header">
        <h1>Skill</h1>
        <div className="header-actions">
          <button className="btn" onClick={createNew}>新建</button>
          <label className="btn primary file-btn">
            上传 .md
            <input type="file" accept=".md,.txt" hidden onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])} />
          </label>
        </div>
      </header>

      <div className="split">
        <div className="panel list-panel">
          {skills.map((s) => (
            <button
              key={s.id}
              className={`list-item ${selected?.meta.id === s.id ? "active" : ""}`}
              onClick={() => select(s.id)}
            >
              <strong>{s.name}</strong>
              <span>{s.description || "无描述"}</span>
            </button>
          ))}
          {skills.length === 0 && <div className="empty-state">上传或创建 Skill 来指导 LLM 行为</div>}
        </div>

        {selected && (
          <div className="panel detail-panel">
            <input className="title-input" value={editName} onChange={(e) => setEditName(e.target.value)} />
            <textarea
              className="skill-editor"
              value={editContent}
              onChange={(e) => setEditContent(e.target.value)}
              rows={20}
            />
            <p className="hint">Skill 内容会注入 system prompt，用于规范 prompt 写法、工具调用策略等。</p>
            <button className="btn primary" onClick={save}>保存</button>
          </div>
        )}
      </div>
    </div>
  );
}
