import re
from typing import Iterable, List

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3,5}[\s.-]?\d{3,5}(?:[\s.-]?\d{2,4})?(?!\w)"
)


def _looks_like_phone(match_str: str) -> bool:
    digits = re.sub(r"\D", "", match_str)
    # Avoid masking short numbers, years (e.g. 2026), or plain budgets like 3000
    return 7 <= len(digits) <= 15


def mask_text(text: str, company_names: Iterable[str] = ()) -> str:
    if not text:
        return text

    masked = EMAIL_RE.sub("[EMAIL_MASKED]", text)

    def _phone_repl(m: re.Match[str]) -> str:
        val = m.group(0)
        return "[PHONE_MASKED]" if _looks_like_phone(val) else val

    masked = PHONE_RE.sub(_phone_repl, masked)

    names: List[str] = sorted(
        {c.strip() for c in company_names if c and c.strip()},
        key=len,
        reverse=True,
    )
    for idx, name in enumerate(names, start=1):
        pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
        masked = pattern.sub(f"[COMPANY_{idx}]", masked)

    return masked
