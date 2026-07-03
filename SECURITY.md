# 安全说明

## 数据存储

Chat & Image 是**本地桌面应用**：

- LLM / ComfyUI / RunningHub 的 API Key 保存在用户本机 `%APPDATA%\ChatAndImage\`
- 对话、工作流、上传图片同样存储在本地
- 应用会直接连接你配置的第三方 API（OpenAI、DeepSeek、ComfyUI 实例等）

请妥善保管本机数据目录，不要在 Issue、PR 或截图中泄露 API Key。

## 报告安全问题

如果你发现可被利用的安全漏洞（例如路径遍历、远程代码执行等），请**不要**公开 Issue。

建议通过 GitHub 私信仓库维护者，或在 Security Advisories 中私下报告（若仓库已启用）。

报告时请尽量包含：

- 影响版本
- 复现步骤
- 影响范围
- 可能的修复建议（如有）

我们会在合理时间内确认并修复。
