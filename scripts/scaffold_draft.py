#!/usr/bin/env python3
"""
scaffold_draft.py — 基于项目扫描结果，生成预填充的 TAD 草稿文件。

将 scan_context.py 能自动推断的字段（项目名、技术栈、日期等）填入模板，
减少 LLM 需要从零生成的内容，让架构师专注于业务逻辑和决策部分。

用法：
    # 先扫描，再生成草稿
    python scan_context.py <项目目录> > /tmp/context.md
    python scaffold_draft.py <项目目录> --output draft_tad.md

    # 或直接指定项目目录（内部自动扫描）
    python scaffold_draft.py <项目目录> --output draft_tad.md
"""

import sys
import re
import json
from pathlib import Path
from datetime import datetime

# 引入 scan_context 的扫描逻辑
sys.path.insert(0, str(Path(__file__).parent))
from scan_context import scan_project

SKILL_DIR = Path(__file__).parent.parent
TEMPLATE_PATH = SKILL_DIR / "assets" / "tad-template.md"


def build_tech_stack_table(data: dict) -> str:
    """根据扫描结果生成技术栈表格的预填充内容"""
    rows = []
    stack = set(data.get("tech_stack", []))
    deps = {}
    for fname, dep_list in data.get("dependencies", {}).items():
        for d in dep_list:
            deps[d.lower()] = d

    # 后端框架
    backend = "待填写"
    if "Python" in stack:
        if "fastapi" in deps:
            backend = "FastAPI"
        elif "django" in deps:
            backend = "Django"
        elif "flask" in deps:
            backend = "Flask"
        else:
            backend = "Python（框架待确认）"
    elif "Node.js" in stack:
        if "express" in deps:
            backend = "Express.js"
        elif "nestjs" in deps or "@nestjs/core" in deps:
            backend = "NestJS"
        else:
            backend = "Node.js（框架待确认）"
    elif "Go" in stack:
        backend = "Go（框架待确认）"
    elif "Java/Maven" in stack or "Java/Gradle" in stack:
        backend = "Java（框架待确认）"

    rows.append(f"| 后端框架 | {backend} | 待填写 | 待填写 |")

    # 前端框架
    frontend = "待填写"
    if "Node.js" in stack:
        if "vue" in deps or "@vue/core" in deps:
            frontend = "Vue 3"
        elif "react" in deps or "react-dom" in deps:
            frontend = "React"
        elif "angular" in deps or "@angular/core" in deps:
            frontend = "Angular"
        elif "next" in deps:
            frontend = "Next.js"
    if frontend != "待填写":
        rows.append(f"| 前端框架 | {frontend} | 待填写 | 待填写 |")

    # AI 相关
    ai_signals = data.get("ai_signals", [])
    if ai_signals:
        if "langchain" in ai_signals or "langgraph" in ai_signals:
            rows.append("| AI 编排框架 | LangChain/LangGraph | 待填写 | 待填写 |")
        if any(k in ai_signals for k in ["chromadb", "pinecone", "weaviate", "qdrant", "faiss"]):
            vdb = next(k for k in ["chromadb", "pinecone", "weaviate", "qdrant", "faiss"] if k in ai_signals)
            rows.append(f"| 向量数据库 | {vdb} | 待填写 | 待填写 |")
        if "openai" in ai_signals:
            rows.append("| LLM 提供商 | OpenAI | 待填写 | 待填写 |")
        elif "anthropic" in ai_signals:
            rows.append("| LLM 提供商 | Anthropic Claude | 待填写 | 待填写 |")

    # 基础设施
    if data.get("docker"):
        rows.append("| 容器化 | Docker | 待填写 | 待填写 |")
    if data.get("ci_cd"):
        ci = data["ci_cd"][0]
        rows.append(f"| CI/CD | {ci} | - | 待填写 |")

    if not rows:
        rows = ["| 后端框架 | 待填写 | 待填写 | 待填写 |"]

    header = "| 类别 | 选型 | 版本 | 选型理由 |\n|------|------|------|----------|"
    return header + "\n" + "\n".join(rows)


def build_ai_section_hint(data: dict) -> str:
    """为 AI 项目生成 AI 章节的提示注释"""
    if not data.get("is_ai_project"):
        return ""

    signals = data.get("ai_signals", [])
    hints = [
        f"\n> **自动检测**：项目包含 AI 依赖（{', '.join(signals[:5])}），",
        "> 以下 AI 架构章节为必填项，请根据实际情况填写。",
        "",
    ]
    return "\n".join(hints)


def scaffold(project_dir: Path, output_path: Path):
    if not TEMPLATE_PATH.exists():
        print(f"错误：模板文件不存在：{TEMPLATE_PATH}", file=sys.stderr)
        sys.exit(1)

    # 扫描项目
    print(f"正在扫描项目：{project_dir} ...", file=sys.stderr)
    data = scan_project(project_dir)

    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    # 替换可自动推断的字段
    today = datetime.now().strftime("%Y-%m-%d")
    replacements = {
        "[系统名称]":   data["project_name"],
        "[日期]":       today,
        "[作者]":       "待填写",
        "草稿 / 评审中 / 已批准": "草稿",
    }
    for old, new in replacements.items():
        template = template.replace(old, new)

    # 替换技术栈表格
    tech_table = build_tech_stack_table(data)
    template = re.sub(
        r'\| 类别 \| 选型 \| 版本 \| 选型理由 \|.*?(?=\n###|\n##|\Z)',
        tech_table + "\n",
        template,
        flags=re.DOTALL,
        count=1,
    )

    # 在 AI 章节前插入提示
    ai_hint = build_ai_section_hint(data)
    if ai_hint:
        template = template.replace(
            "## 5. AI 架构设计",
            ai_hint + "## 5. AI 架构设计",
        )

    # 在文档头部插入扫描摘要
    scan_summary = f"""<!--
  本草稿由 scaffold_draft.py 自动生成（{today}）
  项目：{data['project_name']}
  检测到的技术栈：{', '.join(set(data['tech_stack'])) or '未检测到'}
  AI 项目：{'是（' + ', '.join(data['ai_signals'][:3]) + '）' if data['is_ai_project'] else '否'}

  已自动填充：项目名称、日期、部分技术栈
  需要手动填写：业务目标、架构决策、性能需求、所有 [待填写] 项
-->

"""
    template = scan_summary + template

    output_path.write_text(template, encoding="utf-8")
    print(f"草稿已生成：{output_path}", file=sys.stderr)

    # 统计待填写项
    todo_count = template.count("待填写")
    placeholder_count = len(re.findall(r'\[.*?\]', template))
    print(f"待填写项：{todo_count} 处「待填写」，{placeholder_count} 处占位符", file=sys.stderr)
    print(f"\n下一步：将草稿文件交给 LLM 填充业务内容，或直接编辑。", file=sys.stderr)


def main():
    if len(sys.argv) < 2:
        print("用法：python scaffold_draft.py <项目目录> [--output <输出文件>]", file=sys.stderr)
        sys.exit(1)

    project_dir = Path(sys.argv[1])
    if not project_dir.is_dir():
        print(f"错误：目录不存在：{project_dir}", file=sys.stderr)
        sys.exit(1)

    # 解析 --output 参数
    output_path = Path("draft_tad.md")
    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        if idx + 1 < len(sys.argv):
            output_path = Path(sys.argv[idx + 1])

    scaffold(project_dir, output_path)


if __name__ == "__main__":
    main()
