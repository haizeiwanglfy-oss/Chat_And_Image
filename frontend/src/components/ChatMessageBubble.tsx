import { useEffect, useRef, useState } from "react";
import { api, ImageTask } from "../api";
import { taskDisplayPath, taskMediaType } from "./ImageLightbox";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  taskIds?: string[];
}

interface ChatMessageBubbleProps {
  message: ChatMessage;
  tasks: Record<string, ImageTask>;
  onEdit: (id: string, content: string) => void;
  onDelete: (id: string) => void;
  onImageClick: (rawPath: string, taskId?: string, displayPath?: string) => void;
}

export default function ChatMessageBubble({
  message,
  tasks,
  onEdit,
  onDelete,
  onImageClick,
}: ChatMessageBubbleProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(message.content);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (editing) {
      setDraft(message.content);
      textareaRef.current?.focus();
    }
  }, [editing, message.content]);

  const saveEdit = () => {
    const trimmed = draft.trim();
    if (!trimmed) return;
    onEdit(message.id, trimmed);
    setEditing(false);
  };

  const cancelEdit = () => {
    setDraft(message.content);
    setEditing(false);
  };

  const handleDelete = () => {
    if (!confirm("确定删除这条消息？删除后上下文也会同步更新。")) return;
    onDelete(message.id);
  };

  return (
    <div className={`bubble ${message.role}`}>
      <div className="bubble-toolbar">
        {!editing && (
          <>
            <button type="button" className="bubble-action" onClick={() => setEditing(true)} title="编辑">
              编辑
            </button>
            <button type="button" className="bubble-action danger" onClick={handleDelete} title="删除">
              删除
            </button>
          </>
        )}
      </div>

      {editing ? (
        <div className="bubble-edit">
          <textarea
            ref={textareaRef}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            rows={Math.min(12, Math.max(3, draft.split("\n").length + 1))}
          />
          <div className="bubble-edit-actions">
            <button type="button" className="btn primary" onClick={saveEdit}>
              保存
            </button>
            <button type="button" className="btn" onClick={cancelEdit}>
              取消
            </button>
          </div>
        </div>
      ) : (
        <div className="bubble-content selectable">{message.content}</div>
      )}

      {message.taskIds?.map((tid) => {
        const task = tasks[tid];
        return (
          <div key={tid} className="task-inline">
            <span className={`status ${task?.status || "queued"}`}>
              任务 {tid}: {task?.status || "queued"}
            </span>
            {task?.output_images?.map((img) => {
              const display = task ? taskDisplayPath(task, img) : img;
              const isVideo = taskMediaType(display) === "video";
              return (
                <button
                  key={img}
                  type="button"
                  className="output-thumb-btn"
                  onClick={() => onImageClick(img, task?.id, display)}
                  title="点击查看大图"
                >
                  {isVideo ? (
                    <video src={api.fileUrl(display)} className="output-thumb" muted playsInline />
                  ) : (
                    <img src={api.fileUrl(display)} alt="output" className="output-thumb" draggable={false} />
                  )}
                </button>
              );
            })}
            {task?.error && <span className="error">{task.error}</span>}
          </div>
        );
      })}
    </div>
  );
}

export function newMessageId(): string {
  return crypto.randomUUID().slice(0, 12);
}

export function toStoredMessages(messages: ChatMessage[]) {
  return messages.map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content,
    task_ids: m.taskIds || [],
  }));
}

export function fromStoredMessages(
  raw: { id?: string; role: string; content: string; task_ids?: string[] }[]
): ChatMessage[] {
  return raw
    .filter((m) => m.role === "user" || m.role === "assistant")
    .map((m) => ({
      id: m.id || newMessageId(),
      role: m.role as "user" | "assistant",
      content: m.content,
      taskIds: m.task_ids?.length ? m.task_ids : undefined,
    }));
}
