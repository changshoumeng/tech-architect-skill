#!/usr/bin/env python3
"""
scan_context.py — 扫描项目目录，自动收集架构设计所需的上下文信息。

用法：
    python scan_context.py [项目目录]   # 默认扫描当前目录

输出：Markdown 格式的上下文摘要，可直接粘贴到对话中作为架构输入。
"""

import os
import sys
import json
import re
from pathlib import Path
from datetime import datetime


# ── 配置 ──────────────────────────────────────────────────────────────────────

# 依赖文件 → (语言/平台, 提取函数名)
DEPENDENCY_FILES = {
    "requirements.txt": ("Python", "_parse_requirements"),
    "pyproject.toml":   ("Python", "_parse_pyproject"),
    "package.json":     ("Node.js", "_parse_package_json"),
    "go.mod":           ("Go", "_parse_go_mod"),
    "pom.xml":          ("Java/Maven", "_parse_pom"),
    "build.gradle":     ("Java/Gradle", None),
    "Cargo.toml":       ("Rust", None),
    "composer.json":    ("PHP", None),
    "Gemfile":          ("Ruby", None),
}

# AI/LLM 相关关键词（用于判断是否为 AI 项目）
AI_KEYWORDS = [
    "openai", "anthropic", "langchain", "langgraph", "llamaindex", "llama_index",
    "transformers", "huggingface", "chromadb", "pinecone", "weaviate", "qdrant",
    "faiss", "sentence_transformers", "tiktoken", "litellm", "ollama",
    "agentkit", "autogen", "crewai", "semantic_kernel",
]

# 架构相关文件模式
ARCH_DOC_PATTERNS = ["*arch*", "*design*", "*architecture*", "*technical*", "*spec*", "*adr*"]

# 忽略的目录
IGNORE_DIRS = {
    ".git", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env",
    ".env", "dist", "build", "target", ".idea", ".vscode", "coverage",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
}

MAX_README_CHARS = 2000
MAX_FILE_CHARS = 500


# ── 解析器 ────────────────────────────────────────────────────────────────────

def _parse_requirements(content: str) -> list[str]:
    deps = []
    for line in content.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            pkg = re.split(r"[>=<!~\[]", line)[0].strip()
            if pkg:
                deps.append(pkg)
    return deps[:30]


def _parse_pyproject(content: str) -> list[str]:
    deps = []
    in_deps = False
    for line in content.splitlines():
        if re.search(r'^\[.*dependencies', line):
            in_deps = True
            continue
        if in_deps and line.startswith("["):
            in_deps = False
        if in_deps:
            m = re.match(r'\s*"?([a-zA-Z0-9_\-]+)', line)
            if m:
                deps.append(m.group(1))
    return deps[:30]


def _parse_package_json(content: str) -> list[str]:
    try:
        data = json.loads(content)
        deps = list(data.get("dependencies", {}).keys())
        deps += list(data.get("devDependencies", {}).keys())
        return deps[:30]
    except Exception:
        return []


def _parse_go_mod(content: str) -> list[str]:
    deps = []
    for line in content.splitlines():
        m = re.match(r'\s+([^\s]+)\s+v', line)
        if m:
            deps.append(m.group(1).split("/")[-1])
    return deps[:30]


def _parse_pom(content: str) -> list[str]:
    return re.findall(r'<artifactId>([^<]+)</artifactId>', content)[:20]


# ── 扫描函数 ──────────────────────────────────────────────────────────────────

def scan_project(root: Path) -> dict:
    result = {
        "project_name": root.resolve().name or Path.cwd().name,
        "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "readme": None,
        "tech_stack": [],
        "dependencies": {},
        "is_ai_project": False,
        "ai_signals": [],
        "ci_cd": [],
        "docker": False,
        "existing_arch_docs": [],
        "source_stats": {},
        "env_vars_hint": [],
        "config_files": [],
    }

    # README
    for name in ["README.md", "README.rst", "README.txt", "readme.md"]:
        p = root / name
        if p.exists():
            text = p.read_text(errors="ignore")[:MAX_README_CHARS]
            result["readme"] = text
            break

    # 依赖文件
    all_deps: list[str] = []
    for fname, (lang, parser_name) in DEPENDENCY_FILES.items():
        p = root / fname
        if p.exists():
            result["tech_stack"].append(lang)
            content = p.read_text(errors="ignore")
            if parser_name:
                parser = globals()[parser_name]
                deps = parser(content)
                result["dependencies"][fname] = deps
                all_deps.extend(deps)
            else:
                result["dependencies"][fname] = ["(检测到，未深度解析)"]

    # AI 信号检测
    all_dep_str = " ".join(all_deps).lower()
    for kw in AI_KEYWORDS:
        if kw in all_dep_str:
            result["ai_signals"].append(kw)
    if result["ai_signals"]:
        result["is_ai_project"] = True

    # Docker / CI
    if (root / "Dockerfile").exists() or (root / "docker-compose.yml").exists():
        result["docker"] = True
    for ci_path in [".github/workflows", ".gitlab-ci.yml", "Jenkinsfile", ".circleci"]:
        if (root / ci_path).exists():
            result["ci_cd"].append(ci_path)

    # 现有架构文档
    for pattern in ARCH_DOC_PATTERNS:
        for p in root.rglob(pattern + ".md"):
            if not any(d in p.parts for d in IGNORE_DIRS):
                result["existing_arch_docs"].append(str(p.relative_to(root)))

    # 源码统计
    ext_count: dict[str, int] = {}
    for p in root.rglob("*"):
        if p.is_file() and not any(d in p.parts for d in IGNORE_DIRS):
            ext = p.suffix.lower()
            if ext in {".py", ".js", ".ts", ".go", ".java", ".rs", ".rb", ".php", ".cs"}:
                ext_count[ext] = ext_count.get(ext, 0) + 1
    result["source_stats"] = dict(sorted(ext_count.items(), key=lambda x: -x[1])[:8])

    # .env 示例文件（提示环境变量）
    for name in [".env.example", ".env.sample", ".env.template"]:
        p = root / name
        if p.exists():
            lines = [l.split("=")[0].strip() for l in p.read_text(errors="ignore").splitlines()
                     if l.strip() and not l.startswith("#")]
            result["env_vars_hint"] = lines[:20]
            break

    # 配置文件
    for name in ["config.yaml", "config.yml", "config.json", "settings.py", "app.config.js"]:
        if (root / name).exists():
            result["config_files"].append(name)

    return result


# ── 格式化输出 ────────────────────────────────────────────────────────────────

def format_report(data: dict) -> str:
    lines = [
        f"# 项目上下文扫描报告",
        f"",
        f"**项目名称**：{data['project_name']}",
        f"**扫描时间**：{data['scan_time']}",
        f"",
    ]

    # README 摘要
    if data["readme"]:
        lines += [
            "## README 摘要",
            "",
            "```",
            data["readme"][:800].strip(),
            "```" if len(data["readme"]) <= 800 else f"...(已截断，共 {len(data['readme'])} 字符)",
            "",
        ]

    # 技术栈
    if data["tech_stack"]:
        lines += [
            "## 检测到的技术栈",
            "",
            "- " + "\n- ".join(set(data["tech_stack"])),
            "",
        ]

    # 源码统计
    if data["source_stats"]:
        lines += ["## 源码文件统计", ""]
        for ext, count in data["source_stats"].items():
            lines.append(f"- `{ext}`: {count} 个文件")
        lines.append("")

    # 依赖
    if data["dependencies"]:
        lines += ["## 主要依赖", ""]
        for fname, deps in data["dependencies"].items():
            if deps:
                lines.append(f"**{fname}**：{', '.join(deps[:15])}")
        lines.append("")

    # AI 信号
    if data["is_ai_project"]:
        lines += [
            "## ⚡ AI 项目信号",
            "",
            f"检测到 AI/LLM 相关依赖：**{', '.join(data['ai_signals'])}**",
            "",
            "> 建议在架构设计中完整填写「AI 架构设计」章节（第5章）",
            "",
        ]
    else:
        lines += [
            "## AI 组件",
            "",
            "未检测到明显的 AI/LLM 依赖。如果项目包含 AI 功能，请在信息收集时说明。",
            "",
        ]

    # 基础设施
    infra = []
    if data["docker"]:
        infra.append("Docker/docker-compose")
    infra.extend(data["ci_cd"])
    if infra:
        lines += ["## 基础设施", "", "- " + "\n- ".join(infra), ""]

    # 现有架构文档
    if data["existing_arch_docs"]:
        lines += [
            "## 现有架构/设计文档",
            "",
            "以下文件可能包含已有的架构信息，建议先阅读：",
            "",
        ]
        for doc in data["existing_arch_docs"][:10]:
            lines.append(f"- `{doc}`")
        lines.append("")

    # 环境变量提示
    if data["env_vars_hint"]:
        lines += [
            "## 环境变量（来自 .env.example）",
            "",
            "```",
            "\n".join(data["env_vars_hint"]),
            "```",
            "",
        ]

    lines += [
        "---",
        "",
        "**使用说明**：将以上信息作为架构设计的已知输入，跳过可自动推断的问题，",
        "重点补充：业务目标、性能要求、团队约束、非功能性需求等无法从代码推断的信息。",
    ]

    return "\n".join(lines)


# ── 入口 ──────────────────────────────────────────────────────────────────────

def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    if not root.is_dir():
        print(f"错误：目录不存在：{root}", file=sys.stderr)
        sys.exit(1)

    data = scan_project(root)
    print(format_report(data))


if __name__ == "__main__":
    main()
