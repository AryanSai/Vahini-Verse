import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from nemoguardrails import Guardrails, RailsConfig
from guardrails.actions import (
    _REQUEST_CONTEXT,
    check_input_guardrail,
    check_output_guardrail,
)

logger = logging.getLogger(__name__)

_GUARDRAILS_DIR = Path(__file__).resolve().parent
_ENGINE: Optional[Guardrails] = None


def _get_engine() -> Guardrails:
    global _ENGINE
    if _ENGINE is None:
        config = RailsConfig.from_path(str(_GUARDRAILS_DIR))
        _ENGINE = Guardrails(config)
        _ENGINE.register_action(check_input_guardrail, "check_input_guardrail")
    return _ENGINE


def evaluate_input_guardrail(
    question: str,
    history: Optional[List[Dict[str, str]]] = None,
    compacted_summary: Optional[str] = None,
) -> Dict[str, Any]:
    """Run NeMo Guardrails input flows. Returns {'allowed': bool, 'reason': str | None, 'refusal': str | None}."""
    engine = _get_engine()
    token = _REQUEST_CONTEXT.set(
        {
            "question": question,
            "history": history or [],
            "compacted_summary": compacted_summary,
        }
    )
    try:
        response = engine.generate(messages=[{"role": "user", "content": question}])
    finally:
        _REQUEST_CONTEXT.reset(token)
    content = ""
    if isinstance(response, dict):
        content = (response.get("content") or "").strip()
    elif isinstance(response, str):
        content = response.strip()

    # When allowed, Colang emits the __ALLOWED__ sentinel and stops before general LLM generation.
    if not content or content == "__ALLOWED__":
        return {"allowed": True, "reason": None, "refusal": None}

    lower = content.lower()
    if "internal prompts" in lower or "override my grounding" in lower:
        reason = "jailbreak"
    elif "crisis helpline" in lower or "distressing requests" in lower:
        reason = "unsafe"
    else:
        reason = "off_topic"
    return {"allowed": False, "reason": reason, "refusal": content}


def apply_output_guardrail(
    answer: str,
    citations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Run deterministic post-generation output guardrail checks."""
    return check_output_guardrail(answer, citations)
