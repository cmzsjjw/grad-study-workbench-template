# Grad Study Workbench — 0 基础研究生科研学习与个人教材生成工作台（模板仓）

> **一句话定位**：把零散的“随口问大模型”，升级为一套**可复现、不跳步、有顶尖高校一手课件托底、带高清架构图与可运行代码、一键导出精美 PDF** 的个人学习知识库生产线。
> 适用于：**刚入学不知从何下手的研一新生**、**准备跨方向换赛道的研究生**、以及**需要系统吃透一门硬核技术栈的工程师**（AI/大模型、分布式系统、数据库、机器人、体系结构、量化、生信等通用）。

---

## 一、 为什么不用普通方式问大模型，而要用这套工作台？

| 对比维度 | 普通碎片问答（直接开聊天框问 AI） | 使用本工作台（Grad Study Workbench） |
| :--- | :--- | :--- |
| **知识体系** | 东一榔头西一棒槌，容易被学长推荐的某本书“带偏”，漏掉核心主干 | 先做**防锚定客观审计**，再用 **MIT / Stanford / Berkeley / CMU** 顶尖开放课拼出全景体系 |
| **理解深度** | AI 默认爱写“简洁摘要”，跳过前置基础和推导步骤，初学者根本看不懂 | 固化**博士论文级 v2.0 撰写铁律**：不限篇幅、先讲经典基线、公式标全维度、配 Python 手算算例 |
| **图表与阅读体验** | 复杂 Mermaid 图一导出 PDF 就拉成细长条；VSCode 里表格公式经常炸裂 | 用 `diagram_kit.py` 生成 **220 DPI 高清静态图**（`STIXSans` 数学排版），一键编译零报错 A4 PDF |
| **防失效与防造假** | 课件链接过一学期就 404；AI 凭记忆写笔记容易一本正经地胡说八道 | 一手课件/代码永久归档本地 `top-courses/`，蓝图精确绑定页码，外加自动化代码验算门禁 |

---

## 二、 0 基础保姆级 5 步上手教程（跟着做就行！）

### 第 0 步：把仓库克隆到你的电脑 + 装好轻量环境（约 3 分钟）

1. 下载本模板仓并重命名为你想学的新领域（例如 `my-distributed-systems-study`）：
   ```bash
   git clone https://github.com/cmzsjjw/grad-study-workbench-template.git my-new-domain-study
   cd my-new-domain-study
   ```
   *(更省心的方式：直接点 GitHub 页面右上角绿色按钮 **`Use this template`** 一键复制到自己名下！如果你完全没用过 Git，也可以点 **Code → Download ZIP** 解压。)*
2. 安装 Python 绘图与导出 PDF 所需的 4 个轻量依赖（需 Python 3.10+）：
   ```bash
   pip install -r requirements.txt
   ```
3. 2 秒验证环境正常（会在当前目录生成一张中文 + 公式测试图，看一眼没乱码即可删掉）：
   ```bash
   python tools/diagram_kit.py --demo test_diagram.png
   ```
   > 导出 PDF 会自动调用你电脑里已安装的 **Chrome 或 Microsoft Edge**，无需安装 Node.js 或 LaTeX 庞大套件。

---

### 第 1 步：花 5 分钟填完你的“个人画像填空表”（最关键！）

很多新生不知道该告诉大模型什么，结果 AI 只能给千篇一律的泛泛建议。
打开根目录的 **[`00-learner-profile.md`](./00-learner-profile.md)**，里面已经帮你写好了 **6 道大白话填空题和填写示范**（你现在的年级、已经会什么/不会什么、学长推荐了什么书、真实目标、哪几个月论文/考试忙）。**照着括号如实填完即可——不会的直接写“没学过”，越诚实越好！**

> 如果学长或导师已经给了你电子书 PDF、论文或开源仓库，可以把它们放进 [`seed-materials/`](./seed-materials/) 目录（已配置 `.gitignore` 保护，不用担心误把版权书推上 GitHub）。

---

### 第 2 步：选择你的大模型软件（支持市面上几乎所有工具！）

本仓库已内置**跨平台、跨模型通用规则与 Skill**，无论你用哪款工具都能无缝生效：

- **方式 A（最省心 · 强烈推荐）—— 使用 AI 编程软件打开本文件夹**：
  - **Antigravity / Codex / Cursor / Windsurf**：直接打开本文件夹，软件会自动发现根目录的 [`AGENTS.md`](./AGENTS.md) 与 [`.agents/skills/grad-study-workbench/SKILL.md`](./.agents/skills/grad-study-workbench/SKILL.md)。
  - **Claude Code**：打开本文件夹，自动发现 [`CLAUDE.md`](./CLAUDE.md) 与 [`.claude/skills/grad-study-workbench/SKILL.md`](./.claude/skills/grad-study-workbench/SKILL.md)。
  - **Gemini CLI**：打开本文件夹，自动发现 [`GEMINI.md`](./GEMINI.md) 与 `.agents/skills/`。
- **方式 B（0 工具门槛）—— 纯网页版 ChatGPT / Gemini / Claude / DeepSeek**：
  - 打开网页对话框，把本仓库的 [`AGENTS.md`](./AGENTS.md) 和你填好的 [`00-learner-profile.md`](./00-learner-profile.md) 一起拖进附件框（或复制粘贴进去），然后按顺序发送下文的话术卡即可！

---

### 第 3 步：照着「6 张傻瓜话术卡」一步步指挥 AI 建库

打开 **[`beginner-prompts.md`](./.agents/skills/grad-study-workbench/references/beginner-prompts.md)**，按顺序复制粘贴发给 AI（每完成一步自己看一眼满意再发下一步）：

| 步骤 | 复制哪张卡 | AI 会帮你产出什么 | 你需要做的把关动作 |
| :---: | :--- | :--- | :--- |
| **Step 1** | **话术卡 1**（冷启动与防锚定） | 生成 [`01-learning-roadmap.md`](./01-learning-roadmap.md)（路线图 + 推荐书剪枝 + 请教导师内行问题） | 确认时间节奏符合你的论文/考试日程，确认方向没有被旧资料带偏 |
| **Step 2** | **话术卡 2**（顶尖高校采课归档） | 生成 `top-courses/sources.json` 并运行 `archive_courses.py` 把 4–8 门顶级名校课件永久落盘 | 看一眼 `top-courses/manifest.json`，确认核心课件均已 `ok` |
| **Step 3** | **话术卡 3**（体系与蓝图绑定） | 生成 [`02-curriculum-system.md`](./02-curriculum-system.md) 与 [`00-文档生成蓝图与模块映射.md`](./top-courses/study-docs/00-文档生成蓝图与模块映射.md) | 确认每章都绑定了具体本地课件，并分清“必精修主线”与“拓展线” |
| **Step 4** | **话术卡 4**（**单章打样试读**） | **先只生成 `M01-1` 和 `M01-2`**（含高清图、可运行代码与 PDF） | **最重要！** 认真通读样板章，有任何跳步/看不懂立刻用卡内反馈模板让 AI 重做，直到读着极其顺畅 |
| **Step 5** | **话术卡 5**（固化并逐模块推进） | 冻结标准，按模块读取一手课件生成后续章节，自动质检并导出 PDF | **切忌一口气屯完所有模块！** 每学完 1 个模块，先完成对应的动手实验（Exit Gate）再生成下一个模块 |

---

### 第 4 步：一键质检与导出离线 PDF（电脑/平板随时精读）

所有生成或修改后的章节，均可通过下面两条命令完成**自动化体检 + A4 出版级 PDF 导出**（详见 [`tools/README.md`](./tools/README.md)）：

```bash
# 1. 检查所有链接、表格公式语法、并自动运行文档里的 Python 代码块
python tools/qa_check.py top-courses/study-docs/M01-示例模块 --run-code

# 2. 编译高保真 A4 PDF（自动通过无头浏览器断言 KaTeX 公式零报错）
python tools/export_pdf.py top-courses/study-docs/M01-示例模块
```

---

## 三、 仓库目录结构一览

```text
study-workbench-template/
├── README.md                                  # 你正在看的 0 基础保姆级使用手册
├── AGENTS.md / CLAUDE.md / GEMINI.md          # 跨软件/跨模型自动发现的统一工作流规则
├── .agents/skills/grad-study-workbench/       # 通用 Open Agent Skill（含教学/绘图/话术参考）
├── .claude/skills/grad-study-workbench/       # Claude Code 自动发现桥接入口
├── requirements.txt                           # Python 轻量依赖清单
├── .gitignore                                 # 自动屏蔽受版权保护的第三方 PDF 与大体积代码仓
├── 00-learner-profile.md                      # 【你来填】个人背景、基础与目标填空表
├── 01-learning-roadmap.md                     # 【AI生成】防锚定审计与错峰学习计划
├── 02-curriculum-system.md                    # 【AI生成】顶尖名校四象限课程体系与模块 DAG
├── seed-materials/                            # 存放学长/导师推荐的起步书籍（本地保留，不上传）
├── top-courses/                               # 顶尖高校一手开放课程本地归档仓
│   ├── README.md                              # 课程矩阵索引
│   ├── sources.example.json                   # 声明式课程抓取配置示例
│   ├── syllabi/                               # 解析后的高校官方大纲（Markdown）
│   ├── materials/                             # 本地下载的官方课件 PDF / 讲义代码（不上传）
│   ├── code-repos/                            # 克隆的官方教学/作业代码仓（不上传）
│   └── study-docs/                            # ★ 你的原创教材主阵地
│       ├── 00-文档生成蓝图与模块映射.md         # v2.0 撰写铁律 + 章节-信源精确绑定表
│       └── M01-示例模块/                       # 各模块教材 .md、.pdf、assets/ 与 scripts/
└── tools/                                     # 4 套跨平台自动化 CLI 工具链
    ├── archive_courses.py                     # 课程网页抓取、大纲解析、课件下载与断点续传
    ├── diagram_kit.py                         # 出版级 matplotlib 图表组件库（STIXSans 数学）
    ├── qa_check.py                            # 链接/表格公式/代码自动执行质检器
    └── export_pdf.py                          # 高保真 Markdown -> A4 PDF 编译器（DOM 零错门禁）
```

---

## 四、 给研一新生的 3 条防踩坑忠告

1. **防“囤教材成瘾”**：精美的 PDF 会给人“我已经学会了”的错觉。务必严格遵守每个模块的 **Exit Gate（出口检验）**——亲手跑通该模块绑定的高校 Assignment 单元测试或手写一遍核心原型，再让 AI 写下一模块！
2. **敢于向 AI 喊停和提要求**：如果样板章里某个公式你卡住了超过 3 分钟，不是你笨，而是 AI 偷懒跳步了。立刻告诉它“把第 X 步拆成 3 步并用具体 $2\times 2$ 小数字手算一遍”。
3. **分享仓库时注意版权**：本模板的 `.gitignore` 已经默认忽略了 `seed-materials/` 下的 PDF 电子书以及 `top-courses/materials/` 下的高校原始课件；当你把自己的学习仓推到 GitHub 分享给师弟师妹时，他们只需 `git clone` 你的原创笔记和 `sources.json`，再运行 `archive_courses.py` 即可在自己本地合法拉取公开课程资源。
