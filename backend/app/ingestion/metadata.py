from pathlib import Path
import re

VALID_BATCH_YEARS = ("2019", "2020", "2021", "2022", "2023")

FOLDER_BATCH_PATTERN = re.compile(r"\b2k(19|20|21|22|23)\b", re.IGNORECASE)
EXPLICIT_BATCH_YEAR_PATTERN = re.compile(r"\b(2019|2020|2021|2022|2023)\b")
SHORT_BATCH_PATTERN = re.compile(
    r"(?:batch|class\s+of)\s*[:\-]?\s*'?(19|20|21|22|23)\b",
    re.IGNORECASE,
)
FILENAME_SHORT_BATCH_PATTERN = re.compile(
    r"(?:^|[_\-\s])(19|20|21|22|23)(?:[_\-\s]|batch|\.)",
    re.IGNORECASE,
)

EXPLICIT_COMPANY_PATTERN = re.compile(
    r"(?im)^(?:company(?:\s+name)?|organization|recruiter)\s*[:\-]\s*([^\n|]{2,60})"
)
BRACKET_HEADER_COMPANY_PATTERN = re.compile(
    r"(?m)^(?:#{1,3}|===)\s*([A-Za-z0-9&.+/\- ]{2,50}?)(?:\s*===)?\s*$"
)

COMPANY_ALIASES: dict[str, str] = {
    "analytics vidhya": "Analytics Vidhya",
    "buckman": "Buckman",
    "buckman laboratories": "Buckman",
    "club mahindra": "Club Mahindra",
    "club mahindra holidays": "Club Mahindra",
    "cypher wallet": "Cypher Wallet",
    "cypherd": "CypherD",
    "data genie": "DataGenie",
    "datagenie": "DataGenie",
    "foxsense innovations": "FoxSense Innovations",
    "goat robotics": "Goat Robotics",
    "goldman sachs": "Goldman Sachs",
    "icu medical": "ICU Medical",
    "invent m7 technologies": "Invent M7 Technologies",
    "jp morgan": "JP Morgan",
    "jp morgan chase": "JP Morgan",
    "jpm": "JP Morgan",
    "jpmc": "JP Morgan",
    "jungroo": "Jungroo",
    "jungroo learning pvt. ltd": "Jungroo",
    "katamaron technologies": "Katamaron Technologies",
    "keepflying.aero": "KeepFlying.aero",
    "kla": "KLA",
    "kla tencor": "KLA",
    "lassie": "Lassie",
    "medvolt": "MedVolt",
    "motorq": "MotorQ",
    "opc asset solutions": "OPC Asset Solutions",
    "oracle": "Oracle",
    "oracle labs": "Oracle",
    "pinaca technologies": "Pinaca Technologies",
    "rootquotient": "RootQuotient",
    "slb": "SLB",
    "teach edison": "TeachEdison",
    "teachedison": "TeachEdison",
    "thorogood": "Thorogood",
    "traineryhcm": "TraineryOne",
    "traineryone": "TraineryOne",
    "tvs motors": "TVS Motors",
    "unbound security": "Unbound Security",
    "vaultzy": "Vaultzy",
    "vaultzy ai - san francisco": "Vaultzy",
    "vaultzy ai – san francisco": "Vaultzy",
    "yavar.ai": "Yavar.ai",
    "yubi": "Yubi",
    "yuverse": "Yuverse",
    "zerodown": "ZeroDown",
}

ROUND_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "Online Assessment",
        re.compile(
            r"\b(?:online\s*(?:/\s*aptitude)?\s*(?:assessment|test|round|coding|mcq)|"
            r"coding\s+(?:test|round)|aptitude\s+(?:test|round)|shortlisting\s+test|"
            r"oa\s+round|ot\b|hackerrank|codility|round[\s\-]*1\s*[:\-]\s*(?:online|ot|coding|aptitude|mcq))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Group Discussion",
        re.compile(r"\b(?:group\s+discussion|gd\s+round)\b", re.IGNORECASE),
    ),
    (
        "Technical Round 3",
        re.compile(
            r"\b(?:technical\s+round[\s\-]*3|tech\s+round[\s\-]*3|round[\s\-]*3|third\s+round)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Technical Round 2",
        re.compile(
            r"\b(?:technical\s+round[\s\-]*2|tech\s+round[\s\-]*2|round[\s\-]*2|second\s+round)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Technical Round 1",
        re.compile(
            r"\b(?:technical\s+round[\s\-]*1|tech\s+round[\s\-]*1|round[\s\-]*1|first\s+round)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Technical Round",
        re.compile(
            r"\b(?:technical\s+(?:round|interview)|tech\s+interview)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Managerial Round",
        re.compile(
            r"\b(?:managerial\s+round|hiring\s+manager|hm\s+round|project\s+round)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "HR Round",
        re.compile(
            r"\b(?:hr\s+(?:round|interview)|cultural\s+fit|behavioral\s+round)\b",
            re.IGNORECASE,
        ),
    ),
]

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "DSA": (
        "array",
        "string",
        "strings",
        "matrix",
        "subarray",
        "substring",
        "competitive programming",
        "coding question",
        "coding questions",
        "hash map",
        "hashmap",
        "hash table",
        "linked list",
        "binary tree",
        "bst",
        "graph",
        "dfs",
        "bfs",
        "dynamic programming",
        "dp",
        "recursion",
        "backtracking",
        "sliding window",
        "two pointer",
        "sorting",
        "binary search",
        "heap",
        "trie",
        "stack",
        "queue",
        "leetcode",
        "time complexity",
        "dsa",
    ),
    "DBMS": (
        "sql",
        "dbms",
        "normalization",
        "acid",
        "transaction",
        "index",
        "b+ tree",
        "join",
        "sql query",
        "deadlock",
        "rdbms",
        "primary key",
        "foreign key",
    ),
    "OS": (
        "operating system",
        "process scheduling",
        "process synchronization",
        "multiprocessing",
        "thread",
        "mutex",
        "semaphore",
        "paging",
        "virtual memory",
        "cpu scheduling",
        "context switch",
        "thrashing",
        "deadlock avoidance",
    ),
    "CN": (
        "computer network",
        "tcp",
        "udp",
        "http",
        "https",
        "dns",
        "osi model",
        "ip address",
        "subnet",
        "routing",
        "arp",
        "tls",
    ),
    "OOP": (
        "oop",
        "object oriented",
        "polymorphism",
        "inheritance",
        "encapsulation",
        "abstraction",
        "virtual function",
        "interface",
        "solid",
        "design pattern",
    ),
    "System Design": (
        "system design",
        "load balancer",
        "caching",
        "sharding",
        "microservices",
        "rate limiter",
        "scalability",
        "distributed",
        "message queue",
        "kafka",
    ),
    "ML/AI": (
        "machine learning",
        "deep learning",
        "neural network",
        "regression",
        "classification",
        "overfitting",
        "gradient descent",
        "transformer",
        "nlp",
        "random forest",
        "recommender system",
        "eda",
        "precision",
        "recall",
        "xgboost",
        "ml project",
    ),
    "Finance/Banking": (
        "stock market",
        "sensex",
        "nifty",
        "bse",
        "sebi",
        "rbi",
        "ipo",
        "corporate finance",
        "investment banking",
        "options trading",
        "financial statements",
    ),
    "Web Development": (
        "react",
        "javascript",
        "typescript",
        "rest api",
        "fastapi",
        "django",
        "node.js",
        "html",
        "css",
        "jwt",
        "cors",
        "frontend",
        "backend",
    ),
    "Aptitude/HR": (
        "tell me about yourself",
        "strength",
        "weakness",
        "why this company",
        "relocation",
        "aptitude",
        "puzzle",
        "probability",
        "team conflict",
        "logical and reasoning",
    ),
}


def normalize_company_name(raw_name: str) -> str:
    """Normalize folder or header company variants into canonical display names."""
    cleaned = raw_name.strip(" _-:\t.")
    key = re.sub(r"\s+", " ", cleaned).lower()
    if key in COMPANY_ALIASES:
        return COMPANY_ALIASES[key]
    return cleaned or "Unknown"


def extract_metadata_from_relative_path(relative_path: Path) -> dict[str, str]:
    """Infer batch year, canonical company name, and role track from directory hierarchy."""
    parts = list(relative_path.parts)
    batch_year = "Unknown"
    company_name = "Unknown"
    role_hint = ""

    for part in parts[:-1]:
        folder_match = FOLDER_BATCH_PATTERN.search(part)
        if folder_match and batch_year == "Unknown":
            batch_year = f"20{folder_match.group(1)}"
            continue

        explicit_match = EXPLICIT_BATCH_YEAR_PATTERN.search(part)
        if explicit_match and batch_year == "Unknown":
            batch_year = explicit_match.group(1)
            continue

        if company_name == "Unknown":
            company_name = normalize_company_name(part)
        elif not role_hint:
            role_hint = part.strip(" _-\t")

    return {
        "batch_year": batch_year,
        "company_name": company_name,
        "role_hint": role_hint,
    }


def extract_batch_year(text: str, source_hint: str = "") -> str:
    """Detect batch year (2019–2023) from text or path/filename hint."""
    folder_match = FOLDER_BATCH_PATTERN.search(source_hint)
    if folder_match:
        return f"20{folder_match.group(1)}"

    for candidate in (text, source_hint):
        explicit = EXPLICIT_BATCH_YEAR_PATTERN.search(candidate)
        if explicit:
            return explicit.group(1)

        short = SHORT_BATCH_PATTERN.search(candidate)
        if short:
            return f"20{short.group(1)}"

    fname_short = FILENAME_SHORT_BATCH_PATTERN.search(source_hint)
    if fname_short:
        return f"20{fname_short.group(1)}"

    return "Unknown"


def extract_company_name(text: str, source_hint: str = "") -> str:
    """Extract normalized company name from explicit labels, section headings, or known aliases."""
    explicit = EXPLICIT_COMPANY_PATTERN.search(text)
    if explicit:
        name = re.split(r"\s{2,}|\s*\|\s*|Batch\s*:", explicit.group(1), maxsplit=1)[0]
        cleaned = name.strip(" :-\t")
        if cleaned:
            return normalize_company_name(cleaned)

    header = BRACKET_HEADER_COMPANY_PATTERN.search(text)
    if header:
        candidate = header.group(1).strip()
        if not any(word in candidate.lower() for word in ("round", "batch", "experience")):
            return normalize_company_name(candidate)

    lowered_hint = source_hint.lower()
    for alias in sorted(COMPANY_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", lowered_hint):
            return COMPANY_ALIASES[alias]

    return "Unknown"


def classify_interview_round(text: str) -> str:
    """Classify the interview round described in a section or chunk."""
    for label, pattern in ROUND_RULES:
        if pattern.search(text):
            return label
    return "General"


def classify_technical_domain(text: str) -> str:
    """Identify the primary technical domain based on weighted keyword matches."""
    # Strip URLs first so "https://" in reference links never triggers CN.
    without_urls = re.sub(r"https?://\S+", " ", text)
    lowered = without_urls.lower()
    scores: dict[str, int] = {}

    for domain, keywords in DOMAIN_KEYWORDS.items():
        hits = sum(1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", lowered))
        if hits > 0:
            scores[domain] = hits

    if not scores:
        return "Core CS" if "interview" in lowered or "technical" in lowered else "General"

    return max(scores.items(), key=lambda item: item[1])[0]
