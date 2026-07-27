# 📝 AI 写稿助手

> 输入方向 → 输入选题 → AI 按需输出短视频台本 · 支持知识库自动学习

基于 **Streamlit** + **DeepSeek API** 的短视频台本生成工具。专为短视频创作者、新媒体运营、赛事投稿等场景设计。

---

## ✨ 功能

- **智能写稿** — 给定方向描述和选题，AI 自动输出完整台本
- **多种预设** — 潮叔靓姨大赛 / 潮流老人故事 / 官方科普 / 新闻活动稿
- **知识库参考** — 可选知识库作为写作背景，AI 输出更精准
- **风格收敛** — 🎓 修改后点「学习」，系统自动提取你的改稿偏好，越写越顺手
- **导出 Word** — 一键导出 `.docx` 格式

## 🚀 快速开始

### 方式一：Python 直接运行

```bash
# 1. 克隆仓库
git clone https://github.com/YOUR_USERNAME/script-assistant.git
cd script-assistant

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动
streamlit run app.py --server.port=8501
```

浏览器打开 `http://localhost:8501`，在侧边栏输入你的 DeepSeek API Key 即可。

### 方式二：exe 绿色版（无需 Python）

从 Releases 下载最新版 `AI-xie-gao-v*.zip`，解压双击即可运行。

## 📂 项目结构

```
script-assistant/
├── app.py              # 主程序
├── requirements.txt    # Python 依赖
├── start.bat           # Windows 启动脚本
├── config.json         # 本地配置（API Key 等，已 gitignore）
└── knowledge/          # 知识库目录
    ├── 潮叔靓姨大赛/     # 大赛参赛指南
    ├── 潮流老人通用/     # 风格指南
    └── 科普健康类/       # 科普模板
```

## 📚 知识库自动学习

每次你修改 AI 生成的台本后：

1. 点击 **「🎓 学习本次修改」** 或 **导出 Word**
2. 系统自动对比原稿和终稿，提取你的修改偏好
3. 下次生成时，AI 会自动参考你的历史偏好
4. **越用越贴合你的风格**

学习数据保存在 `knowledge/<知识库>/_style-tips.md` 和 `_cases/` 目录（已 gitignore，不影响协作）。

## 🛠 技术栈

- [Streamlit](https://streamlit.io/) — Web UI 框架
- [OpenAI Python SDK](https://pypi.org/project/openai/) — DeepSeek API 调用
- [python-docx](https://python-docx.readthedocs.io/) — Word 导出

## 📄 许可证

MIT
