from dataclasses import dataclass
import re

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
ROLL_NUMBER_PATTERN = re.compile(
    r"\b\d{2}(?:pc|pw|pd|pt|cs|it|ec|ee|me|mx|ce|am|bt|mn|mt|ph|ch)\d{1,4}\b",
    re.IGNORECASE,
)
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)"
)
LABELED_PHONE_PATTERN = re.compile(
    r"(?im)^((?:phone|mobile|contact(?:\s+no\.?)?|ph|tel)\s*[:\-]\s*)(.+)$"
)
PROFILE_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?(?:linkedin\.com|github\.com|instagram\.com|twitter\.com|x\.com)/[^\s)]+",
    re.IGNORECASE,
)
LABELED_NAME_PATTERN = re.compile(
    r"(?im)^((?:student\s+name|candidate\s+name|name|submitted\s+by|shared\s+by|authored\s+by|prepared\s+by|interviewer\s+name|contact\s+person)\s*[:\-]\s*)(.+)$"
)
ROLE_FOLLOWED_BY_NAME_PATTERN = re.compile(
    r"(?m)^(Role\s*:[^\n]+\n)(?!(?:Round|Online|Technical|Group|HR|Managerial|Section|Interview|Coding|Aptitude)\b)([A-Z][a-z]+(?:\s+[A-Z][a-zA-Z.]*){1,2})(\s*)$"
)
LABELED_ROLL_PATTERN = re.compile(
    r"(?im)^((?:roll\s*(?:no\.?|number)|reg(?:istration)?\s*(?:no\.?|number))\s*[:\-]\s*)(.+)$"
)
# Matches lines like "Samridhaa R ([REDACTED_ROLL])", "Harshithaa D - [REDACTED_ROLL]", or "ANUVARSHINI SR [REDACTED_ROLL]"
NAME_WITH_ROLL_LINE_PATTERN = re.compile(
    r"(?im)^[A-Za-z][A-Za-z.\s]{1,50}?(?:\(\s*\[REDACTED_ROLL\]\s*\)|(?:[-–|:]\s*|\s+)\[REDACTED_ROLL\])\s*$"
)
ROLL_WITH_NAME_LINE_PATTERN = re.compile(
    r"(?im)(?:^|[-–|:]\s*)\[REDACTED_ROLL\](?:\s*[-–|:,]\s*|\s+)[A-Za-z][A-Za-z.\s]{1,50}$"
)
DECORATIVE_LINE_PATTERN = re.compile(r"(?m)^[_\-*~]{4,}\s*$")

NON_NAME_FILENAME_TOKENS = {
    "interview",
    "experience",
    "experiences",
    "exp",
    "expirience",
    "ie",
    "selection",
    "placement",
    "batch",
    "role",
    "intern",
    "internship",
    "software",
    "developer",
    "engineer",
    "engineering",
    "analyst",
    "junior",
    "banking",
    "fintech",
    "embedded",
    "cyber",
    "security",
    "data",
    "science",
    "scientist",
    "sde",
    "sqe",
    "ai",
    "ml",
    "wcr",
    "qr",
    "tg",
    "kf",
    "slb",
    "jpm",
    "jpmc",
    "jp",
    "morgan",
    "chase",
    "kla",
    "tencor",
    "thorogood",
    "buckman",
    "club",
    "mahindra",
    "cypher",
    "cypherd",
    "wallet",
    "foxsense",
    "innovations",
    "goldman",
    "sachs",
    "icu",
    "medical",
    "invent",
    "keepflying",
    "medvolt",
    "pinaca",
    "technologies",
    "rootquotient",
    "tvs",
    "motor",
    "company",
    "zerodown",
    "yavar",
    "datagenie",
    "goat",
    "robotics",
    "jungroo",
    "lassie",
    "golassie",
    "opc",
    "oracle",
    "labs",
    "unbound",
    "motorq",
    "teachedison",
    "traineryone",
    "traineryhcm",
    "vaultzy",
    "yubi",
    "yuverse",
    "katomaran",
    "katamaron",
    "analytics",
    "vidhya",
    "amazon",
    "visa",
    "zoho",
    "cisco",
    "csse",
    "web",
    "problem",
    "statement",
    "hackathon",
    "workshop",
    "final",
    "forstudent",
    "7thsem",
    "pdf",
    "docx",
}


@dataclass(frozen=True)
class AnonymizationResult:
    """Cleaned text plus counts of each PII category removed."""

    cleaned_text: str
    redaction_counts: dict[str, int]


def extract_candidate_names_from_filename(filename: str) -> list[str]:
    """Extract likely student name tokens from raw filenames (e.g. '23PW18 NIVETHITHA D.pdf')."""
    stem = filename.rsplit(".", 1)[0]
    stem = ROLL_NUMBER_PATTERN.sub(" ", stem)
    stem = re.sub(r"\b(?:2019|2020|2021|2022|2023)\b", " ", stem)
    raw_tokens = re.split(r"[^A-Za-z]+", stem)

    candidates: list[str] = []
    for token in raw_tokens:
        if len(token) < 3:
            continue
        if token.lower() in NON_NAME_FILENAME_TOKENS:
            continue
        candidates.append(token)
    return candidates


def normalize_whitespace(text: str) -> str:
    """Standardize line endings, remove invisible chars, and collapse excess blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    normalized = DECORATIVE_LINE_PATTERN.sub("", normalized)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
    collapsed = "\n".join(lines)
    collapsed = re.sub(r"\n{3,}", "\n\n", collapsed)
    return collapsed.strip()


def anonymize_text(
    text: str,
    extra_names: list[str] | None = None,
) -> AnonymizationResult:
    """Clean extracted text and scrub student PII (names, emails, phones, roll numbers, URLs)."""
    counts: dict[str, int] = {
        "emails": 0,
        "phones": 0,
        "roll_numbers": 0,
        "profile_urls": 0,
        "names": 0,
    }

    cleaned = normalize_whitespace(text)

    cleaned, n_urls = PROFILE_URL_PATTERN.subn("[REDACTED_PROFILE_URL]", cleaned)
    counts["profile_urls"] += n_urls

    cleaned, n_emails = EMAIL_PATTERN.subn("[REDACTED_EMAIL]", cleaned)
    counts["emails"] += n_emails

    cleaned, n_labeled_rolls = LABELED_ROLL_PATTERN.subn(
        r"\1[REDACTED_ROLL]", cleaned
    )
    cleaned, n_rolls = ROLL_NUMBER_PATTERN.subn("[REDACTED_ROLL]", cleaned)
    counts["roll_numbers"] += n_labeled_rolls + n_rolls

    cleaned, n_name_roll = NAME_WITH_ROLL_LINE_PATTERN.subn(
        "[REDACTED_NAME] ([REDACTED_ROLL])", cleaned
    )
    cleaned, n_roll_name = ROLL_WITH_NAME_LINE_PATTERN.subn(
        "[REDACTED_ROLL] - [REDACTED_NAME]", cleaned
    )
    counts["names"] += n_name_roll + n_roll_name

    cleaned, n_labeled_phones = LABELED_PHONE_PATTERN.subn(
        r"\1[REDACTED_PHONE]", cleaned
    )
    cleaned, n_phones = PHONE_PATTERN.subn("[REDACTED_PHONE]", cleaned)
    counts["phones"] += n_labeled_phones + n_phones

    cleaned, n_names = LABELED_NAME_PATTERN.subn(r"\1[REDACTED_NAME]", cleaned)
    cleaned, n_role_names = ROLE_FOLLOWED_BY_NAME_PATTERN.subn(
        r"\1[REDACTED_NAME]\3", cleaned
    )
    counts["names"] += n_names + n_role_names

    if extra_names:
        for name_token in sorted(set(extra_names), key=len, reverse=True):
            pattern = re.compile(rf"\b{re.escape(name_token)}\b", re.IGNORECASE)
            cleaned, n_extra = pattern.subn("[REDACTED_NAME]", cleaned)
            counts["names"] += n_extra

    # Collapse consecutive "[REDACTED_NAME] [REDACTED_NAME]" into a single token.
    cleaned = re.sub(
        r"(?:\[REDACTED_NAME\](?:\s+[A-Z]\.?)?\s*){2,}",
        "[REDACTED_NAME] ",
        cleaned,
    )

    return AnonymizationResult(cleaned_text=cleaned, redaction_counts=counts)
