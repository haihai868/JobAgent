from typing import Any, List


def extract_text_content(content: Any) -> str:
    """Safely extract plain text from an LLM message content payload (str, list of blocks, or object)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            elif hasattr(item, "text"):
                parts.append(str(item.text))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content or "")


def extract_skill_names(skills: Any) -> List[str]:
    """Normalize heterogeneous profile/job skill collections (dicts, models, or strings) to skill names."""
    if not skills:
        return []
    out: List[str] = []
    for item in skills:
        if isinstance(item, dict):
            name = item.get("name") or item.get("display_name") or item.get("canonical_name")
            if name and str(name).strip():
                out.append(str(name).strip())
        elif hasattr(item, "name"):
            val = getattr(item, "name", None)
            if val and str(val).strip():
                out.append(str(val).strip())
        elif isinstance(item, str) and item.strip():
            out.append(item.strip())
    return out
