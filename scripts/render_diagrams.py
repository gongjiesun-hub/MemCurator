#!/usr/bin/env python3
"""Render formal MemCurator architecture and flow diagrams to PNG with Pillow.

The drawings are composed in logical pixels and rendered at 2x, then downsampled
for clean edges. Each diagram is intentionally high-level and suitable for an
external README.
"""
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

SCALE = 2

FONT_CANDIDATES_BOLD = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
]
FONT_CANDIDATES_REG = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
    ("/System/Library/Fonts/STHeiti Light.ttc", 0),
]

WHITE = "#FFFFFF"
INK = "#0F172A"
MUTED = "#526074"
ARROW = "#64748B"
BORDER = "#CBD5E1"
SUBTLE_BORDER = "#DCE3EC"

BLUE = "#1D4ED8"
BLUE_T = "#F4F7FF"
BLUE_BORDER = "#C7D5F2"
TEAL = "#0F766E"
TEAL_T = "#F1FAF8"
TEAL_BORDER = "#B9DDD7"
VIOLET = "#5B21B6"
VIOLET_T = "#F7F4FF"
VIOLET_BORDER = "#D6C8F2"
AMBER = "#B45309"
AMBER_T = "#FFF9F0"
AMBER_BORDER = "#F0D6AF"
SLATE = "#334155"
SLATE_T = "#F7F9FC"
SLATE_BORDER = "#D3DCE8"

_FONT_CACHE: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path, index in candidates:
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, size * SCALE, index=index)
                _FONT_CACHE[key] = font
                return font
            except Exception:
                continue
    font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


class Diagram:
    def __init__(self, width: int, height: int, bg: str = WHITE):
        self.w = width
        self.h = height
        self.img = Image.new("RGB", (width * SCALE, height * SCALE), bg)
        self.d = ImageDraw.Draw(self.img)

    def _p(self, x: float, y: float) -> tuple[float, float]:
        return x * SCALE, y * SCALE

    def _box(self, x: float, y: float, w: float, h: float):
        return [x * SCALE, y * SCALE, (x + w) * SCALE, (y + h) * SCALE]

    def text(self, x, y, text, size=14, bold=False, color=INK, anchor="lm"):
        font = load_font(size, bold)
        px, py = self._p(x, y)
        self.d.text((px, py), text, font=font, fill=color, anchor=anchor)

    def text_width(self, text: str, size: int, bold: bool = False) -> float:
        font = load_font(size, bold)
        return self.d.textlength(text, font=font) / SCALE

    def wrap(self, text: str, max_width: float, size: int, bold: bool = False) -> list[str]:
        lines: list[str] = []
        for raw in str(text).split("\n"):
            if not raw:
                lines.append("")
                continue
            cur = ""
            for ch in raw:
                trial = cur + ch
                if self.text_width(trial, size, bold) <= max_width or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = ch
            if cur:
                lines.append(cur)
        return lines

    def rrect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        radius: float = 14,
        fill: str = WHITE,
        outline: str | None = None,
        width: float = 1.4,
        shadow: bool = False,
    ):
        if shadow:
            self.d.rounded_rectangle(
                self._box(x, y + 3, w, h),
                radius=radius * SCALE,
                fill="#EDF1F6",
            )
        self.d.rounded_rectangle(
            self._box(x, y, w, h),
            radius=radius * SCALE,
            fill=fill,
            outline=outline,
            width=max(1, round(width * SCALE)) if outline else 0,
        )

    def title_block(self, title: str, subtitle: str):
        self.text(self.w / 2, 46, title, size=34, bold=True, color=INK, anchor="mm")
        self.text(self.w / 2, 88, subtitle, size=16, color=MUTED, anchor="mm")

    def _arrowhead(self, p1, p2, color: str, size: float = 10):
        angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        left = (
            p2[0] - size * math.cos(angle - 0.42),
            p2[1] - size * math.sin(angle - 0.42),
        )
        right = (
            p2[0] - size * math.cos(angle + 0.42),
            p2[1] - size * math.sin(angle + 0.42),
        )
        self.d.polygon([self._p(*p2), self._p(*left), self._p(*right)], fill=color)

    def _dashed(self, p1, p2, color: str, width: float, dash: float = 7, gap: float = 5):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        dist = math.hypot(dx, dy)
        if dist == 0:
            return
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            end = min(pos + dash, dist)
            self.d.line(
                [
                    self._p(p1[0] + ux * pos, p1[1] + uy * pos),
                    self._p(p1[0] + ux * end, p1[1] + uy * end),
                ],
                fill=color,
                width=max(1, round(width * SCALE)),
            )
            pos += dash + gap

    def arrow(self, points, color: str = ARROW, width: float = 2.0, dashed: bool = False, head: bool = True):
        if len(points) < 2:
            return
        # shorten the final segment slightly so the line does not poke through the head
        pts = list(points)
        if head:
            x1, y1 = pts[-2]
            x2, y2 = pts[-1]
            dx, dy = x2 - x1, y2 - y1
            dist = math.hypot(dx, dy)
            if dist > 8:
                pts[-1] = (x2 - dx / dist * 6, y2 - dy / dist * 6)
        for a, b in zip(pts, pts[1:]):
            if dashed:
                self._dashed(a, b, color, width)
            else:
                self.d.line(
                    [self._p(*a), self._p(*b)],
                    fill=color,
                    width=max(1, round(width * SCALE)),
                )
        if head:
            self._arrowhead(points[-2], points[-1], color)

    def label(
        self,
        cx: float,
        cy: float,
        text: str,
        size: int = 13,
        color: str = MUTED,
        bg: str = WHITE,
        bold: bool = False,
        pad_x: float = 7,
        pad_y: float = 4,
    ):
        tw = self.text_width(text, size, bold)
        w = tw + pad_x * 2
        h = size + pad_y * 2
        self.d.rounded_rectangle(
            self._box(cx - w / 2, cy - h / 2, w, h),
            radius=h / 2 * SCALE,
            fill=bg,
        )
        self.text(cx, cy - 0.5, text, size=size, bold=bold, color=color, anchor="mm")

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        bodies: str | list[str] | None = None,
        accent: str = BLUE,
        fill: str = WHITE,
        border: str = SUBTLE_BORDER,
        title_size: int = 20,
        body_size: int = 14,
        shadow: bool = True,
        radius: float = 14,
    ):
        """Centered card with bold title and optional body line(s)."""
        self.rrect(x, y, w, h, radius=radius, fill=fill, outline=border, width=1.4, shadow=shadow)
        # thin accent rule on top-left inside the card for a formal visual cue
        if bodies is None:
            body_lines: list[str] = []
        elif isinstance(bodies, str):
            body_lines = self.wrap(bodies, w - 40, body_size)
        else:
            body_lines = []
            for b in bodies:
                body_lines.extend(self.wrap(b, w - 40, body_size))
        title_h = title_size + 6
        body_h = body_size + 8
        total = title_h + (6 + len(body_lines) * body_h if body_lines else 0)
        top = y + (h - total) / 2
        self.text(x + w / 2, top + title_h / 2, title, size=title_size, bold=True, color=accent, anchor="mm")
        for i, line in enumerate(body_lines):
            self.text(
                x + w / 2,
                top + title_h + 6 + i * body_h + body_h / 2,
                line,
                size=body_size,
                color=MUTED,
                anchor="mm",
            )

    def numbered_card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        num: int | str,
        title: str,
        bodies: str | list[str] | None = None,
        accent: str = BLUE,
        fill: str = WHITE,
        border: str = SUBTLE_BORDER,
        title_size: int = 19,
        body_size: int = 14,
        radius: float = 14,
        shadow: bool = True,
    ):
        """Left-aligned step card with a numbered circle."""
        self.rrect(x, y, w, h, radius=radius, fill=fill, outline=border, width=1.4, shadow=shadow)
        cx, cy = x + 34, y + h / 2
        self.d.ellipse(self._box(cx - 15, cy - 15, 30, 30), fill=accent)
        self.text(cx, cy - 0.5, str(num), size=14, bold=True, color=WHITE, anchor="mm")

        if bodies is None:
            raw_lines: list[str] = []
        elif isinstance(bodies, str):
            raw_lines = [bodies]
        else:
            raw_lines = list(bodies)
        max_w = w - (68 + 18)
        lines: list[str] = []
        for raw in raw_lines:
            lines.extend(self.wrap(raw, max_w, body_size))

        title_lh = title_size + 7
        body_lh = body_size + 7
        total = title_lh + (5 + len(lines) * body_lh if lines else 0)
        top = y + (h - total) / 2
        self.text(x + 68, top + title_lh / 2, title, size=title_size, bold=True, color=INK, anchor="lm")
        for i, line in enumerate(lines):
            self.text(
                x + 68,
                top + title_lh + 5 + i * body_lh + body_lh / 2,
                line,
                size=body_size,
                color=MUTED,
                anchor="lm",
            )

    def mini_card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        body: str,
        accent: str = AMBER,
        border: str = AMBER_BORDER,
        title_size: int = 15,
        body_size: int = 13,
    ):
        self.rrect(x, y, w, h, radius=11, fill=WHITE, outline=border, width=1.2)
        self.text(x + 16, y + 18, title, size=title_size, bold=True, color=accent, anchor="lm")
        lines = self.wrap(body, w - 32, body_size)
        line_h = body_size + 6
        top = y + 33
        for i, line in enumerate(lines[:3]):
            self.text(x + 16, top + i * line_h + line_h / 2, line, size=body_size, color=MUTED, anchor="lm")

    def save(self, path: Path):
        out = self.img.resize((self.w, self.h), Image.LANCZOS)
        out.save(path, "PNG", optimize=True)


def architecture():
    d = Diagram(1600, 1060)
    d.title_block("MemCurator 系统架构", "面向 AI Agent 的长期记忆服务")

    # Client
    d.rrect(640, 132, 320, 54, radius=27, fill=BLUE_T, outline=BLUE_BORDER, width=1.5)
    d.text(800, 159, "应用 / AI Agent", size=18, bold=True, color=INK, anchor="mm")
    d.arrow([(800, 186), (800, 218)])

    # Gateway
    d.card(
        320, 218, 960, 78,
        "API 网关",
        "统一入口 · 认证鉴权 · 幂等校验 · 限流与审计",
        accent=SLATE, fill=SLATE_T, border=SLATE_BORDER, title_size=21, body_size=14,
    )

    # Services
    d.arrow([(460, 296), (460, 346)])
    d.label(516, 320, "POST /v1/add", size=12, color=MUTED)
    d.arrow([(1140, 296), (1140, 346)])
    d.label(1064, 320, "POST /v1/search", size=12, color=MUTED)

    d.card(
        200, 346, 520, 158,
        "写入服务",
        ["内容清洗 · 证据落库", "同步索引 · 立即可检索", "异步抽取任务调度"],
        accent=BLUE, fill=BLUE_T, border=BLUE_BORDER, title_size=22, body_size=15,
    )
    d.card(
        880, 346, 520, 158,
        "召回服务",
        ["多路召回 · JEV 判定", "LLM 多跳 · 定向补查", "排序融合 · 预算控制"],
        accent=TEAL, fill=TEAL_T, border=TEAL_BORDER, title_size=22, body_size=15,
    )

    # Storage
    d.arrow([(460, 504), (460, 560)])
    d.label(546, 532, "写入证据与索引", size=12)
    d.arrow([(1140, 560), (1140, 504)])
    d.label(1064, 532, "检索记忆", size=12)

    sx, sy, sw, sh = 180, 560, 1240, 176
    d.rrect(sx, sy, sw, sh, radius=16, fill=VIOLET_T, outline=VIOLET_BORDER, width=1.5, shadow=True)
    d.text(800, sy + 30, "记忆库", size=23, bold=True, color=VIOLET, anchor="mm")
    # storage tag
    tag_w, tag_h = 186, 28
    tx, ty = sx + sw - tag_w - 24, sy + 17
    d.rrect(tx, ty, tag_w, tag_h, radius=14, fill=WHITE, outline=VIOLET_BORDER, width=1.1)
    d.text(tx + tag_w / 2, ty + tag_h / 2 - 0.5, "PostgreSQL + pgvector", size=12, bold=True, color=VIOLET, anchor="mm")

    chips = ["L1 证据", "L2 记忆与画像", "L3 片段摘要", "L4 主题状态", "L5 技能与经验"]
    start_x = sx + 40
    total_w = sw - 80
    gap = 14
    chip_w = (total_w - gap * (len(chips) - 1)) / len(chips)
    for i, label in enumerate(chips):
        cx = start_x + i * (chip_w + gap)
        d.rrect(cx, sy + 58, chip_w, 44, radius=10, fill=WHITE, outline=VIOLET_BORDER, width=1.1)
        d.text(cx + chip_w / 2, sy + 80, label, size=15, bold=True, color=INK, anchor="mm")
    d.text(800, sy + 132, "双时态 · 租户隔离 · 来源可信分级 · 反馈与审计", size=13, color=MUTED, anchor="mm")

    # Async layer
    d.card(
        180, 796, 580, 128,
        "异步处理（Worker）",
        ["L2 记忆抽取 · L3 片段摘要", "去重合并 · 冲突消解 · 衰减归档"],
        accent=BLUE, fill=WHITE, border=BLUE_BORDER, title_size=21, body_size=14,
    )
    d.card(
        840, 796, 580, 128,
        "夜间巩固（Dreaming）",
        ["跨会话归纳：L4 主题与状态", "L5 技能与经验（仅 work / coding）"],
        accent=VIOLET, fill=WHITE, border=VIOLET_BORDER, title_size=21, body_size=14,
    )

    # async dashed path from ingest to worker
    d.arrow([(200, 428), (128, 428), (128, 860), (180, 860)], dashed=True)
    d.label(128, 642, "异步任务", size=12, color=MUTED)

    # worker / dreaming to storage
    d.arrow([(370, 796), (370, 736)])
    d.label(468, 766, "写回 L2 / L3", size=12)
    d.arrow([(1130, 796), (1130, 736)])
    d.label(1258, 766, "读 L2 / L3 · 写 L4 / L5", size=12)

    # Infrastructure strip
    d.rrect(180, 968, 1240, 58, radius=12, fill=SLATE_T, outline=SUBTLE_BORDER, width=1.2)
    d.text(
        800, 997,
        "基础设施    Redis 任务队列  ·  LLM / Embedding 模型服务（OpenAI 兼容）  ·  审计与监控",
        size=14, color=MUTED, anchor="mm",
    )

    d.save(OUT / "architecture.png")


def write_flow():
    d = Diagram(1600, 900)
    d.title_block("写入流程", "原始证据同步写入并可立即检索；记忆抽取与治理在后台异步完成")

    left_x, panel_w, panel_y, panel_h = 90, 590, 140, 670
    right_x = 920
    header_h = 54
    card_x_off = 30
    card_w = panel_w - card_x_off * 2
    card_h = 84
    card_gap = 30
    first_y = 216

    # Panels
    for px, accent, border, tint, header in [
        (left_x, BLUE, BLUE_BORDER, BLUE_T, "同步阶段 · 请求内完成"),
        (right_x, TEAL, TEAL_BORDER, TEAL_T, "异步阶段 · 后台处理"),
    ]:
        d.rrect(px, panel_y, panel_w, panel_h, radius=18, fill=tint, outline=border, width=1.4)
        d.text(px + 28, panel_y + header_h / 2, header, size=18, bold=True, color=accent, anchor="lm")
        d.d.line(
            [d._p(px + 1, panel_y + header_h), d._p(px + panel_w - 1, panel_y + header_h)],
            fill=border, width=max(1, round(1.2 * SCALE)),
        )

    left_cards = [
        ("接收请求", "认证鉴权 · 幂等校验 · 参数检查"),
        ("内容清洗", "保留用户发言与助手最终回复，过滤无关内容"),
        ("写入 L1 证据", "原文、时间、来源与顺序号落库"),
        ("建立检索索引", "全文索引 + 向量索引"),
        ("返回响应", "写入完成即可被检索"),
    ]
    right_cards = [
        ("窗口聚合", "按会话与批次组织待处理对话"),
        ("L2 记忆抽取", "抽取事实、偏好、事件、计划与画像条目"),
        ("L3 片段摘要", "生成话题与任务摘要，补充上下文"),
        ("记忆治理", "去重合并 · 冲突消解 · 覆盖失效"),
        ("写入记忆库", "更新 L2 / L3 与用户画像视图"),
    ]

    for i, (title, body) in enumerate(left_cards):
        y = first_y + i * (card_h + card_gap)
        d.numbered_card(
            left_x + card_x_off, y, card_w, card_h, i + 1, title, body,
            accent=BLUE, fill=WHITE, border=SUBTLE_BORDER, title_size=18, body_size=13,
        )
        if i < len(left_cards) - 1:
            d.arrow([(left_x + panel_w / 2, y + card_h), (left_x + panel_w / 2, y + card_h + card_gap)], color="#7C8BA1")

    for i, (title, body) in enumerate(right_cards):
        y = first_y + i * (card_h + card_gap)
        d.numbered_card(
            right_x + card_x_off, y, card_w, card_h, i + 6, title, body,
            accent=TEAL, fill=WHITE, border=SUBTLE_BORDER, title_size=18, body_size=13,
        )
        if i < len(right_cards) - 1:
            d.arrow([(right_x + panel_w / 2, y + card_h), (right_x + panel_w / 2, y + card_h + card_gap)], color="#7C8BA1")

    # Async connector: after writing L1 evidence -> task queue -> background step 6
    card3_cy = first_y + 2 * (card_h + card_gap) + card_h / 2
    qx, qw, qh = 720, 140, 60
    qy = card3_cy - qh / 2
    d.arrow([(left_x + panel_w, card3_cy), (qx, card3_cy)], dashed=True)
    d.rrect(qx, qy, qw, qh, radius=12, fill=SLATE_T, outline=SLATE_BORDER, width=1.3)
    d.text(qx + qw / 2, qy + 21, "任务队列", size=15, bold=True, color=SLATE, anchor="mm")
    d.text(qx + qw / 2, qy + 41, "触发抽取窗口", size=12, color=MUTED, anchor="mm")

    first_right_cy = first_y + card_h / 2
    mid_x = 895
    d.arrow(
        [(qx + qw, card3_cy), (mid_x, card3_cy), (mid_x, first_right_cy), (right_x + card_x_off, first_right_cy)],
        dashed=True,
    )

    d.text(800, 860, "写入与检索解耦：同步路径保证可用性，异步路径提升记忆质量", size=13, color=MUTED, anchor="mm")
    d.save(OUT / "write-flow.png")


def recall_flow():
    d = Diagram(1600, 960)
    d.title_block("召回流程", "两阶段检索：JEV 前置判定，证据不足时由 LLM 规划多跳补查，单次最多 2 次决策请求")

    mx, mw = 250, 720
    cx = mx + mw / 2

    d.numbered_card(mx, 148, mw, 76, 1, "查询预处理", "空白归一化 · 多选选项拼接（可选）", accent=BLUE, title_size=19, body_size=14)
    d.arrow([(cx, 224), (cx, 256)])

    d.numbered_card(
        mx, 256, mw, 112, 2, "第一轮 · 多路召回",
        ["关键词检索 + 向量检索：L1 证据 / L2 记忆 / L3 片段摘要"],
        accent=BLUE, title_size=19, body_size=14,
    )
    d.arrow([(cx, 368), (cx, 400)])

    d.numbered_card(mx, 400, mw, 76, 3, "候选融合与重排", "RRF 取 Top 50，跨层去重并重排取 Top 15 送判定", accent=BLUE, title_size=19, body_size=14)
    d.arrow([(cx, 476), (cx, 508)])

    d.numbered_card(
        mx, 508, mw, 88, 4, "JEV 证据判定",
        "快速判断当前证据是否足以回答；充分则直接进入收口",
        accent=AMBER, fill=AMBER_T, border=AMBER_BORDER, title_size=19, body_size=14,
    )

    # Side panel: optional LLM multi-hop
    px, py, pw, ph = 1040, 430, 460, 388
    d.rrect(px, py, pw, ph, radius=18, fill=AMBER_T, outline=AMBER_BORDER, width=1.4)
    d.text(px + 28, py + 32, "5. 多跳补查（可选）", size=18, bold=True, color=AMBER, anchor="lm")
    d.text(px + 28, py + 58, "仅在 JEV 判定不足时触发，最多 1 次 LLM 请求", size=13, color=MUTED, anchor="lm")

    side_cards = [
        ("LLM 规划", "读取首轮 Top 15，合并锚点、关系与属性为 1 条查询"),
        ("定向检索", "仅检索 1 次：L1 / L2 各取 10，锚点校验并去重"),
        ("筛选与合并", "RRF 取 Top 5 补充候选，与首轮 15 条合并共 20 条"),
    ]
    sx, sw, sh, sgap = px + 30, pw - 60, 84, 16
    sy = py + 80
    for i, (title, body) in enumerate(side_cards):
        yy = sy + i * (sh + sgap)
        d.mini_card(sx, yy, sw, sh, title, body, accent=AMBER, border=AMBER_BORDER)
        if i < len(side_cards) - 1:
            d.arrow([(sx + sw / 2, yy + sh), (sx + sw / 2, yy + sh + sgap)], color=AMBER, width=1.8)

    # branch from JEV decision to side panel
    dec_cy = 508 + 44
    first_side_cy = sy + sh / 2
    path_x = 1005
    d.arrow([(mx + mw, dec_cy), (path_x, dec_cy), (path_x, first_side_cy), (sx, first_side_cy)], color=AMBER, dashed=True)
    d.label(1005, dec_cy - 22, "不足", size=13, color=AMBER, bold=True)

    # sufficient path skips LLM multi-hop
    d.arrow([(cx, 596), (cx, 660)])
    d.label(cx, 628, "充分", size=13, color=TEAL, bold=True)

    # merge back from side panel to filtering step
    last_side_cy = sy + 2 * (sh + sgap) + sh / 2
    step6_cy = 660 + 44
    merge_x = 1005
    d.arrow(
        [(sx, last_side_cy), (merge_x, last_side_cy), (merge_x, step6_cy), (mx + mw, step6_cy)],
        color=AMBER, dashed=True, width=1.8,
    )
    d.label(merge_x, last_side_cy - 26, "合并", size=13, color=AMBER, bold=True)

    d.numbered_card(
        mx, 660, mw, 88, 6, "过滤与重排",
        "跨层证据去重 · 时效与冲突过滤 · 相关性重排",
        accent=TEAL, fill=TEAL_T, border=TEAL_BORDER, title_size=19, body_size=14,
    )
    d.arrow([(cx, 748), (cx, 780)])

    d.numbered_card(
        mx, 780, mw, 106, 7, "预算控制与结果输出",
        ["按 Token 预算截断，返回排序后的 Top K 记忆", "附带证据与时间信息；证据不足时明确弃答"],
        accent=TEAL, fill=TEAL_T, border=TEAL_BORDER, title_size=19, body_size=14,
    )

    d.save(OUT / "recall-flow.png")


def dreaming_flow():
    d = Diagram(1600, 1060)
    d.title_block("夜间巩固（Dreaming）", "周期性跨会话归纳：基于 L2 / L3 产出 L4 主题与 L5 技能与经验")

    lx, lw = 200, 760
    cx = lx + lw / 2

    # Trigger
    d.card(
        lx, 146, lw, 76,
        "触发条件",
        "定时任务（默认每周） · 材料达到阈值 · 手动触发 · 按用户分片执行",
        accent=SLATE, fill=SLATE_T, border=SLATE_BORDER, title_size=18, body_size=13,
    )
    d.arrow([(cx, 222), (cx, 250)])

    # Input
    iy, ih = 250, 126
    d.rrect(lx, iy, lw, ih, radius=16, fill=BLUE_T, outline=BLUE_BORDER, width=1.5, shadow=True)
    d.text(cx, iy + 28, "输入材料（只读）", size=17, bold=True, color=BLUE, anchor="mm")
    inputs = ["L2 记忆与画像", "L3 片段摘要", "L4 已有主题"]
    gap = 16
    chip_w = (lw - 40 - gap * 2) / 3
    chip_h = 46
    cx0 = lx + 20
    for i, label in enumerate(inputs):
        x = cx0 + i * (chip_w + gap)
        d.rrect(x, iy + 52, chip_w, chip_h, radius=10, fill=WHITE, outline=BLUE_BORDER, width=1.1)
        d.text(x + chip_w / 2, iy + 52 + chip_h / 2, label, size=14, bold=True, color=INK, anchor="mm")
    d.arrow([(cx, iy + ih), (cx, 410)])

    # Processing steps
    steps = [
        ("跨会话聚合", "按主题、实体与时间线归并 L2 / L3 / 已有 L4 信息"),
        ("主题归纳（L4）", "归纳跨会话主题、进行中状态与时间线"),
        ("技能与经验归纳（L5）", "仅 work / coding 场景：提炼可复用做法、经验与适用条件"),
        ("复核与校验", "校验证据充分性、置信度、适用条件与可发布状态"),
        ("写回与审计", "更新 L4 / L5，保留来源引用与变更记录"),
    ]
    step_y0 = 410
    step_h = 78
    step_gap = 18
    for i, (title, body) in enumerate(steps):
        y = step_y0 + i * (step_h + step_gap)
        d.numbered_card(
            lx, y, lw, step_h, i + 1, title, body,
            accent=VIOLET, fill=WHITE, border=VIOLET_BORDER, title_size=18, body_size=13,
        )
        if i < len(steps) - 1:
            d.arrow([(cx, y + step_h), (cx, y + step_h + step_gap)], color="#7C8BA1")

    last_step_bottom = step_y0 + len(steps) * step_h + (len(steps) - 1) * step_gap

    # Output
    oy = 918
    d.arrow([(cx, last_step_bottom), (cx, oy)])
    d.card(
        200, oy, 1200, 76,
        "输出",
        "L4 主题与状态 · L5 技能与经验，写回记忆库并记录审计",
        accent=TEAL, fill=TEAL_T, border=TEAL_BORDER, title_size=18, body_size=14,
    )

    # Side panel: scope & constraints
    px, py, pw, ph = 1020, 146, 380, last_step_bottom - 146
    d.rrect(px, py, pw, ph, radius=18, fill=SLATE_T, outline=SLATE_BORDER, width=1.4)
    d.text(px + 28, py + 34, "范围与约束", size=18, bold=True, color=INK, anchor="lm")
    d.d.line(
        [d._p(px + 24, py + 60), d._p(px + pw - 24, py + 60)],
        fill=SUBTLE_BORDER, width=max(1, round(1.2 * SCALE)),
    )

    bullets = [
        "只读 L2 / L3 / 已有 L4，不修改 L1 原始证据",
        "不承担 L2 / L3 的日常抽取",
        "L5 仅面向 work / coding 场景",
        "技能与经验需至少 2 个独立片段作为证据",
        "证据不足不产出；产出可复核、可追溯",
        "按用户分片执行，不影响在线写入与召回",
    ]
    by = py + 84
    bullet_size = 14
    bullet_lh = 22
    for item in bullets:
        # bullet dot
        d.d.ellipse(d._box(px + 28, by + 7, 6, 6), fill=VIOLET)
        lines = d.wrap(item, pw - 72, bullet_size)
        for i, line in enumerate(lines):
            d.text(px + 46, by + i * bullet_lh + 10, line, size=bullet_size, color=MUTED, anchor="lm")
        by += len(lines) * bullet_lh + 20

    # Output levels inside side panel
    out_head_y = by + 22
    d.d.line(
        [d._p(px + 24, out_head_y - 8), d._p(px + pw - 24, out_head_y - 8)],
        fill=SUBTLE_BORDER, width=max(1, round(1.2 * SCALE)),
    )
    d.text(px + 28, out_head_y + 14, "产出层级", size=18, bold=True, color=INK, anchor="lm")
    oy1 = out_head_y + 40
    out_cards = [
        ("L4 主题与状态", "跨会话主题、进行中状态与时间线"),
        ("L5 技能与经验", "可复用做法、适用条件与反模式"),
    ]
    card_h_side = 88
    side_gap = 18
    for i, (title, body) in enumerate(out_cards):
        yy = oy1 + i * (card_h_side + side_gap)
        d.mini_card(
            px + 24, yy, pw - 48, card_h_side, title, body,
            accent=VIOLET if i == 0 else TEAL,
            border=VIOLET_BORDER if i == 0 else TEAL_BORDER,
            title_size=15, body_size=13,
        )

    # bottom note inside side panel, directly below the output cards
    note_h = 82
    note_y = oy1 + 2 * (card_h_side + side_gap) + 22
    d.rrect(px + 24, note_y, pw - 48, note_h, radius=12, fill=AMBER_T, outline=AMBER_BORDER, width=1.2)
    d.text(px + 44, note_y + 23, "执行原则", size=14, bold=True, color=AMBER, anchor="lm")
    note_lines = d.wrap("先 L4 后 L5；跨会话归并，不重新发明时间", pw - 88, 13)
    for i, line in enumerate(note_lines[:2]):
        d.text(px + 44, note_y + 47 + i * 19, line, size=13, color=MUTED, anchor="lm")

    d.save(OUT / "dreaming-flow.png")


if __name__ == "__main__":
    architecture()
    write_flow()
    recall_flow()
    dreaming_flow()
    for name in ("architecture.png", "write-flow.png", "recall-flow.png", "dreaming-flow.png"):
        p = OUT / name
        print(p, p.stat().st_size)
