# 可视化绘图与 Markdown / LaTeX 排版硬红线

本清单汇总了在多篇 50+ 页重公式教材生成与 PDF 导出实战中踩过的所有坑，作为每次生成与验收的强制检查项。

---

## 一、 高清架构图与数据图规范（取代超长 Mermaid）

1. **何时禁用 Mermaid**：
   - **禁止**使用超过 10 个节点或深层嵌套的纵向 Mermaid `flowchart TD` 绘制网络架构、多阶段数据流或系统拓扑（在 A4 PDF 中会严重拉长变形、字号极小且跨页断裂）。
   - Mermaid 仅允许用于极简的 4–8 节点宏观目录依赖图（如 `02-curriculum-system.md` 中的模块 DAG）。
2. **统一使用 `tools/diagram_kit.py` 生成高清静态图**：
   - 分辨率固定 `220–300 DPI`，保存至同级 `assets/<文档编号>/fig01_xxx.png`。
   - 严格控制宽高比：**高宽比 `H / W` 尽量保持在 `0.35 ~ 1.15`**（绝对不超过 `1.45`），确保在 A4 页面中单页清晰展示、绝不拉丝。
   - 复杂对比拆成左右双面板 `(1, 2)` 或上下紧凑面板 `(2, 1)`，用 `draw_group_frame` 区分阶段。
3. **图内数学公式强制 `STIXSans mathtext` 渲染**：
   - 必须通过 `diagram_kit.init_style()` 启用 `plt.rcParams["mathtext.fontset"] = "stixsans"`。
   - **严禁在图中裸写 ASCII 符号**：所有变量、上下标与矩阵名必须写成 `$W^Q$`, `$d_k$`, `$\sqrt{d_k}$`, `$c_j^{KV}$`, `$\alpha_{4,1}$`, `$(B, S, D)$`，严禁出现未编译的 `W_Q`、`d_k`、`c_j^KV`、`a_41`。
4. **强制视觉自检**：
   - 生成完图片后，必须用视觉/看图工具打开检查每张 PNG：确认无文字重叠、无箭头穿过文字、无边框裁切、中英文与数学公式均清晰锐利。
5. **保留绘图源码**：
   - 将每个模块的绘图脚本保存在 `top-courses/study-docs/<模块目录>/scripts/` 下，方便日后微调标签或升级样式。

---

## 二、 Markdown 与 LaTeX 语法排雷红线

1. **表格与正文严禁反引号包裹数学公式**：
   - 错误示例：`` `W_Q` ``、`` `d_k` ``、`` `g_final` ``、`` `(B, S_q, 512)` ``（反引号会阻止 KaTeX 编译，渲染成丑陋等宽代码）。
   - 正确示例：`$W_Q$`、`$d_k$`、`$g_{\text{final}}$`、`$(B, S_q, 512)$`。
   - 反引号仅用于真实编程语言关键字、API 名称、文件名、命令行与代码片段（如 `` `nn.Linear` ``、`` `torch.float32` ``、`` `manifest.json` ``）。
2. **Markdown 表格内公式严禁出现裸 `|`**：
   - 表格行中若公式里写了 `$|V|$` 或 `$P(y | x)$`，Markdown 解析器会把裸 `|` 当作**列分隔符**，直接把整行表格劈裂！
   - 正确写法：绝对值/集合势用 `\lvert \mathcal{V} \rvert`，条件概率用 `\mid`（例如 `$P(y \mid x)$`）。
3. **避免 CommonMark 中文标点加粗失效**：
   - 在写 `**“重要概念”**` 或 `**（说明）**` 紧邻汉字时，虽然 `tools/export_pdf.py` 已内置 CJK 加粗自动修复，撰写时仍尽量保持规范配对，不在加粗内部混入不闭合星号。
4. **字面美元符号转义**：
   - 讨论金额（如 `\$100`）时转义美元符，避免同一段落内两个裸 `$` 意外把中间全部中文吃进数学模式。
5. **GitHub Alert Callout 规范**：
   - 重要规律、工程技巧、避坑警示统一使用 `> [!IMPORTANT]`、`> [!TIP]`、`> [!WARNING]`、`> [!NOTE]`、`> [!CAUTION]`，不嵌套、不连续紧贴放置。

---

## 三、 发布前双验门禁命令

每完成一个模块（或单章升级），依次执行：

```bash
# 1. 静态链接/表格公式/Mermaid 体检 + 嵌入式 Python 代码全量运行验算
python tools/qa_check.py top-courses/study-docs/<模块目录> --run-code

# 2. 导出高保真 A4 PDF + Headless 浏览器 DOM KaTeX 零报错验证
python tools/export_pdf.py top-courses/study-docs/<模块目录>
```

验收通过标准：`qa_check.py` 输出 `errors=0` 且全部代码块执行通过；`export_pdf.py` 每篇输出 `katex_done=True, katex_errors=0, leftover_tokens=0`。
