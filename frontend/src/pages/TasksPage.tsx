import { useEffect, useState } from "react";
import { api, connectTaskWs, ImageTask } from "../api";

export default function TasksPage() {
  const [tasks, setTasks] = useState<ImageTask[]>([]);

  useEffect(() => {
    api.listTasks().then(setTasks).catch(console.error);
    const ws = connectTaskWs(
      (task) => setTasks((prev) => {
        const idx = prev.findIndex((t) => t.id === task.id);
        if (idx >= 0) {
          const next = [...prev];
          next[idx] = task;
          return next;
        }
        return [task, ...prev];
      })
    );
    return () => ws.close();
  }, []);

  return (
    <div className="page">
      <header className="page-header">
        <h1>生图任务</h1>
        <p className="subtitle">聊天与生图并行执行，任务在后台队列中处理</p>
      </header>
      <div className="task-grid">
        {tasks.length === 0 && <div className="empty-state">暂无任务</div>}
        {tasks.map((task) => (
          <div key={task.id} className="card task-card">
            <div className="card-header">
              <span className="mono">{task.id}</span>
              <span className={`badge ${task.status}`}>{task.status}</span>
            </div>
            <div className="card-body">
              <p>工作流: {task.workflow_id}</p>
              <p>来源: {task.source || "manual"}</p>
              <pre>{JSON.stringify(task.params, null, 2)}</pre>
              {task.error && <p className="error">{task.error}</p>}
              <div className="output-grid">
                {task.output_images?.map((img) => (
                  <img key={img} src={api.fileUrl(img)} alt="output" />
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
