#!/usr/bin/env python3
"""Render MemCurator architecture and flow diagrams to PNG with Pillow."""
from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
]

BG = "#F8FAFC"
INK = "#0F172A"
MUTED = "#475569"
ARROW = "#64748B"
BORDER = "#CBD5E1"

BLUE = "#2563EB"
BLUE_BG = "#EFF6FF"
GREEN = "#059669"
GREEN_BG = "#ECFDF5"
ORANGE = "#EA580C"
ORANGE_BG = "#FFF7ED"
PURPLE = "#7C3AED"
PURPLE_BG = "#F5F3FF"
GRAY = "#64748B"
GRAY_BG = "#F1F5F9"


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size, index=0)
            except Exception:
                continue
    return ImageFont.load_default()


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont):
    box = draw.multiline_textbbox((0, 0), text, font=font, spacing=6)
    return box[2] - box[0], box[3] - box[1]


def wrap_text(draw, text: str, font, max_width: int):
    lines = []
    for raw in text.split("\n"):
        if not raw:
            lines.append("")
            continue
        cur = ""
        for ch in raw:
            trial = cur + ch
            w, _ = text_size(draw, trial, font)
            if w <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    return lines


def draw_box(
    draw,
    x,
    y,
    w,
    h,
    title,
    body="",
    color=BLUE,
    bg=BLUE_BG,
    title_size=31,
    body_size=23,
    align="center",
):
    # soft shadow
    draw.rounded_rectangle([x + 4, y + 6, x + w + 4, y + h + 6], radius=18, fill="#E2E8F0")
    draw.rounded_rectangle([x, y, x + w, y + h], radius=18, fill=bg, outline=color, width=3)

    tf = load_font(title_size)
    bf = load_font(body_size)
    tw, th = text_size(draw, title, tf)
    title_y = y + (h - th) / 2 if not body else y + 14
    draw.text((x + w / 2, title_y), title, font=tf, fill=INK, anchor="ma")

    if body:
        body_top = y + 14 + th + 8
        lines = wrap_text(draw, body, bf, w - 36)
        line_h = text_size(draw, "国", bf)[1] + 6
        if align == "left":
            cx = x + 22
            anchor = "la"
        else:
            cx = x + w / 2
            anchor = "ma"
        for i, line in enumerate(lines):
            draw.text((cx, body_top + i * line_h), line, font=bf, fill=MUTED, anchor=anchor)


def arrowhead(draw, p1, p2, color=ARROW, size=13):
    angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    left = (p2[0] - size * math.cos(angle - 0.42), p2[1] - size * math.sin(angle - 0.42))
    right = (p2[0] - size * math.cos(angle + 0.42), p2[1] - size * math.sin(angle + 0.42))
    draw.polygon([p2, left, right], fill=color)


def dashed_segment(draw, p1, p2, color=ARROW, width=3, dash=9, gap=6):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        end = min(pos + dash, dist)
        draw.line(
            [(p1[0] + ux * pos, p1[1] + uy * pos), (p1[0] + ux * end, p1[1] + uy * end)],
            fill=color,
            width=width,
        )
        pos += dash + gap


def polyline(draw, points, color=ARROW, width=3, dashed=False, label=None, label_pos=None):
    for a, b in zip(points, points[1:]):
        if dashed:
            dashed_segment(draw, a, b, color, width)
        else:
            draw.line([a, b], fill=color, width=width)
    if len(points) >= 2:
        arrowhead(draw, points[-2], points[-1], color)
    if label:
        lx, ly = label_pos if label_pos else (
            (points[0][0] + points[-1][0]) / 2,
            (points[0][1] + points[-1][1]) / 2 - 14,
        )
        draw.text((lx, ly), label, font=load_font(20), fill=MUTED, anchor="mm")


def title_block(draw, w, title, subtitle):
    draw.text((w / 2, 46), title, font=load_font(50), fill=INK, anchor="ma")
    draw.text((w / 2, 108), subtitle, font=load_font(25), fill=MUTED, anchor="ma")


def architecture():
    W, H = 1800, 1450
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title_block(d, W, "MemCurator 整体架构", "面向 AI Agent 的长期记忆服务")

    # user
    draw_box(d, 650, 170, 500, 88, "用户 / 智能体", color=BLUE, bg=BLUE_BG, title_size=34)

    # interface
    draw_box(
        d, 300, 310, 1200, 120,
        "接口层",
        "身份校验 · 重复提交保护 · 清洗 · 限流 · 调用链",
        color=GRAY, bg=GRAY_BG, title_size=32, body_size=24,
    )

    # services
    draw_box(
        d, 240, 500, 600, 230,
        "写入服务",
        "清洗 → 证据层\n同步索引（立即可搜）\n抽取批次 + 异步任务",
        color=BLUE, bg=BLUE_BG,
    )
    draw_box(
        d, 960, 500, 600, 230,
        "召回服务",
        "改写 → 第一轮多路\n可选多跳（证据判定）\n融合 / 过滤 / 重排 / 弃答",
        color=GREEN, bg=GREEN_BG,
    )

    # memory store
    draw_box(
        d, 240, 800, 1320, 210,
        "记忆库（关系数据库 + 向量索引）",
        "证据层 · 记忆层（含画像） · 片段摘要层 · 主题状态层\n技能与经验层 · 关系边 · 反馈 · 审计",
        color=PURPLE, bg=PURPLE_BG, title_size=33, body_size=25,
    )

    # bottom row
    draw_box(
        d, 240, 1120, 400, 140,
        "任务队列",
        "触发 / 缓存",
        color=ORANGE, bg=ORANGE_BG, title_size=31, body_size=23,
    )
    draw_box(
        d, 720, 1120, 440, 150,
        "后台处理",
        "异步：抽取 / 画像 / 摘要 / 去重 / 归档\nDreaming：读 L2-L3 → 产出 L4/L5",
        color=ORANGE, bg=ORANGE_BG, title_size=31, body_size=19,
    )
    draw_box(
        d, 1240, 1120, 360, 140,
        "大模型 / 向量模型",
        "配置在 .env 文件",
        color=GRAY, bg=GRAY_BG, title_size=29, body_size=22,
    )

    # arrows
    polyline(d, [(900, 258), (900, 310)], label="写入 / 召回")
    polyline(d, [(600, 430), (600, 465), (540, 465), (540, 500)], label="写入")
    polyline(d, [(1200, 430), (1200, 465), (1260, 465), (1260, 500)], label="召回")
    polyline(d, [(540, 730), (540, 800)], label="写证据 / 索引")
    polyline(d, [(1260, 730), (1260, 800)], label="读记忆")

    # async route around the left side of DB
    polyline(
        d,
        [(240, 610), (180, 610), (180, 1190), (240, 1190)],
        label="异步任务",
        label_pos=(185, 900),
        dashed=True,
    )
    polyline(d, [(640, 1190), (720, 1190)], label="取任务")
    polyline(d, [(1160, 1190), (1240, 1190)], label="调用")
    polyline(d, [(940, 1120), (940, 1010)], label="写回", dashed=True)

    # legend
    d.text((90, 1340), "同步：写入后可立即检索    异步：抽取、去重、归档", font=load_font(21), fill=MUTED)
    img.save(OUT / "architecture.png", "PNG")


def write_flow():
    W, H = 1500, 1430
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title_block(d, W, "写入流程（Add）", "只保留有效对话，治理放到后台")

    cx, bw = 750, 600
    x = cx - bw / 2

    draw_box(d, x, 150, bw, 80, "1. 身份校验 + 重复提交保护", color=GRAY, bg=GRAY_BG)
    draw_box(d, x, 280, bw, 80, "2. 清洗：只留用户发言 + 助手最终回复", color=BLUE, bg=BLUE_BG)
    draw_box(d, x, 410, bw, 90, "3. 写证据层（原文 / 时间 / 来源 / 顺序号）", color=BLUE, bg=BLUE_BG)

    # branch
    draw_box(d, 220, 555, 420, 100, "4a 同步索引", "关键词 + 语义", color=GREEN, bg=GREEN_BG)
    draw_box(d, 860, 555, 420, 100, "4b 创建抽取批次", "+ 异步任务", color=ORANGE, bg=ORANGE_BG)
    draw_box(d, 220, 715, 200, 70, "立即可搜", color=GREEN, bg=GREEN_BG, title_size=24)

    draw_box(d, x, 715, bw, 90, "5. 原子记忆抽取（L2，证据校验）", color=PURPLE, bg=PURPLE_BG, title_size=28)
    draw_box(d, x, 855, bw, 80, "6. 画像条目追加（L2）", color=PURPLE, bg=PURPLE_BG)
    draw_box(d, x, 985, bw, 80, "7. 片段摘要生成（L3）", color=PURPLE, bg=PURPLE_BG)
    draw_box(d, x, 1115, bw, 80, "8. 去重 / 冲突 / 覆盖失效", color=ORANGE, bg=ORANGE_BG)
    draw_box(d, x, 1245, bw, 80, "9. 写记忆库", color=BLUE, bg=BLUE_BG)

    polyline(d, [(750, 230), (750, 280)])
    polyline(d, [(750, 360), (750, 410)])
    polyline(d, [(750, 500), (430, 500), (430, 555)], label="同步")
    polyline(d, [(750, 500), (1070, 500), (1070, 555)], label="异步")
    polyline(d, [(430, 655), (320, 715)])
    polyline(d, [(1070, 655), (1070, 680), (750, 680), (750, 715)])
    polyline(d, [(750, 805), (750, 855)])
    polyline(d, [(750, 935), (750, 985)])
    polyline(d, [(750, 1065), (750, 1115)])
    polyline(d, [(750, 1195), (750, 1245)])

    d.text((90, 1360), "同步保证写入后可立即检索；异步负责抽取、去重与归档。", font=load_font(22), fill=MUTED)
    img.save(OUT / "write-flow.png", "PNG")


def recall_flow():
    W, H = 1800, 1850
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title_block(d, W, "召回流程（Search）", "先广撒网，再顺藤摸瓜，最后只给前 K 条")

    cx, bw = 760, 620
    x = cx - bw / 2

    draw_box(d, x, 150, bw, 80, "1. 改写：指代消解 / 时间归一化 / 关键词", color=BLUE, bg=BLUE_BG)
    draw_box(
        d, x, 280, bw, 300,
        "2. 第一轮：七路并行",
        "① 原文片段（关键词 + 语义）\n② 精确事实查询\n③ 画像（L2）\n④ 记忆 / 片段 / 主题 / 技能与经验\n⑤ 标签与实体\n⑥ 关系一跳\n⑦ 最近会话",
        color=BLUE, bg=BLUE_BG, align="left", title_size=29, body_size=21,
    )
    draw_box(d, x, 630, bw, 70, "3. 候选池一", color=BLUE, bg=BLUE_BG, title_size=28)
    draw_box(d, x, 750, bw, 90, "证据够吗？", color=ORANGE, bg=ORANGE_BG, title_size=30)

    # optional side panel
    px, pw = 1280, 430
    d.rounded_rectangle([px, 740, px + pw, 1260], radius=20, fill="#FFFBF5", outline=ORANGE, width=3)
    d.text((px + pw / 2, 770), "可选：缺什么补什么", font=load_font(27), fill=ORANGE, anchor="ma")
    draw_box(d, px + 20, 820, pw - 40, 78, "决策：缺什么 / 下一跳", color=ORANGE, bg=ORANGE_BG, title_size=22)
    draw_box(d, px + 20, 930, pw - 40, 78, "构造缺失 B 的查询", color=ORANGE, bg=ORANGE_BG, title_size=24)
    draw_box(d, px + 20, 1040, pw - 40, 78, "定向搜 B → 候选池二", color=ORANGE, bg=ORANGE_BG, title_size=24)
    draw_box(d, px + 20, 1150, pw - 40, 78, "关联校验 + 合并", color=ORANGE, bg=ORANGE_BG, title_size=24)

    draw_box(d, x, 1140, bw, 80, "5. 排名融合 → 去重 → 时间/冲突/信任过滤", color=GREEN, bg=GREEN_BG, title_size=27)
    draw_box(d, x, 1270, bw, 80, "6. 重排 → 多样性 → 预算/截断", color=GREEN, bg=GREEN_BG, title_size=27)
    draw_box(d, x, 1400, bw, 80, "7. 证据够？", color=GREEN, bg=GREEN_BG, title_size=28)
    draw_box(d, 1280, 1400, 400, 80, "弃答：没有相关记忆", color=GRAY, bg=GRAY_BG, title_size=25)
    draw_box(d, x, 1540, bw, 90, "8. 前 K 条：内容 + 证据 + 绝对时间", color=GREEN, bg=GREEN_BG, title_size=27)

    polyline(d, [(760, 230), (760, 280)])
    polyline(d, [(760, 580), (760, 630)])
    polyline(d, [(760, 700), (760, 750)])
    polyline(d, [(760, 840), (760, 1140)], label="够：直接融合", label_pos=(520, 990))
    polyline(d, [(1060, 795), (1280, 860)], label="不够：补 B", label_pos=(1170, 810))
    polyline(d, [(1495, 898), (1495, 930)])
    polyline(d, [(1495, 1008), (1495, 1040)])
    polyline(d, [(1495, 1118), (1495, 1150)])
    polyline(d, [(1300, 1189), (1070, 1189)], label="合并", label_pos=(1185, 1165))
    polyline(d, [(760, 1220), (760, 1270)])
    polyline(d, [(760, 1350), (760, 1400)])
    polyline(d, [(760, 1480), (760, 1540)], label="是")
    polyline(d, [(1060, 1440), (1280, 1440)], label="否")

    d.text((90, 1770), "第一轮七路同时找；第二轮只在需要时开；最后只给排序后的前 K 条。", font=load_font(22), fill=MUTED)
    img.save(OUT / "recall-flow.png", "PNG")


def dreaming_flow():
    W, H = 1500, 1450
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title_block(d, W, "夜间巩固（Dreaming）", "不是日常抽取，是跨会话、跨时间的归纳")

    x, bw = 450, 640
    draw_box(d, x, 150, bw, 80, "触发：定时（每周）/ 材料足够 / 手动（按用户分片）", color=GRAY, bg=GRAY_BG, title_size=20)
    draw_box(
        d, x, 270, bw, 80,
        "输入（只读）：L2 记忆（含画像） + L3 片段摘要 + 已有 L4 主题",
        color=BLUE, bg=BLUE_BG, title_size=20,
    )

    draw_box(d, x, 400, bw, 80, "1. 跨会话聚类", "读 L2 / L3，按主题、实体、时间聚合", color=PURPLE, bg=PURPLE_BG, title_size=27)
    draw_box(d, x, 525, bw, 80, "2. 主题归纳 → L4", "跨会话主题 / 状态 / 时间线", color=GREEN, bg=GREEN_BG, title_size=27)
    draw_box(d, x, 650, bw, 80, "3. 技能与经验归纳 → L5（work/coding）", "技能 / 经验 / 反模式 / 适用条件（证据 ≥2）", color=GREEN, bg=GREEN_BG, title_size=23, body_size=21)
    draw_box(d, x, 775, bw, 80, "4. 信念演化", "跨时间覆盖链 / 冲突消解 / 旧值失效", color=PURPLE, bg=PURPLE_BG, title_size=27)
    draw_box(d, x, 900, bw, 80, "5. 跨域关联", "主题 / 实体碰撞，建立跨主题链接", color=BLUE, bg=BLUE_BG, title_size=27)
    draw_box(d, x, 1025, bw, 80, "6. 复核", "证据 / 适用条件 / 置信度 / 是否可发布", color=ORANGE, bg=ORANGE_BG, title_size=27)
    draw_box(d, x, 1150, bw, 80, "7. 写回 L4 / L5 + 审计", color=ORANGE, bg=ORANGE_BG, title_size=27)

    # side principles
    d.rounded_rectangle([1140, 390, 1460, 1250], radius=18, fill="#F8FAFC", outline=BORDER, width=2)
    d.text((1300, 420), "原则", font=load_font(24), fill=INK, anchor="ma")
    principles = [
        "不是日常抽取",
        "L2/L3 只读，不重写",
        "证据不足不产出",
        "L5 技能与经验仅 work/coding，需 ≥2 片段",
        "产出可复核、可回滚",
    ]
    py = 465
    pf = load_font(21)
    for item in principles:
        lines = wrap_text(d, "· " + item, pf, 280)
        for line in lines:
            d.text((1160, py), line, font=pf, fill=MUTED, anchor="la")
            py += 32
        py += 22

    polyline(d, [(770, 230), (770, 270)])
    polyline(d, [(770, 350), (770, 400)])
    for y1, y2 in [(480, 525), (605, 650), (730, 775), (855, 900), (980, 1025), (1105, 1150)]:
        polyline(d, [(770, y1), (770, y2)])

    d.text((70, 1340), "L4 主题通用；L5 技能与经验仅 work/coding；均由定时任务按用户分片触发。L2/L3 抽取不属于 Dreaming。", font=load_font(19), fill=MUTED)
    img.save(OUT / "dreaming-flow.png", "PNG")


if __name__ == "__main__":
    architecture()
    write_flow()
    recall_flow()
    dreaming_flow()
    for name in ("architecture.png", "write-flow.png", "recall-flow.png", "dreaming-flow.png"):
        p = OUT / name
        print(p, p.stat().st_size)
