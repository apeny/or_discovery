"""Deterministic answer/evidence checks; never a mathematical proof checker."""

from __future__ import annotations

import math
import re

from .agent_models import CriticFinding, Critique, ResearchContext
from .llm import LLMResponse

SECTION = re.compile(r"^(assumptions?|evidence|uncertainty|limitations?|模型假设|假设|数据依据|依据|证据|不确定性|限制)(?:\s*[:：]|$)", re.IGNORECASE)
CITATION = re.compile(r"\[(src:[^\]\r\n]*)\]")
NEGATED = re.compile(r"cannot|can't|does not|do not|not\b|insufficient|no evidence|no proof|不能|无法|不足以|不意味着|未证明|不证明|并非|不代表|不能断言|尚未", re.IGNORECASE)
UNIVERSAL = re.compile(r"(所有|任意|任何).*(全局最优|总是最优|普遍成立)|已经证明.*(所有|任何|普遍)|\b(all|every)\b.*\b(globally optimal|always optimal)\b|\b(proves?|guarantees?)\b.*\b(all|every|always|universal)\b", re.IGNORECASE)
METRIC = re.compile(r"(?P<column>[\w-]+)\s*(?:的\s*)?(?P<metric>mean|average|sum|min|max|均值|平均值|总和|最小值|最大值)\s*(?:=|:|：|为|is)\s*(?P<value>[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", re.IGNORECASE)


def _sections(content: str) -> dict[str, str]:
    values = {"assumptions": [], "evidence": [], "uncertainty": []}
    active = None
    for line in content.splitlines():
        cleaned = line.strip().lstrip("*# \t")
        match = SECTION.match(cleaned)
        if match:
            label = match[1].casefold()
            active = "assumptions" if label in {"assumption", "assumptions", "模型假设", "假设"} else "evidence" if label in {"evidence", "数据依据", "依据", "证据"} else "uncertainty"
            values[active].append(cleaned[match.end():].strip("* :：-\t"))
        elif active is not None:
            values[active].append(cleaned.strip("* \t"))
    return {key: "\n".join(value).strip() for key, value in values.items()}


class ResearchCritic:
    def evaluate(self, response: LLMResponse | str, context: ResearchContext) -> Critique:
        content = response.content if isinstance(response, LLMResponse) else response
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Critic requires a non-empty answer.")
        findings = []

        def add(code: str, severity: str, message: str, refs: list[str] | None = None) -> None:
            if not any(f.code == code and f.message == message for f in findings):
                findings.append(CriticFinding(code, severity, message, refs or []))

        sections = _sections(content)
        if not sections["assumptions"]:
            add("missing-assumptions", "warning", "The answer does not state its model assumptions.")
        if not sections["uncertainty"]:
            add("missing-uncertainty", "warning", "The answer does not state uncertainty or limitations.")
        available = {s.id: s for s in context.sources if s.status in {"included", "truncated"}}
        cited = set(CITATION.findall(content))
        unknown = sorted(cited - set(available))
        if unknown:
            add("unknown-citation", "error", "Answer cites evidence absent from the selected context.", unknown)
        substantive = {key for key, source in available.items() if source.kind != "project"}
        if not sections["evidence"] or not cited.intersection(substantive):
            add("missing-evidence", "warning", "The answer needs traceable dataset, paper, research or library citations.")

        sentences = re.split(r"(?<=[。！？!?])\s*|(?<=\.)\s+|\n", content)
        for sentence in sentences:
            negation_text = re.sub(r"\bnot\s+(only|just)\b", "", sentence, flags=re.IGNORECASE)
            if sentence.rstrip().endswith(("?", "？")) or NEGATED.search(negation_text):
                continue
            if UNIVERSAL.search(sentence):
                add("overgeneralization", "error", "A universal proof/optimality claim needs explicit assumptions and independent verification; finite descriptive evidence is insufficient.")
            if re.search(r"kernel[- ]verified|formally verified|Lean[- ]verified|内核验证|已形式化验证", sentence, re.IGNORECASE):
                unverified = [key for key in cited if key in available and available[key].kind == "library" and available[key].proof_status != "verified"]
                if unverified:
                    add("unverified-formal-claim", "error", "Cited Lean source has not been kernel-verified by this system.", unverified)

        mapping = {"average": "mean", "均值": "mean", "平均值": "mean", "总和": "sum", "最小值": "min", "最大值": "max"}
        for match in METRIC.finditer(content):
            column = match["column"]
            metric = mapping.get(match["metric"].casefold(), match["metric"].casefold())
            expected = []
            refs = []
            for key in cited.intersection(available):
                source = available[key]
                numeric = source.facts.get("columns", {}).get(column, {}) if source.kind == "dataset" else {}
                value = numeric.get(metric) if isinstance(numeric, dict) else None
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    expected.append(value)
                    refs.append(key)
            if expected and not any(math.isclose(float(match["value"]), value, rel_tol=1e-6, abs_tol=1e-9) for value in expected):
                add("statistic-conflict", "error", f"The stated {column} {metric} conflicts with the cited computed statistic.", refs)

        verdict = "review-required" if any(f.severity == "error" for f in findings) else "warn" if any(f.severity == "warning" for f in findings) else "pass"
        recommendation = "Review assumptions and source statements before relying on this answer." if verdict == "review-required" else "Address the listed evidence/uncertainty gaps." if verdict == "warn" else "Basic checks passed; this does not certify mathematical truth."
        return Critique(verdict, findings, recommendation)

