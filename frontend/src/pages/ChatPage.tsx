import { useCallback, useEffect, useRef, useState } from "react";
import { api, connectTaskWs, ImageTask, PresetMeta, ChatSessionMeta } from "../api";
import ChatMessageBubble, {
  ChatMessage,
  fromStoredMessages,
  newMessageId,
  toStoredMessages,
} from "../components/ChatMessageBubble";
import ImageLightbox, { taskMediaType } from "../components/ImageLightbox";
import { chooseSaveFolder, getSaveFolder, hasDesktopApi, saveImageToFolder } from "../lib/desktop";

export default function ChatPage() {
  const [sessions, setSessions] = useState<ChatSessionMeta[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [presets, setPresets] = useState<PresetMeta[]>([]);
  const [presetId, setPresetId] = useState<string>("");
  const [tasks, setTasks] = useState<Record<string, ImageTask>>({});
  const [attachedImage, setAttachedImage] = useState<string | null>(null);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [saveFolder, setSaveFolder] = useState<string | null>(null);
  const [autoDuckDecode, setAutoDuckDecode] = useState(false);
  const [lightbox, setLightbox] = useState<{
    rawPath: string;
    displayPath: string;
    taskId?: string;
    mediaType?: string;
  } | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const savingRef = useRef(false);

  const refreshSessions = useCallback(async () => {
    const list = await api.listSessions();
    setSessions(list);
    return list;
  }, []);

  const loadSaveFolder = useCallback(async () => {
    try {
      const settings = await api.getSettings();
      const folder = settings.image_save_dir || (await getSaveFolder());
      setSaveFolder(folder || null);
      setAutoDuckDecode(Boolean(settings.auto_duck_decode));
      if (folder && !hasDesktopApi()) {
        localStorage.setItem("image_save_dir", folder);
      }
    } catch {
      const folder = await getSaveFolder();
      setSaveFolder(folder);
    }
  }, []);

  const persistMessages = useCallback(
    async (sessionId: string, msgs: ChatMessage[], pid?: string) => {
      if (savingRef.current) return;
      savingRef.current = true;
      try {
        await api.updateSession(sessionId, {
          messages: toStoredMessages(msgs),
          preset_id: pid !== undefined ? pid || null : undefined,
        });
        await refreshSessions();
      } finally {
        savingRef.current = false;
      }
    },
    [refreshSessions]
  );

  const loadSession = useCallback(async (sessionId: string) => {
    const session = await api.getSession(sessionId);
    setActiveSessionId(session.id);
    setMessages(fromStoredMessages(session.messages));
    setPresetId(session.preset_id || "");
  }, []);

  useEffect(() => {
    Promise.all([api.listPresets(), refreshSessions(), loadSaveFolder()])
      .then(([p, list]) => {
        setPresets(p);
        if (list.length > 0) {
          loadSession(list[0].id);
        }
      })
      .catch(console.error)
      .finally(() => setLoadingSessions(false));
  }, [loadSession, refreshSessions, loadSaveFolder]);

  useEffect(() => {
    const ws = connectTaskWs(
      (task) => setTasks((prev) => ({ ...prev, [task.id]: task })),
      (snapshot) => {
        const map: Record<string, ImageTask> = {};
        snapshot.forEach((t) => (map[t.id] = t));
        setTasks(map);
      }
    );
    return () => ws.close();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, tasks]);

  const newChat = async () => {
    const session = await api.createSession({ preset_id: presetId || undefined });
    await refreshSessions();
    setActiveSessionId(session.id);
    setMessages([]);
    setInput("");
    setAttachedImage(null);
  };

  const deleteChat = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("确定删除这条对话记录？")) return;
    await api.deleteSession(sessionId);
    const list = await refreshSessions();
    if (activeSessionId === sessionId) {
      if (list.length > 0) {
        await loadSession(list[0].id);
      } else {
        const s = await api.createSession({});
        await refreshSessions();
        setActiveSessionId(s.id);
        setMessages([]);
      }
    }
  };

  const selectSession = async (sessionId: string) => {
    if (sessionId === activeSessionId) return;
    await loadSession(sessionId);
  };

  const editMessage = async (id: string, content: string) => {
    const next = messages.map((m) => (m.id === id ? { ...m, content } : m));
    setMessages(next);
    if (activeSessionId) {
      await persistMessages(activeSessionId, next, presetId);
    }
  };

  const deleteMessage = async (id: string) => {
    const next = messages.filter((m) => m.id !== id);
    setMessages(next);
    if (activeSessionId) {
      await persistMessages(activeSessionId, next, presetId);
    }
  };

  const send = async () => {
    if (!input.trim() || loading) return;

    let sessionId = activeSessionId;
    if (!sessionId) {
      const session = await api.createSession({ preset_id: presetId || undefined });
      sessionId = session.id;
      setActiveSessionId(sessionId);
      await refreshSessions();
    }

    let content = input.trim();
    if (attachedImage) {
      content += `\n[参考图: ${attachedImage}]`;
    }
    const userMsg: ChatMessage = { id: newMessageId(), role: "user", content };
    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    setInput("");
    setAttachedImage(null);
    setLoading(true);

    try {
      const history = nextMessages.map((m) => ({ role: m.role, content: m.content }));
      const result = await api.chat(history, presetId || undefined);
      const assistantMsg: ChatMessage = {
        id: newMessageId(),
        role: "assistant",
        content: result.content || "（已提交生图任务）",
        taskIds: result.image_task_ids?.length ? result.image_task_ids : undefined,
      };
      const finalMessages = [...nextMessages, assistantMsg];
      setMessages(finalMessages);
      await persistMessages(sessionId, finalMessages, presetId);
    } catch (e) {
      const errMsg: ChatMessage = {
        id: newMessageId(),
        role: "assistant",
        content: `错误: ${e instanceof Error ? e.message : String(e)}`,
      };
      const finalMessages = [...nextMessages, errMsg];
      setMessages(finalMessages);
      await persistMessages(sessionId, finalMessages, presetId);
    } finally {
      setLoading(false);
    }
  };

  const onUpload = async (file: File) => {
    const res = await api.uploadFile(file);
    setAttachedImage(res.path);
  };

  const onPresetChange = async (value: string) => {
    setPresetId(value);
    if (activeSessionId) {
      await api.updateSession(activeSessionId, { preset_id: value || null });
      await refreshSessions();
    }
  };

  const onAutoDuckDecodeChange = async (checked: boolean) => {
    setAutoDuckDecode(checked);
    await api.updateSettings({ auto_duck_decode: checked });
  };

  const openLightbox = (rawPath: string, taskId?: string, displayPath?: string) => {
    const path = displayPath || rawPath;
    setLightbox({
      rawPath,
      displayPath: path,
      taskId,
      mediaType: taskMediaType(path),
    });
  };

  const handleDuckDecode = async (
    rawPath: string,
    taskId?: string
  ): Promise<{ ok: boolean; message: string; decodedPath?: string; mediaType?: string }> => {
    try {
      const res = await api.duckDecode(rawPath, taskId);
      if (taskId) {
        setTasks((prev) => {
          const task = prev[taskId];
          if (!task) return prev;
          return {
            ...prev,
            [taskId]: {
              ...task,
              decoded_images: { ...(task.decoded_images || {}), [rawPath]: res.decoded_path },
            },
          };
        });
      }
      return {
        ok: true,
        message: res.media_type === "video" ? "视频解码成功" : "黄鸭解码成功",
        decodedPath: res.decoded_path,
        mediaType: res.media_type,
      };
    } catch (e) {
      return { ok: false, message: e instanceof Error ? e.message : String(e) };
    }
  };

  const handleChooseFolder = async () => {
    let folder = await chooseSaveFolder();
    if (!folder && !hasDesktopApi()) {
      const manual = prompt("请输入保存文件夹完整路径", saveFolder || "");
      if (manual?.trim()) {
        folder = manual.trim();
        await api.updateSettings({ image_save_dir: folder });
        localStorage.setItem("image_save_dir", folder);
      }
    }
    if (folder) {
      setSaveFolder(folder);
      if (hasDesktopApi()) {
        await loadSaveFolder();
      }
    }
  };

  const handleSaveImage = async (relativePath: string): Promise<{ ok: boolean; message: string }> => {
    let folder = saveFolder;
    if (!folder) {
      folder = await chooseSaveFolder();
      if (!folder && !hasDesktopApi()) {
        const manual = prompt("请输入保存文件夹完整路径", "");
        if (manual?.trim()) {
          folder = manual.trim();
          await api.updateSettings({ image_save_dir: folder });
          localStorage.setItem("image_save_dir", folder);
        }
      }
      if (folder) setSaveFolder(folder);
    }
    if (!folder) {
      return { ok: false, message: "请先选择保存文件夹" };
    }
    const result = await saveImageToFolder(relativePath, folder);
    if (result.saved_path) {
      return { ok: true, message: `已保存到：${result.saved_path}` };
    }
    return { ok: false, message: result.error || "保存失败" };
  };

  return (
    <div className="chat-layout">
      <aside className="chat-sessions-panel">
        <button className="btn primary new-chat-btn" onClick={newChat}>+ 新对话</button>
        <div className="session-list">
          {loadingSessions && <div className="empty-state small">加载中…</div>}
          {!loadingSessions && sessions.length === 0 && (
            <div className="empty-state small">暂无对话，点击上方开始</div>
          )}
          {sessions.map((s) => (
            <div
              key={s.id}
              className={`session-item ${activeSessionId === s.id ? "active" : ""}`}
              onClick={() => selectSession(s.id)}
            >
              <div className="session-title">{s.title}</div>
              <div className="session-meta">
                <span>{new Date(s.updated_at).toLocaleString()}</span>
                <button className="session-delete" onClick={(e) => deleteChat(s.id, e)} title="删除">×</button>
              </div>
            </div>
          ))}
        </div>
      </aside>

      <div className="chat-page">
        <header className="page-header">
          <h1>聊天</h1>
          <div className="chat-header-actions">
            <label className="checkbox-label duck-decode-toggle">
              <input
                type="checkbox"
                checked={autoDuckDecode}
                onChange={(e) => onAutoDuckDecodeChange(e.target.checked)}
              />
              自动黄鸭解码
            </label>
            <select value={presetId} onChange={(e) => onPresetChange(e.target.value)}>
              <option value="">无预设</option>
              {presets.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <button type="button" className="btn" onClick={handleChooseFolder} title="图片保存位置">
              📁 {saveFolder ? "保存目录" : "设置保存目录"}
            </button>
          </div>
        </header>

        <div className="chat-messages">
          {messages.length === 0 && (
            <div className="empty-state">
              <p>开始对话。你可以用自然语言描述想要的图片，LLM 会调用已配置的工作流。</p>
              <p className="hint">对话记录会自动保存。消息文字可选中复制，可编辑或删除以同步上下文。</p>
            </div>
          )}
          {messages.map((msg) => (
            <ChatMessageBubble
              key={msg.id}
              message={msg}
              tasks={tasks}
              onEdit={editMessage}
              onDelete={deleteMessage}
              onImageClick={openLightbox}
            />
          ))}
          {loading && (
            <div className="bubble assistant">
              <div className="bubble-content typing selectable">思考中…</div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <div className="chat-input-area">
          {attachedImage && (
            <div className="attachment">
              已附加参考图: {attachedImage}
              <button onClick={() => setAttachedImage(null)}>×</button>
            </div>
          )}
          <div className="input-row">
            <button className="btn-icon" onClick={() => fileRef.current?.click()} title="上传参考图">📎</button>
            <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])} />
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), send())}
              placeholder="输入消息…（Enter 发送，Shift+Enter 换行）"
              rows={2}
            />
            <button className="btn primary" onClick={send} disabled={loading}>发送</button>
          </div>
        </div>
      </div>

      {lightbox && (
        <ImageLightbox
          src={api.fileUrl(lightbox.displayPath)}
          relativePath={lightbox.displayPath}
          rawPath={lightbox.rawPath}
          taskId={lightbox.taskId}
          mediaType={lightbox.mediaType}
          saveFolder={saveFolder}
          onClose={() => setLightbox(null)}
          onChooseFolder={handleChooseFolder}
          onSave={handleSaveImage}
          onDecode={handleDuckDecode}
          onDecoded={(decodedPath, mediaType) =>
            setLightbox((prev) =>
              prev ? { ...prev, displayPath: decodedPath, mediaType } : prev
            )
          }
        />
      )}
    </div>
  );
}
