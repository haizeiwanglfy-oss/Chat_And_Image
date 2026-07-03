import { NavLink, Route, Routes } from "react-router-dom";
import ThemePicker from "./components/ThemePicker";
import ChatPage from "./pages/ChatPage";
import WorkflowsPage from "./pages/WorkflowsPage";
import SkillsPage from "./pages/SkillsPage";
import PresetsPage from "./pages/PresetsPage";
import BackendsPage from "./pages/BackendsPage";
import TasksPage from "./pages/TasksPage";

export default function App() {
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon">◈</span>
          <span>Chat & Image</span>
        </div>
        <nav>
          <NavLink to="/" end>聊天</NavLink>
          <NavLink to="/tasks">生图任务</NavLink>
          <NavLink to="/workflows">工作流</NavLink>
          <NavLink to="/skills">Skill</NavLink>
          <NavLink to="/presets">预设</NavLink>
          <NavLink to="/backends">ComfyUI</NavLink>
        </nav>
        <div className="sidebar-footer">
          <ThemePicker />
        </div>
      </aside>      <main className="main">
        <Routes>
          <Route path="/" element={<ChatPage />} />
          <Route path="/tasks" element={<TasksPage />} />
          <Route path="/workflows" element={<WorkflowsPage />} />
          <Route path="/skills" element={<SkillsPage />} />
          <Route path="/presets" element={<PresetsPage />} />
          <Route path="/backends" element={<BackendsPage />} />
        </Routes>
      </main>
    </div>
  );
}
