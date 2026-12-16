#!/usr/bin/env python3
"""
diagram_kit.py — Publication-Grade Matplotlib Diagram Toolkit for Technical Textbooks

Solves three recurring pain points in AI-generated study materials:
  1. Ultra-tall Mermaid flowcharts that stretch and break across A4 PDF pages.
  2. Broken Chinese font glyphs or garbled minus signs across Windows/macOS/Linux.
  3. Unrendered ASCII math labels (like 'W_Q', 'd_k') inside diagrams.

Enforces:
  - CJK + Latin clean sans-serif font stack.
  - mathtext.fontset = 'stixsans' so every $W^Q$, $d_k$, $\\alpha_{i,j}$ renders crisply.
  - Cohesive low-saturation semantic palette with high-contrast borders.
  - Page-friendly aspect ratio warnings (height/width > 1.45 warns before saving).

Quick self-test:
  python tools/diagram_kit.py --demo demo_diagram.png
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

# Semantic color palette: (fill_bg, border_color)
PALETTE: dict[str, tuple[str, str]] = {
    "amber": ("#FEF3C7", "#D97706"),   # Attention / Core Logic / Routing
    "blue": ("#DBEAFE", "#2563EB"),    # Compute / FFN / Processing Engine
    "green": ("#D1FAE5", "#059669"),   # Norm / Storage / Cache / Valid State
    "pink": ("#FCE7F3", "#DB2777"),    # Input / Embedding / Client Request
    "purple": ("#EDE9FE", "#7C3AED"),  # Output / Prediction / Target
    "red": ("#FEE2E2", "#DC2626"),     # Bottleneck / Error / Security Risk
    "slate": ("#F1F5F9", "#64748B"),   # Neutral / Container / Baseline
    "teal": ("#CCFBF1", "#0D9488"),    # Protocol / Bridge / Middleware
}

C_BG = "#FFFFFF"
C_DARK = "#0F172A"
C_MUTED = "#475569"
C_ARROW = "#334155"

PREFERRED_CJK_FONTS = [
    "Microsoft YaHei",
    "PingFang SC",
    "Hiragino Sans GB",
    "Noto Sans CJK SC",
    "WenQuanYi Micro Hei",
    "SimHei",
    "DejaVu Sans",
]


def init_style(dpi: int = 220) -> list[str]:
    """Configure matplotlib for crisp Chinese + English + STIXSans math rendering."""
    available = {f.name for f in fm.fontManager.ttflist}
    chosen = [name for name in PREFERRED_CJK_FONTS if name in available]
    if "DejaVu Sans" not in chosen:
        chosen.append("DejaVu Sans")

    plt.rcParams["font.sans-serif"] = chosen
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["mathtext.fontset"] = "stixsans"
    plt.rcParams["figure.dpi"] = dpi
    plt.rcParams["savefig.dpi"] = dpi
    return chosen


def new_canvas(
    figsize: tuple[float, float] = (12.0, 6.2),
    xlim: tuple[float, float] = (0.0, 12.0),
    ylim: tuple[float, float] = (0.0, 6.2),
    title: str | None = None,
    subtitle: str | None = None,
    dpi: int = 220,
):
    """Create a clean single-axis white diagram canvas with optional title & subtitle."""
    init_style(dpi=dpi)
    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.patch.set_facecolor(C_BG)
    ax.set_facecolor(C_BG)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")

    if title or subtitle:
        fig_h = max(figsize[1], 2.5)
        title_y = 0.965
        gap_norm = 0.34 / fig_h
        if title:
            fig.suptitle(title, fontsize=13.5, fontweight="bold", color=C_DARK, y=title_y)
        if subtitle:
            sub_y = (title_y - gap_norm) if title else 0.94
            fig.text(0.5, sub_y, subtitle, ha="center", va="center", fontsize=9.6, color=C_MUTED)
        top_margin = max(0.72, (title_y - (gap_norm * 1.9 if subtitle else gap_norm * 1.1)))
        fig.subplots_adjust(top=top_margin, bottom=0.04, left=0.02, right=0.98)
    return fig, ax


def draw_group_frame(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str | None = None,
    bg: str = "#F8FAFC",
    bd: str = "#CBD5E1",
    label_color: str = C_DARK,
    rounding: float = 0.14,
    lw: float = 1.4,
    ls: str = "-",
    zorder: int = 1,
    fontsize: float = 9.8,
):
    """Draw a rounded container panel grouping related blocks."""
    frame = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.04,rounding_size={rounding}",
        facecolor=bg,
        edgecolor=bd,
        linewidth=lw,
        linestyle=ls,
        zorder=zorder,
    )
    ax.add_patch(frame)
    if label:
        ax.text(
            x + 0.18,
            y + h - 0.22,
            label,
            ha="left",
            va="top",
            fontsize=fontsize,
            fontweight="bold",
            color=label_color,
            zorder=zorder + 1,
        )
    return frame


def draw_box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    theme: str | None = None,
    bg: str | None = None,
    bd: str | None = None,
    fontsize: float = 9.5,
    fontweight: str = "bold",
    text_color: str = C_DARK,
    rounding: float = 0.08,
    lw: float = 1.6,
    zorder: int = 3,
    subtext: str | None = None,
    subsize: float = 7.8,
    ls: str = "-",
):
    """Draw a semantic rounded card with optional centered subtext (supports $...$ mathtext)."""
    if theme and theme in PALETTE:
        t_bg, t_bd = PALETTE[theme]
        bg = bg or t_bg
        bd = bd or t_bd
    bg = bg or PALETTE["slate"][0]
    bd = bd or PALETTE["slate"][1]

    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.02,rounding_size={rounding}",
        facecolor=bg,
        edgecolor=bd,
        linewidth=lw,
        linestyle=ls,
        zorder=zorder,
    )
    ax.add_patch(box)
    if subtext:
        ax.text(
            x + w / 2,
            y + h * 0.65,
            text,
            ha="center",
            va="center",
            fontsize=fontsize,
            fontweight=fontweight,
            color=text_color,
            zorder=zorder + 1,
        )
        ax.text(
            x + w / 2,
            y + h * 0.27,
            subtext,
            ha="center",
            va="center",
            fontsize=subsize,
            color=C_MUTED,
            zorder=zorder + 1,
        )
    else:
        ax.text(
            x + w / 2,
            y + h / 2,
            text,
            ha="center",
            va="center",
            fontsize=fontsize,
            fontweight=fontweight,
            color=text_color,
            zorder=zorder + 1,
        )
    return box


def draw_arrow(
    ax,
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: str = C_ARROW,
    lw: float = 1.6,
    style: str = "-|>",
    rad: float = 0.0,
    ls: str = "-",
    zorder: int = 4,
    ms: float = 12.0,
):
    """Draw a crisp vector arrow between two coordinates (rad != 0 curves the arrow)."""
    arr = FancyArrowPatch(
        p1,
        p2,
        arrowstyle=style,
        connectionstyle=f"arc3,rad={rad}",
        color=color,
        linewidth=lw,
        linestyle=ls,
        mutation_scale=ms,
        zorder=zorder,
    )
    ax.add_patch(arr)
    return arr


def draw_op_circle(
    ax,
    cx: float,
    cy: float,
    symbol: str = "+",
    r: float = 0.24,
    bg: str = "#FFFFFF",
    bd: str = "#7C3AED",
    tc: str = "#5B21B6",
    fontsize: float = 13.0,
    zorder: int = 5,
):
    """Draw a circular operator node (e.g., residual addition '+', elementwise product)."""
    circ = Circle((cx, cy), r, facecolor=bg, edgecolor=bd, linewidth=1.8, zorder=zorder)
    ax.add_patch(circ)
    ax.text(
        cx,
        cy,
        symbol,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold",
        color=tc,
        zorder=zorder + 1,
    )
    return circ


def draw_badge(
    ax,
    x: float,
    y: float,
    text: str,
    bg: str = "#FEF9C3",
    bd: str = "#CA8A04",
    tc: str = "#713F12",
    fontsize: float = 8.0,
    zorder: int = 6,
):
    """Draw a compact pill annotation badge."""
    return ax.text(
        x,
        y,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold",
        color=tc,
        zorder=zorder,
        bbox=dict(boxstyle="round,pad=0.22,rounding_size=0.18", facecolor=bg, edgecolor=bd, lw=1.0),
    )


def save_fig(fig, out_path: str | Path, dpi: int = 220, pad_inches: float = 0.16) -> Path:
    """Save figure tightly and warn if aspect ratio risks stretching across PDF pages."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = fig.get_size_inches()
    if h / max(w, 0.1) > 1.45:
        print(
            f"[WARN] Tall aspect ratio ({w:.1f}x{h:.1f}, H/W={h/w:.2f}) for {out.name}. "
            "Consider splitting into side-by-side panels for clean A4 PDF pagination."
        )
    fig.savefig(out, dpi=dpi, bbox_inches="tight", pad_inches=pad_inches, facecolor=C_BG)
    plt.close(fig)
    return out


def _build_demo(out_path: Path) -> Path:
    fig, ax = new_canvas(
        figsize=(11.5, 4.2),
        xlim=(0, 11.5),
        ylim=(0, 4.2),
        title=r"diagram_kit 自检示例：中文 + 数学公式 ($W^Q, d_k, \alpha_{i,j}$) 与语义色板",
        subtitle=r"确保所有架构图采用可控宽高比 + STIXSans 数学排版，零文字重叠",
    )
    draw_group_frame(ax, 0.25, 0.35, 11.0, 2.95, label="标准数据流与维度追踪示例", bg="#F8FAFC", bd="#94A3B8")
    draw_box(ax, 0.6, 1.15, 2.2, 1.25, "输入张量 $X$", subtext=r"形状 $(B, S, d_{\mathrm{model}})$", theme="pink")
    draw_box(ax, 3.55, 1.15, 2.5, 1.25, "线性投影 $Q = X W^Q$", subtext=r"$W^Q \in \mathbb{R}^{d \times d_k}$", theme="amber")
    draw_box(ax, 6.8, 1.15, 2.2, 1.25, "核心算子 / 模块", subtext=r"$\alpha_{i,j} = \mathrm{softmax}(\cdot)$", theme="blue")
    draw_box(ax, 9.6, 1.15, 1.35, 1.25, "输出 $Y$", subtext=r"$(B, S, d)$", theme="purple")

    draw_arrow(ax, (2.82, 1.78), (3.52, 1.78))
    draw_arrow(ax, (6.07, 1.78), (6.77, 1.78))
    draw_arrow(ax, (9.02, 1.78), (9.57, 1.78))
    draw_badge(ax, 5.75, 0.68, r"校验要点：字号清晰 · 箭头不穿字 · 公式无裸 ASCII (如 W_Q)")
    return save_fig(fig, out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Publication-grade diagram_kit self-test.")
    parser.add_argument("--demo", metavar="OUT_PNG", help="Render a demo PNG to verify fonts & mathtext.")
    args = parser.parse_args()
    fonts = init_style()
    print(f"Detected sans-serif font stack: {fonts}")
    if args.demo:
        saved = _build_demo(Path(args.demo))
        print(f"Demo diagram saved -> {saved.resolve()}")


if __name__ == "__main__":
    main()
