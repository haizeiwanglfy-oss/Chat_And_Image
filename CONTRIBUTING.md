# 贡献指南

感谢你对 Chat & Image 的关注！

## 开发环境

1. Fork 本仓库并 clone 到本地
2. 安装 Python 3.10+ 与 Node.js 18+
3. 后端依赖：

   ```bat
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt -r requirements-desktop.txt
   ```

4. 前端依赖：

   ```bat
   cd frontend
   npm install
   ```

5. 启动开发：

   ```bat
   scripts\run-desktop.bat
   ```

   或前后端分离（见 README）。

## 提交 Pull Request

1. 从 `main` 创建功能分支，命名如 `feat/xxx`、`fix/xxx`
2. 保持改动聚焦，遵循现有代码风格
3. 确保前端能 `npm run build`，后端无明显 import 错误
4. **不要**提交 API Key、`.env`、`app.db`、个人对话或上传文件
5. 在 PR 描述中说明改动动机与测试方式

## 报告 Bug

请在 Issue 中提供：

- Windows 版本
- 复现步骤
- 期望行为 vs 实际行为
- 相关日志（`%APPDATA%\ChatAndImage\app.log`，注意脱敏）

## 功能建议

欢迎用 Issue 描述使用场景与期望行为，便于讨论是否纳入主线。
