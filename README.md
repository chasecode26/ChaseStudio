# Chase Studio

**Version:** `0.1.0`  
**Author:** Chase

Chase Studio 是一套自动化影视与短剧解说剪辑工作台，围绕“剧情理解 → 解说文案生成 → 镜头边界吸附裁剪 → 音画合成与字幕压制”构建完整成片流水线，支持本地成片渲染与剪映草稿导出。

---

## 核心特性

- **多模态与字幕驱动脚本生成**：支持影视解说、短剧解说、短剧混剪与纪录片逐帧解说，内置“悬念钩子 → 人设背景锚点 → 冲突推进”的开场结构与去模板化文案约束。
- **目标时长自动换算**：在界面预填期望成片时长（秒），结合原片占比与配音语速自动反算推荐文案字数。
- **镜头边界检测与防闪帧吸附**：基于 FFmpeg `scenedetect` 自动识别原片切镜点，裁剪时自动吸附起止边界，避免跨场穿帮与首尾闪帧。
- **音画时长对齐与气口留白**：`OST=0/2` 片段结合计划时间窗与 TTS 实际时长在安全区间内平滑变速对齐，并保留段间听觉气口。
- **广播级音频混音**：FFmpeg 合成管线内置 `sidechaincompress` 侧链闪避（解说与原声自动压低 BGM）与 `loudnorm` 响度标准化。
- **竖屏构图与字幕优化**：横屏转竖屏支持高斯模糊背景填充（`blur_bg`）、自适应源帧率、TTS 伴随字幕时间轴同步与情绪标点保留。
- **多引擎接入与剪映导出**：支持多种主流大模型、TTS 语音引擎（EdgeTTS / DoubaoTTS / IndexTTS2 / VoxCPM2 等）与 ASR 字幕识别（Fun-ASR / FireRedASR），支持一键导出剪映草稿。

---

## 环境要求

- Python >= 3.12
- FFmpeg（确保系统 PATH 可用，或放置于项目 `tools/ffmpeg/` 目录）

---

## 快速开始

### 1. 安装依赖

```bash
# 使用 uv（推荐）
uv sync

# 或使用 pip
pip install -r requirements.txt
```

### 2. 初始化配置

复制配置模板并填入你的模型与语音服务 API Key：

```bash
cp config.example.toml config.toml
```

### 3. 启动工作台

```bash
streamlit run webui.py
```

启动后在浏览器打开终端输出的本地地址（默认 `http://localhost:8501`）即可使用。

---

## 目录结构

```text
ChaseStudio/
├── app/                    # 核心服务层（脚本生成、镜头检测、裁剪、混音、字幕、LLM/TTS 适配）
├── webui/                  # Streamlit 前端界面组件、工具与多语言配置
├── resource/               # 字体、安全区参考、背景音乐与示例素材目录
├── config.example.toml     # 配置文件模板（请复制为 config.toml 后使用）
├── project_version         # 项目版本号
├── pyproject.toml          # 项目元数据与依赖定义
├── requirements.txt        # pip 依赖清单
└── webui.py                # 应用主入口
```
