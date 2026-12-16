# `tools/` 自动化工具链速查手册

本目录收拢了学习知识库从**一手课程归档 → 高清架构图绘制 → 自动化质检 → 离线 PDF 出版**所需的全部 4 个零硬编码工具，Windows / macOS / Linux 均可直接运行。

---

## 0. 一键安装依赖

```bash
pip install -r requirements.txt
```

> 注：如果只运行课程抓取器 `archive_courses.py`，它仅使用 Python 标准库，连 `pip install` 都不需要；导出 PDF 需要本机装有 Chrome 或 Microsoft Edge（无需额外安装 Node.js）。

---

## 1. 顶尖课程一手资料归档器：`archive_courses.py`

读取声明式配置文件 `top-courses/sources.json`，批量抓取高校课程官网、转存为结构化 Markdown 大纲、下载 PDF/源码讲义、克隆教学代码仓，并生成防失效审计日志 `manifest.json`。

```bash
# 生成空白配置模板
python tools/archive_courses.py init-config --config top-courses/sources.json

# 一键执行：抓取官网 -> 解析课表 -> 下载课件与代码仓
python tools/archive_courses.py all --config top-courses/sources.json --base-dir top-courses

# 仅重试 manifest.json 中此前超时或下载失败的课件（断点续传）
python tools/archive_courses.py retry --base-dir top-courses
```

---

## 2. 出版级架构图组件库：`diagram_kit.py`

彻底替代在 PDF 中容易拉长变形的超长纵向 Mermaid，内置中文字体栈、`STIXSans` 数学公式排版、8 套语义配色板与画幅宽高比防呆警告。

```bash
# 2 秒自检：验证本机中文字体与数学公式渲染是否正常
python tools/diagram_kit.py --demo demo_check.png
```

在编写章节配图脚本时直接复用：

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from diagram_kit import new_canvas, draw_group_frame, draw_box, draw_arrow, save_fig
```

---

## 3. 教材质量与代码验算门禁：`qa_check.py`

在导出 PDF 之前运行，一次性检查：相对链接与图片是否存在、表格中是否误用反引号包裹数学公式（如 `` `W_Q` ``）、表格公式中是否误用裸 `|`、是否存在超长纵向 Mermaid，并可自动执行文档内所有含 `if __name__` 的 Python 代码块。

```bash
# 静态质检 + 自动运行全部嵌入式代码示例（可用 --python 指定 conda/venv 解释器）
python tools/qa_check.py top-courses/study-docs/M01-示例模块 --run-code
python tools/qa_check.py top-courses/study-docs/M01-示例模块 --run-code --python /path/to/venv/python

# 输出 JSON 报告留档
python tools/qa_check.py top-courses/study-docs --run-code --output qa_report.json
```

---

## 4. 高保真 Markdown → PDF 编译器：`export_pdf.py`

解决 VSCode 原生预览无法稳定渲染复杂 LaTeX、中文加粗标点 Bug 与 GitHub Alert 卡片的问题。导出前自动调用无头浏览器做 DOM 验收，确保 `katex_errors == 0` 且超宽公式自动缩放不截断。

```bash
# 导出整个模块目录下的所有章节 MD 为同级 PDF
python tools/export_pdf.py top-courses/study-docs/M01-示例模块

# 导出单篇文档
python tools/export_pdf.py top-courses/study-docs/M01-示例模块/M01-1_专题名.md

# 纯离线环境：指定本地 KaTeX dist 目录（含 katex.min.css 与 katex.min.js）
python tools/export_pdf.py top-courses/study-docs/M01-示例模块 --katex-dir path/to/katex/dist
```
