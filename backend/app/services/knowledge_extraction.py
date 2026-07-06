import re
from datetime import date, datetime

from app.schemas import KnowledgeObject, KnowledgeObjectType

TYPE_KEYWORDS: dict[KnowledgeObjectType, tuple[str, ...]] = {
    KnowledgeObjectType.DECISION: (
        "decision",
        "resolved",
        "approved",
        "vote",
        "motion",
        "agree",
        "agreed",
        "concluded",
    ),
    KnowledgeObjectType.POLICY: (
        "policy",
        "guideline",
        "ordinance",
        "regulation",
        "compliance",
        "rule",
        "require",
        "allowed",
        "must",
        "should",
        "prohibited",
        "ban",
        "permit",
    ),
    KnowledgeObjectType.COMPLAINT: (
        "complaint",
        "grievance",
        "issue raised",
        "concern",
        "reported",
    ),
    KnowledgeObjectType.MAINTENANCE: (
        "maintenance",
        "repair",
        "inspection",
        "service request",
        "work order",
    ),
    KnowledgeObjectType.VENDOR: (
        "vendor",
        "contractor",
        "supplier",
        "procurement",
        "bid",
    ),
    KnowledgeObjectType.TASK: (
        "task",
        "action item",
        "assigned",
        "todo",
        "deliverable",
    ),
    KnowledgeObjectType.EVENT: (
        "event",
        "meeting",
        "hearing",
        "workshop",
        "session",
    ),
    KnowledgeObjectType.ANNOUNCEMENT: (
        "announcement",
        "announce",
        "notice",
        "public notice",
        "update",
    ),
    KnowledgeObjectType.DONATION: (
        "donation",
        "grant",
        "contribution",
        "funding",
        "sponsorship",
    ),
    KnowledgeObjectType.MEMBER_REQUEST: (
        "member request",
        "request from member",
        "resident request",
        "citizen request",
        "petition",
    ),
}

STATUS_KEYWORDS: dict[str, tuple[str, ...]] = {
    "approved": ("approved", "adopted", "accepted", "passed"),
    "pending": ("pending", "under review", "in progress", "open"),
    "rejected": ("rejected", "denied", "declined", "failed"),
    "completed": ("completed", "done", "implemented", "closed"),
    "scheduled": ("scheduled", "calendar", "planned", "set for"),
    "cancelled": ("cancelled", "canceled", "withdrawn"),
    "announced": ("announced", "published", "issued"),
}

DATE_PATTERNS = (
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\b\d{1,2}/\d{1,2}/\d{4}\b",
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4}\b",
)

DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%b %d, %Y",
    "%B %d, %Y",
)

STAKEHOLDER_PATTERNS = (
    r"\b(?:Mr\.|Ms\.|Mrs\.|Dr\.)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b",
    r"\b[A-Z][A-Za-z]+\s+(?:Council|Committee|Department|Board|Office|Authority)\b",
    r"\b(?:vendor|contractor|supplier)\s+([A-Z][A-Za-z0-9&\- ]{2,})\b",
)


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_paragraphs(text: str) -> list[str]:
    if "\n\n" in text or "\n\r\n" in text:
        parts = re.split(r"\n\s*\n", text)
    else:
        parts = text.splitlines()
    cleaned = [_normalize_text(part) for part in parts if _normalize_text(part)]
    return cleaned


def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


def _extract_date(text: str) -> date | None:
    for pattern in DATE_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        token = match.group(0)
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(token, fmt).date()
            except ValueError:
                continue
    return None


def _extract_stakeholders(text: str) -> list[str]:
    stakeholders: list[str] = []
    for pattern in STAKEHOLDER_PATTERNS:
        for match in re.finditer(pattern, text):
            value = match.group(1) if match.lastindex else match.group(0)
            cleaned = _normalize_text(value)
            if cleaned and cleaned not in stakeholders:
                stakeholders.append(cleaned)
    return stakeholders[:8]


def _detect_status(text: str) -> str:
    lowered = text.lower()
    for status, keywords in STATUS_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return status
    return "unknown"


def _build_title(text: str, object_type: KnowledgeObjectType) -> str:
    first_sentence = re.split(r"(?<=[.!?])\s+", text)[0].strip()
    if not first_sentence:
        return f"{object_type.value} item"
    return _truncate(first_sentence, 120)


def _confidence_score(keyword_hits: int, has_date: bool, stakeholder_count: int, has_status: bool) -> float:
    score = 0.35
    score += min(keyword_hits * 0.12, 0.36)
    score += 0.12 if has_date else 0.0
    score += min(stakeholder_count * 0.03, 0.12)
    score += 0.1 if has_status else 0.0
    return round(min(score, 0.98), 2)


def extract_knowledge_objects(ocr_text: str, max_objects_per_type: int = 3) -> list[KnowledgeObject]:
    paragraphs = _split_paragraphs(ocr_text)
    if not paragraphs:
        return []

    output: list[KnowledgeObject] = []
    seen_keys: set[tuple[KnowledgeObjectType, str]] = set()
    type_counts: dict[KnowledgeObjectType, int] = {key: 0 for key in TYPE_KEYWORDS}

    current_page = 1
    current_section = "General"
    current_heading = "General"

    for idx, paragraph in enumerate(paragraphs):
        # Scan for page markers to update current_page
        page_match = re.search(r"\[Page\s+(\d+)\]", paragraph)
        if page_match:
            current_page = int(page_match.group(1))
            # Clean up the page marker from the paragraph text if it's inline
            paragraph = paragraph.replace(page_match.group(0), "").strip()

        # Scan for rule or section headings (e.g. Rule 1 or Section 2)
        section_match = re.search(r"\b(?:Section|Rule|Heading|Chapter|Clause)\s+\d+", paragraph, flags=re.IGNORECASE)
        if section_match:
            current_section = section_match.group(0).strip()
            current_heading = paragraph.replace(section_match.group(0), "").strip(" :")

        lowered = paragraph.lower()

        # Skip generic document headers and title elements
        if any(term in lowered for term in ["residents welfare association", "welfare association", "official circular", "notice board", "community guidelines", "system requirements", "infosys"]):
            continue

        # Skip short paragraphs that are not specific rules/policies
        if len(paragraph) < 90:
            is_specific = False
            if re.match(r"^\b(?:Section|Rule|Heading|Chapter|Clause|FAQ|Q&A)\s+\d+", paragraph, flags=re.IGNORECASE):
                is_specific = True
            if any(term in lowered for term in ["must", "required", "allowed", "prohibited", "should", "not allowed"]):
                is_specific = True
            if not is_specific:
                continue

        for object_type, keywords in TYPE_KEYWORDS.items():
            if type_counts[object_type] >= max_objects_per_type:
                continue

            hit_keywords = [keyword for keyword in keywords if keyword in lowered]
            if not hit_keywords:
                continue

            title = _build_title(paragraph, object_type)
            dedupe_key = (object_type, title.lower())
            if dedupe_key in seen_keys:
                continue

            item_date = _extract_date(paragraph)
            stakeholders = _extract_stakeholders(paragraph)
            status = _detect_status(paragraph)
            confidence = _confidence_score(
                keyword_hits=len(hit_keywords),
                has_date=item_date is not None,
                stakeholder_count=len(stakeholders),
                has_status=status != "unknown",
            )

            # Generate dynamic keywords from the paragraph text
            stop_words = {"about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are", "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but", "by", "during", "each", "few", "for", "from", "further", "had", "has", "have", "having", "here", "how", "into", "is", "its", "more", "most", "must", "once", "only", "other", "ought", "ours", "same", "should", "some", "such", "than", "that", "their", "them", "then", "there", "these", "they", "this", "those", "through", "under", "until", "very", "was", "were", "what", "when", "where", "which", "while", "who", "whom", "why", "with", "would", "your", "yours", "yourself"}
            words = re.findall(r"\b[a-z]{4,15}\b", paragraph.lower())
            extracted_keywords = sorted(list({w for w in words if w not in stop_words}))[:5]

            # Generate mock question examples targeting the rule/guideline
            question_examples = [
                f"What is the {title}?",
                f"How does the {title} work?",
                f"Details on {title}",
                f"{title} guidelines",
                f"What are the requirements for {title}?"
            ]

            output.append(
                KnowledgeObject(
                    object_type=object_type,
                    title=title,
                    summary=_truncate(paragraph, 320),
                    status=status,
                    date=item_date,
                    stakeholders=stakeholders,
                    confidence=confidence,
                    metadata={
                        "paragraph_index": idx,
                        "matched_keywords": hit_keywords,
                        "text_length": len(paragraph),
                        "page": current_page,
                        "section": current_section,
                        "heading": current_heading,
                        "question_examples": question_examples,
                        "reason": "Identity verification and safety."
                    },
                    source_snippet=_truncate(paragraph, 500),
                    description=paragraph,
                    keywords=extracted_keywords,
                    page_number=current_page,
                    source_document=None,
                    section_heading=current_section,
                    evidence=paragraph,
                )
            )

            type_counts[object_type] += 1
            seen_keys.add(dedupe_key)

    return sorted(output, key=lambda item: item.confidence, reverse=True)
