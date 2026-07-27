"""
📝 AI 写稿助手
给定方向 → 给定题目 → AI 按需输出
"""

import streamlit as st
import os
from openai import OpenAI
from pathlib import Path
import json
from datetime import datetime
import re

# ── 页面配置 ──────────────────────────────────────────────
st.set_page_config(
    page_title="AI 写稿助手",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 常量 ──────────────────────────────────────────────────
APP_DIR = Path(__file__).parent
KNOWLEDGE_ROOT = APP_DIR / "knowledge"
CONFIG_PATH = APP_DIR / "config.json"
DEFAULT_DIRECTION = (
    "这是投给「潮叔靓姨·老有意思」大赛的青春视角单元短片，"
    "需要活泼正能量，展现银发族的多彩生活，"
    "输出纯文字分段格式：每个镜头用【镜头 N】分隔，包含画面描述+旁白+字幕+时长，"
    "最后附采访大纲和拍摄大纲，"
    "不要用表格，不要用加粗标记，时长约1-2分钟"
)
DEFAULT_TOPIC = ""
DEFAULT_PLACEHOLDER = (
    "例：明天下午去越秀公园拍70岁跳街舞的王阿姨，她退休前是老师，跳舞5年了"
)


# ── 配置读写 ──────────────────────────────────────────────
def load_config() -> dict:
    """从 config.json 读取本地配置"""
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_config(data: dict):
    """保存配置到 config.json"""
    existing = load_config()
    existing.update(data)
    CONFIG_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


# ── 初始化 session_state ─────────────────────────────────
saved_config = load_config()
saved_key = saved_config.get("api_key", "")

if "generated" not in st.session_state:
    st.session_state.generated = None
if "direction" not in st.session_state:
    st.session_state.direction = DEFAULT_DIRECTION
if "topic" not in st.session_state:
    st.session_state.topic = ""
if "api_key" not in st.session_state:
    st.session_state.api_key = saved_key or os.getenv("DEEPSEEK_API_KEY", "")
if "save_key" not in st.session_state:
    st.session_state.save_key = bool(saved_key)
if "_placeholder" not in st.session_state:
    st.session_state._placeholder = DEFAULT_PLACEHOLDER
if "_preset_version" not in st.session_state:
    st.session_state._preset_version = 0
if "_output_version" not in st.session_state:
    st.session_state._output_version = 0
if "_generation_done" not in st.session_state:
    st.session_state._generation_done = False


# ── 辅助函数 ──────────────────────────────────────────────

def list_knowledge_bases() -> list:
    """扫描 knowledge 目录，返回所有子目录名"""
    if not KNOWLEDGE_ROOT.exists():
        return []
    return sorted([
        d.name for d in KNOWLEDGE_ROOT.iterdir()
        if d.is_dir() and not d.name.startswith("_")
    ])


def load_knowledge(base_name: str) -> str:
    """读取指定知识库下的所有 .md 文件（含自动学习的风格偏好和案例）"""
    base_path = KNOWLEDGE_ROOT / base_name
    if not base_path.exists():
        return ""
    parts = []
    # 原始知识文件（跳过 _ 开头的自动生成文件）
    for f in sorted(base_path.glob("*.md")):
        if f.stem.startswith("_"):
            continue
        content = f.read_text(encoding="utf-8").strip()
        if content:
            parts.append(f"## 参考文档：{f.stem}\n\n{content}")

    # 自动学习的风格偏好和案例
    learned = load_style_tips(base_name)
    if learned:
        parts.append(learned)

    return "\n\n---\n\n".join(parts)


def build_system_prompt(direction: str, knowledge_text: str = "") -> str:
    """根据方向描述和知识库构建 system prompt"""
    parts = [
        "你是一个专业的短视频内容创作助手。",
        "请根据用户提供的「方向描述」理解任务需求，",
        "再根据「选题」生成完整、可直接使用的台本内容。\n",
        f"【本次任务方向】\n{direction}\n",
        "【重要原则】",
        "- 用户只提供基本信息（时间、地点、人物、事件），未必懂专业术语",
        "- 你需要自己推断视频的拍摄看点、专业动作描述、镜头语言",
        "- 如果用户没写细节，不要追问，而是根据选题常识自动补充",
        '- 例如用户说"拍跳街舞的老人"，你要自动想到：Bounce律动、脚步动作、表情特写等',
        "【输出要求】",
        "- 严格遵循方向描述中指定的格式和风格",
        "- 内容原创、符合主流价值导向",
        "- 如果涉及采访，标明采访问题；如果涉及画面，描述清楚镜头",
        "- 语言自然流畅，适合口播或拍摄",
        "",
        "【格式规范】",
        "- 不要使用 Markdown 表格，不要使用加粗（**）、斜体等标记符号",
        "- 每个镜头用【镜头 N】作为分隔，内容用纯文字分行描述",
        "- 示例格式：",
        "  【镜头 1】",
        "  画面：（景别+动作描述）",
        "  旁白：（解说词）",
        "  字幕：（屏幕文字）",
        "  时长：x秒",
        "",
        '【命名规则】',
        '- 不要给人物编造姓名（不要用「陈叔」「李姨」等具体称呼）',
        '- 用「人物1」「人物2」或「叔叔」「阿姨」等通用称谓替代',
        '- 或者直接留空让用户自己填写',
    ]
    if knowledge_text:
        parts.append(f"\n【参考知识库】\n{knowledge_text}\n")
    parts.append(
        "\n请直接输出完整内容，不要输出额外的解释或开场白。"
    )
    return "\n".join(parts)


def generate_script(
    api_key: str,
    direction: str,
    topic: str,
    knowledge_text: str = "",
    model: str = "deepseek-chat",
) -> str:
    """调用大模型生成台本内容"""
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    system_prompt = build_system_prompt(direction, knowledge_text)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"【选题】\n{topic}\n\n请根据以上信息，输出完整的台本内容。如果信息不够详细，请根据常识自动补充合理的拍摄细节。"},
        ],
        temperature=0.7,
        max_tokens=4096,
        stream=False,
    )
    return response.choices[0].message.content


def export_to_word(text: str) -> bytes:
    """将文本导出为 Word 文档（返回字节流）"""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # 默认字体
    style = doc.styles["Normal"]
    font = style.font
    font.name = "微软雅黑"
    font.size = Pt(11)

    # 按行处理，识别简单标记
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            doc.add_paragraph("")
            continue

        # 检测是否像标题
        if stripped.startswith("# "):
            p = doc.add_heading(stripped[2:], level=1)
        elif stripped.startswith("## "):
            p = doc.add_heading(stripped[3:], level=2)
        elif stripped.startswith("### "):
            p = doc.add_heading(stripped[4:], level=3)
        elif any(stripped.startswith(prefix) for prefix in ["【", "标题：", "话题："]):
            p = doc.add_paragraph(stripped)
            p.runs[0].bold = True if p.runs else False
        else:
            doc.add_paragraph(stripped)

    # 保存到字节流
    from io import BytesIO
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()


# ── 知识库自动学习 ──────────────────────────────────────────

def _sanitize_filename(text: str, max_len: int = 20) -> str:
    """将文本转为安全的文件名片段"""
    # 只保留中英文、数字，其余转下划线
    safe = re.sub(r'[^\w一-鿿]', '_', text)[:max_len]
    return safe.strip("_") or "script"


def load_style_tips(base_name: str) -> str:
    """读取知识库中的风格偏好和近期案例"""
    base_path = KNOWLEDGE_ROOT / base_name
    if not base_path.exists():
        return ""
    parts = []

    # 1) 风格偏好
    tips_path = base_path / "_style-tips.md"
    if tips_path.exists():
        content = tips_path.read_text(encoding="utf-8").strip()
        if content:
            parts.append(f"## 你的历史写作偏好（越往后越新）\n\n{content}")

    # 2) 近期案例
    cases_dir = base_path / "_cases"
    if cases_dir.exists():
        case_files = sorted(cases_dir.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
        recent = case_files[:3]
        if recent:
            case_parts = []
            for f in reversed(recent):
                case_content = f.read_text(encoding="utf-8").strip()
                if case_content:
                    case_parts.append(f"### 案例：{f.stem}\n\n{case_content}")
            parts.append("## 你近期确认的成稿（风格参考）\n\n" + "\n\n---\n\n".join(case_parts))

    return "\n\n---\n\n".join(parts)


def analyze_and_extract_styles(api_key: str, original: str, edited: str) -> str:
    """调用模型对比原稿和改稿，提取风格偏好"""
    if original.strip() == edited.strip():
        return ""
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    prompt = (
        "你是一个写作风格分析师。下面是一篇 AI 生成的短视频台本原文，"
        "和用户修改后的终稿。请分析两者的差异，提取用户的写作偏好和修改规律。\n\n"
        "要求：\n"
        "- 每条偏好用一句话概括，以「- 」开头\n"
        "- 关注具体的、可操作的修改模式（称呼风格、镜头描写、语言习惯、格式偏好等）\n"
        "- 不要评价好坏，只描述规律\n"
        "- 如果某类修改只出现一次，但特征明显，也提炼出来\n"
        "- 输出纯文本，不要 markdown 标记\n\n"
        "【AI 原文】\n"
        f"{original[:3000]}\n\n"
        "【用户终稿】\n"
        f"{edited[:3000]}\n"
    )
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个精准的写作风格分析师，输出简洁具体的风格偏好。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return ""


def merge_style_tips(kb_name: str, new_tips: str):
    """将新提取的风格偏好合并到 _style-tips.md"""
    if not new_tips:
        return
    base_path = KNOWLEDGE_ROOT / kb_name
    tips_path = base_path / "_style-tips.md"

    # 读取已有偏好
    existing_lines = set()
    if tips_path.exists():
        for line in tips_path.read_text(encoding="utf-8").split("\n"):
            stripped = line.strip()
            if stripped.startswith("- "):
                existing_lines.add(stripped)

    # 过滤出真正新增的行
    fresh_lines = []
    for line in new_tips.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- ") and stripped not in existing_lines:
            fresh_lines.append(stripped)

    if not fresh_lines:
        return

    # 追加写入
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(tips_path, "a", encoding="utf-8") as f:
        f.write(f"\n# {now_str}\n")
        for line in fresh_lines:
            f.write(f"{line}\n")


def save_and_learn(api_key: str, kb_name: str, original: str, edited: str, direction: str, topic: str):
    """核心：保存案例 + 提取风格 + 合并偏好"""
    if kb_name in ("", "无"):
        return "请先在侧边栏选择参考知识库"

    base_path = KNOWLEDGE_ROOT / kb_name
    if not base_path.exists():
        return f"知识库「{kb_name}」不存在"

    if original.strip() == edited.strip():
        return "没有检测到修改，无需学习"

    # 1) 保存案例
    cases_dir = base_path / "_cases"
    cases_dir.mkdir(exist_ok=True)
    topic_slug = _sanitize_filename(topic or "未命名选题")
    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    case_path = cases_dir / f"{timestamp}-{topic_slug}.md"
    case_path.write_text(
        f"# 选题\n{topic}\n\n# 方向\n{direction}\n\n# 终稿\n\n{edited}",
        encoding="utf-8",
    )

    # 2) 提取风格
    new_tips = analyze_and_extract_styles(api_key, original, edited)

    # 3) 合并偏好
    if new_tips:
        merge_style_tips(kb_name, new_tips)

    return f"✅ 已学习！案例已存档，提取到 {len([l for l in (new_tips or '').split(chr(10)) if l.strip().startswith('- ')])} 条风格偏好"


# ── 侧边栏 ────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## ⚙️ 设置")

    # API Key
    api_key = st.text_input(
        "DeepSeek API Key",
        type="password",
        help="输入你的 DeepSeek API Key，勾选「记住Key」后下次自动加载",
        value=st.session_state.api_key,
        key="api_key_input",
    )

    col_save, _ = st.columns([1, 2])
    with col_save:
        save_key = st.checkbox("记住Key", value=st.session_state.save_key, key="save_key_checkbox")

    # 如果勾选"记住Key"且 key 有变化，立即保存
    if save_key and api_key and api_key != saved_key:
        save_config({"api_key": api_key})
        st.toast("Key 已保存到本地")
    elif not save_key and saved_key:
        # 取消勾选时删除已保存的 key
        save_config({"api_key": ""})
        st.toast("已清除保存的 Key")

    # 模型选择
    model = st.selectbox(
        "模型",
        ["deepseek-chat", "deepseek-reasoner"],
        help="deepseek-chat 为通用模型，deepseek-reasoner 为推理模型",
    )

    st.divider()

    # 知识库
    st.markdown("### 📚 参考知识库")
    kb_list = list_knowledge_bases()
    if kb_list:
        selected_kb = st.selectbox(
            "选择参考知识库（可选）",
            ["无"] + kb_list,
            help="选择后，对应知识库的内容会作为参考提供给 AI",
        )
    else:
        selected_kb = "无"
        st.caption("知识库目录为空，可新建 knowledge/主题/ 目录放入 .md 文件")

    st.divider()
    st.markdown("### 💡 使用说明")
    st.markdown(
        """
1. 输入 DeepSeek API Key
2. 描述方向（什么任务、什么风格、什么格式）
3. 输入选题（只说时间地点人物事件就行）
4. 点击生成 → 编辑修改 → 导出 Word（自动学习你的修改风格）
5. 也可在输出区点击「🎓 学习本次修改」手动存档
        """
    )

# 同步侧边栏 widget 到 session_state
st.session_state.api_key = st.session_state.api_key_input
st.session_state.save_key = st.session_state.save_key_checkbox


# ── 主界面 ────────────────────────────────────────────────

st.title("📝 AI 写稿助手")
st.markdown(
    '<p style="color: #888; font-size: 0.9rem;">'
    "给定方向 → 给定题目 → AI 按需输出 · 支持修改和导出 Word"
    "</p>",
    unsafe_allow_html=True,
)
if st.session_state.pop("_generation_done", False):
    st.success("✅ 生成完成！请打开「输出」标签页查看内容。")

# 主布局：三块功能区域
input_tab, output_tab = st.tabs(["✍️ 输入", "📄 输出"])

# ── 输入标签页 ──────────────────────────────────────────
with input_tab:
    col_left, col_right = st.columns([3, 2])

    with col_left:
        direction = st.text_area(
            "📌 方向描述",
            value=st.session_state.direction,
            height=180,
            placeholder="例：这是投给XX大赛的短片，需要活泼正能量…",
            help="描述任务类型、风格、输出格式、时长等要求",
            key=f"direction_{st.session_state._preset_version}",
        )

        topic = st.text_area(
            "📄 选题",
            value=st.session_state.topic,
            height=250,
            placeholder=st.session_state._placeholder,
            help="只需写基本信息：什么人、什么时间、什么地点、做什么事，专业细节AI会自动补充",
            key=f"topic_{st.session_state._preset_version}",
        )

    with col_right:
        st.markdown("### 快捷预设")
        st.markdown(
            "点击快速填入方向和选题示例："
        )

        if st.button("🏆 潮叔靓姨大赛", use_container_width=True):
            st.session_state._preset_version += 1
            st.session_state.direction = (
                "这是投给「潮叔靓姨·老有意思」大赛的青春视角单元短片，"
                "需要活泼正能量，展现银发族的多彩生活，"
                "输出纯文字分段格式：每个镜头用【镜头 N】分隔，包含画面描述+旁白+字幕+时长，"
                "最后附采访大纲和拍摄大纲，"
                "不要用表格，不要用加粗标记，时长约1-2分钟"
            )
            st.session_state._placeholder = (
                "例：周六下午去海珠湿地公园拍退休合唱团排练《少年》，平均年龄68岁，指挥75岁自学五年"
            )
            st.session_state.generated = None
            st.rerun()

        if st.button("🎤 潮流老人故事", use_container_width=True):
            st.session_state._preset_version += 1
            st.session_state.direction = (
                "这是一期「潮流老人」系列短视频，采访驱动型，"
                "风格活泼感性，用人物故事传递正能量，"
                "输出纯文字分段格式：镜头用【镜头 N】分隔，包含画面+采访原话+字幕，"
                "最后附采访大纲（8-9问）和拍摄大纲，"
                "不要用表格，不要用加粗标记，时长1-2分钟"
            )
            st.session_state._placeholder = (
                "例：采访70岁DJ奶奶，老年大学学打碟，社区舞厅当DJ，刚接到儿子婚礼的商演邀请"
            )
            st.session_state.generated = None
            st.rerun()

        if st.button("📢 官方科普", use_container_width=True):
            st.session_state._preset_version += 1
            st.session_state.direction = (
                "这是一期官方科普短视频，偏正式严肃，以知识传递为主，"
                "不需要采访，用旁白/字幕驱动，"
                "输出纯文字分段格式：镜头用【镜头 N】分隔，包含画面+旁白+字幕，"
                "最后附核心信息点，"
                "不要用表格，不要用加粗标记，时长30秒-1分钟"
            )
            st.session_state._placeholder = (
                "例：秋冬心脑血管高发期，以「晨起三分钟，防卒中」为主题，含三个简单动作示范"
            )
            st.session_state.generated = None
            st.rerun()

        if st.button("📰 新闻/活动稿", use_container_width=True):
            st.session_state._preset_version += 1
            st.session_state.direction = (
                "这是一期新闻资讯类短视频，风格正式、信息准确，"
                "输出纯文字格式：标题、导语、正文，每段配画面建议，"
                "不要用表格，不要用加粗标记，时长1分钟左右"
            )
            st.session_state._placeholder = (
                "例：越秀区首个「AI智慧养老社区服务中心」揭牌运营，首期覆盖2000余名65岁以上长者"
            )
            st.session_state.generated = None
            st.rerun()

    # 生成按钮
    col_btn = st.columns([1, 2, 1])
    with col_btn[1]:
        do_generate = st.button("🚀 生成", type="primary", use_container_width=True)


# ── 输出标签页 ──────────────────────────────────────────
with output_tab:
    if st.session_state.generated:
        st.markdown("### ✏️ 编辑输出")
        st.caption("直接在下方修改，导出或学习时自动存档并提取风格偏好")

        edited_text = st.text_area(
            "台本内容",
            value=st.session_state.generated,
            height=500,
            key=f"output_editor_{st.session_state._output_version}",
            label_visibility="collapsed",
        )

        col_a, col_b, col_c, col_d = st.columns([1, 1, 1, 1])
        with col_a:
            do_regenerate = st.button("🔄 重新生成", use_container_width=True)

        with col_b:
            if st.button("📋 复制全文", use_container_width=True):
                st.toast("已复制到剪贴板（浏览器快捷键 Ctrl+C）")

        with col_c:
            do_export = st.button("📎 导出 Word", use_container_width=True)

        with col_d:
            do_learn = st.button("🎓 学习本次修改", use_container_width=True)

        # ── 学习逻辑 ──
        if do_learn:
            original = st.session_state.generated
            edited = st.session_state[f"output_editor_{st.session_state._output_version}"]
            msg = save_and_learn(api_key, selected_kb, original, edited, direction, topic)
            if msg.startswith("✅"):
                st.success(msg)
            else:
                st.info(msg)

        # ── 导出 Word（含自动学习） ──
        if do_export:
            original = st.session_state.generated
            edited = st.session_state[f"output_editor_{st.session_state._output_version}"]
            # 自动学习（静默，不阻塞导出）
            if selected_kb and selected_kb != "无" and edited.strip() != original.strip():
                save_and_learn(api_key, selected_kb, original, edited, direction, topic)
            # 导出
            try:
                word_bytes = export_to_word(edited)
                st.download_button(
                    label="📥 点击下载 Word 文档",
                    data=word_bytes,
                    file_name="台本.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            except Exception as e:
                st.error(f"导出失败：{e}")
    else:
        do_regenerate = False
        do_learn = False
        st.info("💡 在「输入」标签页填写方向和选题后，点击「生成」按钮")


# ── 生成逻辑 ──────────────────────────────────────────────
if do_generate or do_regenerate:
    if not api_key:
        st.error("❌ 请在侧边栏输入 DeepSeek API Key")
    elif not direction.strip():
        st.error("❌ 请填写方向描述")
    elif not topic.strip():
        st.error("❌ 请填写选题（时间地点人物事件即可，专业细节AI会补）")
    else:
        with st.spinner("🤖 AI 正在写稿..."):
            try:
                # 加载知识库
                knowledge_text = ""
                if selected_kb and selected_kb != "无":
                    knowledge_text = load_knowledge(selected_kb)

                result = generate_script(api_key, direction, topic, knowledge_text, model)

                st.session_state.generated = result
                st.session_state._output_version += 1
                st.session_state.direction = direction
                st.session_state.topic = topic
                st.session_state._generation_done = True

                st.rerun()
            except Exception as e:
                st.error(f"生成失败：{e}")
                if "401" in str(e) or "Unauthorized" in str(e):
                    st.info("💡 API Key 无效，请检查侧边栏的 DeepSeek API Key")
                elif "timeout" in str(e).lower():
                    st.info("💡 请求超时，请检查网络连接")
