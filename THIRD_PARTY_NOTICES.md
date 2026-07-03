# 第三方声明

Chat & Image 使用或参考了以下开源项目与服务接口。各组件受其各自许可证约束。

## 主要依赖（Python）

| 组件 | 用途 | 许可证 |
|------|------|--------|
| [FastAPI](https://github.com/tiangolo/fastapi) | HTTP API 框架 | MIT |
| [LiteLLM](https://github.com/BerriAI/litellm) | 多厂商 LLM 统一接口 | MIT |
| [Uvicorn](https://github.com/encode/uvicorn) | ASGI 服务器 | BSD-3-Clause |
| [httpx](https://github.com/encode/httpx) | HTTP 客户端 | BSD-3-Clause |
| [Pydantic](https://github.com/pydantic/pydantic) | 数据校验 | MIT |
| [NumPy](https://numpy.org/) | 图像数组处理（黄鸭解码） | BSD-3-Clause |
| [Pillow](https://python-pillow.org/) | 图像读写 | HPND |
| [pywebview](https://github.com/r0x0r/pywebview) | 桌面 WebView 窗口 | BSD-3-Clause |
| [PyInstaller](https://pyinstaller.org/) | 打包 .exe | GPL-2.0（含例外条款） |

## 主要依赖（前端）

| 组件 | 用途 | 许可证 |
|------|------|--------|
| [React](https://react.dev/) | UI 框架 | MIT |
| [Vite](https://vitejs.dev/) | 构建工具 | MIT |
| [TypeScript](https://www.typescriptlang.org/) | 类型系统 | Apache-2.0 |

## 算法参考

- **黄鸭图解码**（`backend/app/services/duck_decode.py`）：实现参考了 SuperSecureMediaProtection / SS_tools 相关开源算法思路，用于解码 DuckHide 加密媒体。

## 外部服务（非本项目托管）

用户使用本软件时可自行配置并连接：

- OpenAI、Anthropic、DeepSeek、Google Gemini 等 LLM 服务
- 本地或自建的 [ComfyUI](https://github.com/comfyanonymous/ComfyUI) 实例
- [RunningHub](https://www.runninghub.ai/) 等 ComfyUI 云端平台

使用这些服务须遵守各平台的服务条款与 API 使用政策。

## 商标

ComfyUI、RunningHub、OpenAI、DeepSeek 等名称属于各自所有者。本项目与上述公司无官方关联。
