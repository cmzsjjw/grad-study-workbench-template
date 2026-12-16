# `top-courses/` — 顶尖高校开放课程防失效本地资料库

本目录用于永久归档全球顶尖高校近 1–2 年开放的研究生核心课程大纲、一手课件（PDF / `.py` 讲义）、大作业指导书与配套实验代码仓库，作为生成 `study-docs/` 原创教材的**唯一权威信源底座**。

## 目录结构

- `sources.json`：声明式抓取配置文件（由 `sources.example.json` 改写生成，提交至 Git）。
- `manifest.json`：由 `python tools/archive_courses.py` 自动生成的下载审计日志（记录每份文件的源 URL、字节数与状态）。
- `syllabi/`：从高校官网解析出的结构化 Markdown 课程大纲、课表与阅读清单。
- `materials/`：本地下载的一手课件 PDF / 讲义源码 / 作业指导书（默认被 `.gitignore` 忽略，他人 `git clone` 后运行 `archive_courses.py` 即可自动重建）。
- `code-repos/`：克隆的官方教学与作业代码仓库（默认被 `.gitignore` 忽略）。
- `study-docs/`：基于一手资料生成的博士论文级原创中文教材（含 `00-文档生成蓝图与模块映射.md` 与各模块目录）。

## 快速命令

```bash
# 按 sources.json 一键抓取并归档全部课程资源
python tools/archive_courses.py all --config top-courses/sources.json --base-dir top-courses

# 补抓 manifest.json 中超时或失败的文件
python tools/archive_courses.py retry --base-dir top-courses
```
