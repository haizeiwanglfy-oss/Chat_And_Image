# Chat & Image

多 LLM 聊天 + ComfyUI 生图一体化 **Windows 桌面应用**。支持本地 ComfyUI、RunningHub 云端，以及内置黄鸭图解码。

> 仓库：[Chat_And_Image](https://github.com/haizeiwanglfy-oss/Chat_And_Image) · 许可证：[MIT](LICENSE)

## 功能

- **多厂商 LLM 聊天**：OpenAI、Anthropic、DeepSeek、Gemini 等（via LiteLLM）
- **ComfyUI 生图**：本地与云端后端，异步任务队列，聊天与生图并行
- **RunningHub 支持**：填写 OpenAPI 工作流 URL + API Key 即可使用云端 ComfyUI
- **Agent 模式**：自然语言驱动 ComfyUI 工作流
- **工作流 + LLM 参数白名单**：仅用户允许的参数可被 LLM 修改
- **Skill / Preset**：上传行为指令与场景配置
- **对话历史**：自动保存，支持新建 / 继续 / 编辑 / 删除
- **黄鸭解码**：内置 SuperSecureMediaProtection 解码，支持自动解码与手动解码
- **图片导出**：大图预览、保存到自定义文件夹

## 隐私说明

API Key、对话记录、工作流与上传文件均保存在**本机** `%APPDATA%\ChatAndImage\`，不会上传到本项目的服务器（本项目无自建后端服务）。

## 系统要求

- Windows 10 / 11
- [WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)（Win11 通常已内置）
- 从源码构建时需：Python 3.10+、Node.js 18+

## 使用方式

### 方式一：下载 Release 中的 .exe（推荐给普通用户）

1. 在 GitHub [Releases](https://github.com/haizeiwanglfy-oss/Chat_And_Image/releases) 下载 `ChatAndImage.exe`
2. 双击运行

用户数据目录：`%APPDATA%\ChatAndImage\`

### 方式二：自行构建 .exe

```bat
git clone https://github.com/haizeiwanglfy-oss/Chat_And_Image.git
cd chat-and-image
scripts\build-exe.bat
```

构建完成后运行 `backend\dist\ChatAndImage.exe`。

### 方式三：开发模式桌面预览

```bat
scripts\run-desktop.bat
```

### 方式四：前后端分离开发

```bat
# 终端 1 - 后端
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-desktop.txt
uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload

# 终端 2 - 前端
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173

## 首次配置

1. **ComfyUI 后端** → 添加本地地址（如 `http://127.0.0.1:8188`）或 RunningHub URL + API Key
2. **工作流** → 导入 ComfyUI API JSON，勾选 LLM 可改参数
3. **Skill** → 上传 prompt 规范（可选）
4. **预设** → 配置 LLM API Key，绑定 Skill 和工作流
5. **聊天** → 选择预设后开始对话

## 项目结构

```
Chat_And_Image/
├── backend/              # FastAPI 后端 + 桌面入口
│   ├── run_desktop.py    # 桌面应用入口
│   ├── ChatAndImage.spec # PyInstaller 配置
│   └── app/
├── frontend/             # React + TypeScript + Vite
├── data/                 # 开发环境种子数据（构建时复制到 seed_data）
├── scripts/
│   ├── build-exe.bat     # 构建 .exe
│   └── run-desktop.bat   # 开发模式桌面启动
├── LICENSE
└── README.md
```

## 故障排查

| 现象 | 处理 |
|------|------|
| 空白页 + `{"detail":"Not Found"}` | 重新运行 `scripts\build-exe.bat`；关闭占用 8765 端口的进程 |
| 启动失败弹窗 | 查看 `%APPDATA%\ChatAndImage\app.log` |
| 端口冲突 | 应用会自动尝试 8766、8767 等端口 |

## 技术栈

- 后端：FastAPI、LiteLLM、SQLite、aiohttp
- 前端：React、TypeScript、Vite
- 桌面：pywebview + PyInstaller

## 参与贡献

欢迎提交 Issue 与 Pull Request，请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 第三方组件

本项目依赖并/或参考了多个开源项目，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 许可证

本项目采用 [MIT License](LICENSE) 开源。
