#!/usr/bin/env python3
"""
validate_doc.py — 对技术架构文档进行形式化验证。

检查文档的结构完整性、内容充实度、架构图数量等，
输出通过/失败的检查清单和建议修正项。

用法：
    python validate_doc.py <文档路径.md>
    python validate_doc.py <文档路径.md> --json   # 输出 JSON 格式（供程序消费）
"""

import sys
import re
import json
from pathlib import Path
from dataclasses import dataclass, field


# ── 数据结构 ──────────────────────────────────────────────────────────────────

@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str
    severity: str  # "error" | "warning" | "info"


@dataclass
class ValidationReport:
    doc_path: str
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def errors(self):
        return [c for c in self.checks if not c.passed and c.severity == "error"]

    @property
    def warnings(self):
        return [c for c in self.checks if not c.passed and c.severity == "warning"]

    @property
    def passed_count(self):
        return sum(1 for c in self.checks if c.passed)

    @property
    def total_count(self):
        return len(self.checks)

    @property
    def score_deduction(self):
        """估算扣分（供参考，实际评分由 LLM 执行）"""
        deduction = 0
        for c in self.checks:
            if not c.passed:
                if c.severity == "error":
                    deduction += 5
                elif c.severity == "warning":
                    deduction += 2
        return deduction


# ── 检查规则 ──────────────────────────────────────────────────────────────────

# 必须存在的章节标题（正则，忽略大小写）
REQUIRED_SECTIONS = [
    (r"执行摘要|executive summary",          "执行摘要",     "error"),
    (r"背景.*目标|目标.*背景|background",     "背景与目标",   "error"),
    (r"系统上下文|system context",            "系统上下文",   "error"),
    (r"架构设计|architecture design",         "架构设计",     "error"),
    (r"技术选型|tech.*stack|technology",      "技术选型",     "error"),
    (r"安全架构|security",                    "安全架构",     "warning"),
    (r"部署架构|deployment",                  "部署架构",     "error"),
    (r"可观测性|监控|observability|monitor",  "可观测性/监控", "warning"),
    (r"风险|risk",                            "风险与应对",   "warning"),
    (r"实施.*路线|路线图|roadmap|实施计划",   "实施路线图",   "warning"),
]

# AI 系统专项章节（当检测到 AI 关键词时检查）
AI_REQUIRED_SECTIONS = [
    (r"知识治理|knowledge|知识库",            "知识治理方案",   "error"),
    (r"意图识别|intent",                      "意图识别体系",   "error"),
    (r"agent.*设计|设计模式.*agent",          "Agent设计模式",  "error"),
    (r"大模型.*选型|llm.*选型|模型选型",      "大模型选型",     "error"),
    (r"agent.*loop|loop.*设计|执行循环",      "Agent Loop设计", "error"),
]

# AI 相关关键词（用于判断是否为 AI 文档）
AI_DOC_KEYWORDS = [
    "llm", "大模型", "agent", "rag", "向量", "embedding",
    "langchain", "openai", "claude", "gpt", "知识库", "意图识别",
]

# 占位符模式（未替换的模板内容）
PLACEHOLDER_PATTERNS = [
    r'\[.*?填写.*?\]',
    r'\[.*?待.*?\]',
    r'\[.*?TODO.*?\]',
    r'\[占位符\]',
    r'\[系统名称\]',
    r'\[日期\]',
    r'\[作者\]',
    r'%% 参考.*?样式',   # 未替换的 mermaid 注释
]

MIN_MERMAID_BLOCKS = 3
MIN_MERMAID_FOR_AI = 5  # AI 系统需要更多图（含 Agent Loop、RAG 流转图）
MIN_ADR_COUNT = 1
MIN_SECTION_WORDS = 20  # 章节最少字数（避免只有标题）


# ── 验证逻辑 ──────────────────────────────────────────────────────────────────

def validate(doc_path: Path) -> ValidationReport:
    report = ValidationReport(doc_path=str(doc_path))
    content = doc_path.read_text(errors="ignore")
    content_lower = content.lower()

    # 判断是否为 AI 文档
    is_ai_doc = any(kw in content_lower for kw in AI_DOC_KEYWORDS)

    # 1. 必要章节检查
    headings = re.findall(r'^#{1,4}\s+(.+)$', content, re.MULTILINE)
    headings_text = " ".join(headings).lower()

    for pattern, name, severity in REQUIRED_SECTIONS:
        found = bool(re.search(pattern, headings_text, re.IGNORECASE))
        report.checks.append(CheckResult(
            name=f"章节存在：{name}",
            passed=found,
            detail="" if found else f"未找到「{name}」章节，请检查标题是否包含关键词",
            severity=severity,
        ))

    # 2. AI 专项章节（仅 AI 文档）
    if is_ai_doc:
        for pattern, name, severity in AI_REQUIRED_SECTIONS:
            found = bool(re.search(pattern, headings_text, re.IGNORECASE))
            report.checks.append(CheckResult(
                name=f"AI章节存在：{name}",
                passed=found,
                detail="" if found else f"AI系统文档缺少「{name}」章节",
                severity=severity,
            ))

    # 3. Mermaid 架构图数量
    mermaid_blocks = re.findall(r'```mermaid[\s\S]*?```', content)
    # 过滤掉只有注释的空图（未填充的模板占位）
    real_mermaid = [b for b in mermaid_blocks if not re.search(r'^```mermaid\s*\n\s*%%.*\n```', b)]
    min_required = MIN_MERMAID_FOR_AI if is_ai_doc else MIN_MERMAID_BLOCKS
    mermaid_ok = len(real_mermaid) >= min_required
    report.checks.append(CheckResult(
        name=f"架构图数量（≥{min_required}张）",
        passed=mermaid_ok,
        detail=f"当前有效 mermaid 图：{len(real_mermaid)} 张" + (
            "" if mermaid_ok else f"，需要至少 {min_required} 张"
        ),
        severity="error",
    ))

    # 4. 占位符检查
    placeholder_count = 0
    placeholder_examples = []
    for pattern in PLACEHOLDER_PATTERNS:
        matches = re.findall(pattern, content)
        placeholder_count += len(matches)
        placeholder_examples.extend(matches[:2])
    placeholder_ok = placeholder_count == 0
    report.checks.append(CheckResult(
        name="无未替换占位符",
        passed=placeholder_ok,
        detail="" if placeholder_ok else f"发现 {placeholder_count} 处未替换占位符，例如：{placeholder_examples[:3]}",
        severity="error",
    ))

    # 5. ADR 检查
    adr_count = len(re.findall(r'ADR[-\s]*\d+', content, re.IGNORECASE))
    adr_ok = adr_count >= MIN_ADR_COUNT
    report.checks.append(CheckResult(
        name=f"架构决策记录（ADR ≥{MIN_ADR_COUNT}条）",
        passed=adr_ok,
        detail=f"当前 ADR 数量：{adr_count}" + ("" if adr_ok else "，建议记录关键架构决策"),
        severity="warning",
    ))

    # 6. 章节内容充实度（抽查几个关键章节）
    sections = re.split(r'^#{1,3}\s+', content, flags=re.MULTILINE)
    thin_sections = []
    for section in sections[1:]:  # 跳过文档头
        title_end = section.find('\n')
        title = section[:title_end].strip() if title_end > 0 else section[:50]
        body = section[title_end:].strip() if title_end > 0 else ""
        # 去掉 mermaid 块后的纯文字
        body_text = re.sub(r'```[\s\S]*?```', '', body).strip()
        word_count = len(body_text.replace('\n', ' ').split())
        if word_count < MIN_SECTION_WORDS and len(title) > 2:
            thin_sections.append(f"「{title[:30]}」({word_count}字)")
    thin_ok = len(thin_sections) == 0
    report.checks.append(CheckResult(
        name="章节内容充实（各章节 ≥20字）",
        passed=thin_ok,
        detail="" if thin_ok else f"以下章节内容过少：{', '.join(thin_sections[:5])}",
        severity="warning",
    ))

    # 7. 技术选型有理由
    tech_section = re.search(r'技术选型[\s\S]*?(?=^#{1,3}\s|\Z)', content, re.MULTILINE)
    if tech_section:
        tech_text = tech_section.group()
        has_reason = bool(re.search(r'理由|原因|因为|选择.*是|why|reason', tech_text, re.IGNORECASE))
        report.checks.append(CheckResult(
            name="技术选型包含选型理由",
            passed=has_reason,
            detail="" if has_reason else "技术选型章节未找到选型理由说明，建议每项选型都说明原因",
            severity="warning",
        ))

    # 8. 风险章节有具体内容
    risk_section = re.search(r'风险[\s\S]*?(?=^#{1,3}\s|\Z)', content, re.MULTILINE)
    if risk_section:
        risk_text = risk_section.group()
        has_mitigation = bool(re.search(r'应对|缓解|措施|mitigation|策略', risk_text, re.IGNORECASE))
        report.checks.append(CheckResult(
            name="风险章节包含应对措施",
            passed=has_mitigation,
            detail="" if has_mitigation else "风险章节只列出了风险，未说明应对措施",
            severity="warning",
        ))

    # 9. AI 文档：Agent Loop 图检查
    if is_ai_doc:
        has_loop_diagram = bool(re.search(r'loop|循环|agent.*flow', content_lower))
        report.checks.append(CheckResult(
            name="AI文档包含 Agent Loop 图",
            passed=has_loop_diagram,
            detail="" if has_loop_diagram else "AI系统文档应包含 Agent Loop 流程图",
            severity="error",
        ))

    return report


# ── 格式化输出 ────────────────────────────────────────────────────────────────

def format_text_report(report: ValidationReport) -> str:
    lines = [
        f"# 技术架构文档形式化验证报告",
        f"",
        f"**文档**：{report.doc_path}",
        f"**通过**：{report.passed_count}/{report.total_count} 项",
        f"**估算扣分**：约 -{report.score_deduction} 分（供参考）",
        f"",
    ]

    if report.errors:
        lines += ["## ❌ 必须修正（Error）", ""]
        for c in report.errors:
            lines.append(f"- **{c.name}**：{c.detail}")
        lines.append("")

    if report.warnings:
        lines += ["## ⚠️ 建议修正（Warning）", ""]
        for c in report.warnings:
            lines.append(f"- **{c.name}**：{c.detail}")
        lines.append("")

    passed = [c for c in report.checks if c.passed]
    if passed:
        lines += ["## ✅ 已通过", ""]
        for c in passed:
            lines.append(f"- {c.name}" + (f"（{c.detail}）" if c.detail else ""))
        lines.append("")

    if not report.errors and not report.warnings:
        lines += ["**结论**：文档形式验证全部通过，可进入内容质量评分阶段。"]
    elif report.errors:
        lines += [f"**结论**：存在 {len(report.errors)} 个必须修正的问题，建议修正后再进行内容评分。"]
    else:
        lines += [f"**结论**：形式基本合格，存在 {len(report.warnings)} 个建议优化项。"]

    return "\n".join(lines)


# ── 入口 ──────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("用法：python validate_doc.py <文档路径.md> [--json]", file=sys.stderr)
        sys.exit(1)

    doc_path = Path(sys.argv[1])
    if not doc_path.exists():
        print(f"错误：文件不存在：{doc_path}", file=sys.stderr)
        sys.exit(1)

    report = validate(doc_path)

    if "--json" in sys.argv:
        output = {
            "doc_path": report.doc_path,
            "passed": report.passed_count,
            "total": report.total_count,
            "score_deduction": report.score_deduction,
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail, "severity": c.severity}
                for c in report.checks
            ],
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(format_text_report(report))

    # 有 error 级别问题时返回非零退出码
    sys.exit(1 if report.errors else 0)


if __name__ == "__main__":
    main()
