"""Candidate-profile job classification, filtering, and transparent ranking."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from backend.utils.skill_extractor import extract_skills_from_text

# Candidate profile baseline skills (B.Tech AI & DS 2026 fresher + target domains)
CANDIDATE_CORE_SKILLS: frozenset[str] = frozenset(
    {
        "python",
        "sql",
        "linux",
        "git",
        "rest api",
        "fastapi",
        "docker",
        "aws",
        "siem",
        "soc",
        "incident response",
        "vulnerability management",
        "owasp",
        "wireshark",
        "nmap",
        "network security",
        "iam",
        "active directory",
        "windows",
        "bash",
        "powershell",
        "machine learning",
        "data analysis",
    }
)

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "cybersecurity": (
        "soc analyst",
        "soc l1",
        "l1 soc",
        "cybersecurity",
        "cyber security",
        "security analyst",
        "information security",
        "infosec",
        "security operations",
        "vulnerability analyst",
        "vulnerability management",
        "penetration tester",
        "pentester",
        "vapt",
        "security support engineer",
        "cyber support",
        "security engineer",
        "appsec",
        "application security",
        "devsecops",
        "incident response",
        "threat intelligence",
        "threat hunting",
        "red team",
        "blue team",
        "iam",
        "identity and access",
        "zero trust",
        "grc analyst",
        "siem",
    ),
    "networking": (
        "network engineer",
        "network analyst",
        "noc engineer",
        "noc analyst",
        "network support",
        "it infrastructure support",
        "infrastructure support",
        "network administrator",
        "network operations",
        "ccna",
        "routing and switching",
    ),
    "it_support": (
        "it support",
        "technical support",
        "desktop support",
        "associate support engineer",
        "application support",
        "system administrator trainee",
        "sysadmin trainee",
        "help desk",
        "helpdesk",
        "service desk",
        "it helpdesk",
        "l1 support",
        "tier 1 support",
        "it technician",
    ),
    "python_dev": (
        "python developer",
        "python engineer",
        "junior python",
        "backend developer",
        "backend engineer",
        "software developer",
        "software engineer",
        "associate software engineer",
        "junior automation engineer",
        "automation engineer",
        "junior developer",
        "ai engineer",
        "ai/ml",
        "machine learning engineer",
        "data scientist",
        "data science",
        "data analyst",
        "data engineer",
        "fastapi",
        "django",
    ),
    "other_fresher": (
        "graduate engineer trainee",
        "graduate trainee",
        "technical trainee",
        "it analyst",
        "associate technical engineer",
        "qa engineer",
        "junior qa",
        "quality assurance engineer",
        "software tester",
        "test engineer",
        "sdet",
        "associate engineer",
        "software trainee",
        "campus hire",
        "graduate developer",
    ),
}

_NON_TECH_EXCLUSIONS: tuple[str, ...] = (
    "account executive",
    "sales representative",
    "business development",
    "marketing manager",
    "product marketing",
    "investor relations",
    "strategic finance",
    "people team",
    "human resources",
    "recruiter",
    "talent acquisition",
    "civil/structural",
    "structural engineer",
    "civil engineer",
    "mechanical engineer",
    "partnerships operations",
    "content writer",
    "graphic designer",
    "customer success manager",
)

_SENIOR_TITLE_PATTERN = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|manager|director|architect|vp|vice president|head of|chief|ciso|cto|distinguished|fellow|iii|iv)\b",
    re.IGNORECASE,
)

_FRESHER_SIGNAL_PATTERN = re.compile(
    r"\b(fresher|freshers|fresh graduate|entry[\s-]level|graduate engineer trainee|graduate trainee|trainee|apprentice|campus hire|0[\s\-–to]+1\s*(?:\+)?\s*years?|0\s*(?:\+)?\s*years?|no prior experience|2025/2026|2026 batch|2026 graduate)\b",
    re.IGNORECASE,
)

_JUNIOR_SIGNAL_PATTERN = re.compile(
    r"\b(junior|jr\.?|associate|l1|tier[\s-]?1|level[\s-]?1|new grad|graduate)\b",
    re.IGNORECASE,
)

_INTERNSHIP_PATTERN = re.compile(r"\b(intern|internship|summer intern|winter intern)\b", re.IGNORECASE)
_UNPAID_PATTERN = re.compile(r"\b(unpaid|no stipend|without stipend|volunteer)\b", re.IGNORECASE)
_PAID_PATTERN = re.compile(r"\b(stipend|paid internship|paid|salary|compensation|inr|rs\.?|lpa|\$|per month|/month)\b", re.IGNORECASE)
_CONTRACT_PATTERN = re.compile(r"\b(contract|freelance|contractor)\b", re.IGNORECASE)

# Explicit experience patterns only (avoids 2026, salaries, notice periods)
_EXP_RANGE_PATTERN = re.compile(
    r"(?:minimum|min\.?|at\s+least|requires?|with|having|experience(?:\s+of)?|exp\.?)?\s*"
    r"(\d{1,2})\s*(?:[-–]|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp\.?|in\b)?",
    re.IGNORECASE,
)
_EXP_SINGLE_PATTERN = re.compile(
    r"(?:(?:minimum|min\.?|at\s+least|requires?|with|having|up\s+to|experience(?:\s+of)?|exp\.?[:\s]*)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)|"
    r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+|work\s+|industry\s+|professional\s+|hands[- ]on\s+)?(?:experience|exp\.?))",
    re.IGNORECASE,
)

_INDIA_LOCATIONS: tuple[str, ...] = (
    "india",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "chennai",
    "pune",
    "mumbai",
    "navi mumbai",
    "thane",
    "delhi",
    "new delhi",
    "ncr",
    "gurgaon",
    "gurugram",
    "noida",
    "greater noida",
    "kolkata",
    "ahmedabad",
    "jaipur",
    "kochi",
    "cochin",
    "thiruvananthapuram",
    "trivandrum",
    "coimbatore",
    "indore",
    "chandigarh",
    "mohali",
    "bhubaneswar",
    "nagpur",
    "surat",
    "vadodara",
    "visakhapatnam",
    "vizag",
    "mysuru",
    "mysore",
    "madurai",
    "tiruchirappalli",
    "trichy",
    "lucknow",
    "patna",
    "bhopal",
    "karnataka",
    "maharashtra",
    "tamil nadu",
    "telangana",
    "uttar pradesh",
    "kerala",
    "gujarat",
    "rajasthan",
    "west bengal",
    "andhra pradesh",
    "haryana",
    "pan india",
    "remote - india",
    "remote, india",
    "work from home india",
    "wfh india",
)

_WORLDWIDE_PATTERNS: tuple[str, ...] = (
    "worldwide",
    "global",
    "anywhere",
    "work from anywhere",
    "remote anywhere",
    "any location",
    "global remote",
    "india",
)

_INTERNATIONAL_RESTRICTIONS: tuple[str, ...] = (
    "us only",
    "usa only",
    "u.s. only",
    "united states only",
    "us-only",
    "must be located in the us",
    "must reside in the us",
    "must reside in the united states",
    "authorized to work in the us",
    "authorized to work in the united states",
    "us citizen",
    "u.s. citizen",
    "uk only",
    "united kingdom only",
    "uk-only",
    "eu only",
    "europe only",
    "emea only",
    "latam only",
    "north america only",
    "canada only",
    "australia only",
    "singapore only",
    "germany only",
    "remote - us",
    "remote (us)",
    "remote, us",
    "us remote",
    "uk remote",
    "eu remote",
    "canada remote",
    "must be based in the us",
    "must be based in the uk",
)

_NON_INDIA_CITY_OR_COUNTRY = re.compile(
    r"\b(united states|u\.s\.a?\.?|usa|united kingdom|england|london|san francisco|new york|seattle|austin|boston|chicago|los angeles|toronto|vancouver|canada|germany|berlin|munich|france|paris|netherlands|amsterdam|ireland|dublin|singapore|australia|sydney|melbourne|japan|tokyo|israel|tel aviv|poland|spain|madrid|barcelona|brazil|mexico|lisbon|portugal|switzerland|zurich)\b",
    re.IGNORECASE,
)
_US_STATE_CODE_PATTERN = re.compile(r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b")


def _clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_phrase(text_lower: str, phrase: str) -> bool:
    escaped = re.escape(phrase.lower())
    return re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", text_lower) is not None


@dataclass(frozen=True)
class JobClassification:
    """Normalized candidate-profile classification and ranking for a job."""

    category: str
    experience_level: str
    experience_label: str
    location_type: str
    india_eligible: bool
    job_type: str
    status: str
    relevance_score: int
    match_explanation: str
    skills: list[str]


def classify_category(title: str, description: str | None = None) -> str:
    """Classify a job into a target technical category or 'excluded'."""
    title_lower = _clean_text(title).lower()
    desc_lower = _clean_text(description).lower()

    if any(_has_phrase(title_lower, bad) for bad in _NON_TECH_EXCLUSIONS):
        return "excluded"

    # Prioritize title match first to avoid noisy company descriptions
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(_has_phrase(title_lower, kw) for kw in keywords):
            return category

    # Secondary check in description only for unambiguous role titles
    combined = f"{title_lower} {desc_lower[:600]}"
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(_has_phrase(combined, kw) for kw in keywords):
            # Require at least one tech context word in title so non-tech titles don't sneak in
            if any(
                _has_phrase(title_lower, hint)
                for hint in ("engineer", "developer", "analyst", "support", "trainee", "intern", "administrator", "tester", "qa", "sdet", "scientist", "technician", "specialist")
            ):
                return category

    return "other"


def classify_experience(
    title: str,
    description: str | None = None,
    raw_experience: str | None = None,
) -> tuple[str, str]:
    """Classify job experience level while guarding against unrelated numbers."""
    title_clean = _clean_text(title)
    desc_clean = _clean_text(description)
    raw_clean = _clean_text(raw_experience)
    combined = f"{title_clean}\n{raw_clean}\n{desc_clean}"

    has_fresher_signal = bool(_FRESHER_SIGNAL_PATTERN.search(combined))
    has_junior_signal = bool(_JUNIOR_SIGNAL_PATTERN.search(title_clean) or _JUNIOR_SIGNAL_PATTERN.search(desc_clean[:500]))

    if _SENIOR_TITLE_PATTERN.search(title_clean):
        return "senior", "Senior / Lead"

    # Parse explicit year ranges and single year requirements
    max_min_years: int | None = None
    explicit_ranges: list[tuple[int, int]] = []
    for match in _EXP_RANGE_PATTERN.finditer(combined):
        low, high = int(match.group(1)), int(match.group(2))
        if low <= 20 and high <= 25 and low <= high:
            explicit_ranges.append((low, high))
            max_min_years = max(max_min_years or 0, low)

    explicit_singles: list[int] = []
    for match in _EXP_SINGLE_PATTERN.finditer(combined):
        val_str = match.group(1) or match.group(2)
        if not val_str:
            continue
        years = int(val_str)
        if years <= 20:
            explicit_singles.append(years)
            max_min_years = max(max_min_years or 0, years)

    # Reject if any explicit requirement is >= 3 years (even if title says junior)
    if (max_min_years is not None and max_min_years >= 3) or any(high >= 4 and low >= 2 for low, high in explicit_ranges):
        years_display = max_min_years if max_min_years is not None else max(h for _, h in explicit_ranges)
        return "senior", f"{years_display}+ years"

    if any(low == 0 and high <= 1 for low, high in explicit_ranges) or (
        explicit_singles and max(explicit_singles) <= 1 and not any(h >= 2 for _, h in explicit_ranges)
    ):
        if has_fresher_signal and (0 in explicit_singles or any(low == 0 for low, _ in explicit_ranges)):
            return "fresher", "Fresher / 0-1 years"
        return "0-1", "0-1 years"

    # Handle 0-2 / 1-2 / 2 years carefully
    has_up_to_2 = any(high == 2 for _, high in explicit_ranges) or (2 in explicit_singles)
    if has_up_to_2:
        if has_fresher_signal or has_junior_signal:
            return "0-2", "0-2 years (Entry-level eligible)"
        return "senior", "2+ years (No fresher eligibility)"

    if has_fresher_signal:
        return "fresher", "Fresher / Entry Level"

    if has_junior_signal:
        return "0-1", "Junior / Entry Level"

    if raw_clean and raw_clean.lower() not in {"none", "n/a", "na", "not specified"}:
        # Preserve raw string if it's already descriptive without >=3 years
        return "not_specified", raw_clean[:100]

    return "not_specified", "Not Specified"


def classify_location(
    location: str | None,
    title: str = "",
    description: str | None = None,
) -> tuple[str, bool]:
    """Classify location into India, Remote-India, Remote-Global, or International-Restricted."""
    loc_lower = _clean_text(location).lower()
    title_lower = _clean_text(title).lower()
    desc_lower = _clean_text(description).lower()
    combined_header = f"{loc_lower} {title_lower}"
    combined_all = f"{loc_lower} {title_lower} {desc_lower[:2000]}"

    mentions_india_in_loc = any(_has_phrase(combined_header, city) for city in _INDIA_LOCATIONS)
    mentions_india_anywhere = mentions_india_in_loc or _has_phrase(desc_lower, "india")
    is_remote = "remote" in combined_header or "work from home" in combined_header or "wfh" in combined_header

    # Check explicit country/region restrictions first
    has_intl_restriction = any(_has_phrase(combined_all, phrase) for phrase in _INTERNATIONAL_RESTRICTIONS)
    if has_intl_restriction and not mentions_india_anywhere:
        return "international_restricted", False

    # Check explicit India location
    if mentions_india_in_loc:
        if is_remote:
            return "remote_india", True
        return "india", True

    # Remote job: check if worldwide or India-accepted vs restricted to a non-India country
    if is_remote:
        if any(_has_phrase(combined_all, kw) for kw in _WORLDWIDE_PATTERNS):
            return ("remote_india" if mentions_india_anywhere else "remote_global"), True
        if _NON_INDIA_CITY_OR_COUNTRY.search(loc_lower) or _US_STATE_CODE_PATTERN.search(_clean_text(location)):
            return "international_restricted", False
        # Unspecified remote without explicit restriction: keep with lower priority than India/Worldwide
        return "remote_unspecified", True

    # Non-remote location mentioning a foreign city/country without India
    if loc_lower and (_NON_INDIA_CITY_OR_COUNTRY.search(loc_lower) or _US_STATE_CODE_PATTERN.search(_clean_text(location))):
        if not mentions_india_anywhere:
            return "international_restricted", False

    if mentions_india_anywhere:
        return "india", True

    return "unknown", False


def classify_job_type(title: str, description: str | None = None) -> tuple[str, bool]:
    """Return (job_type, is_eligible_internship)."""
    combined = f"{_clean_text(title)} {_clean_text(description)[:1000]}"
    if _INTERNSHIP_PATTERN.search(combined):
        if _UNPAID_PATTERN.search(combined) and not _PAID_PATTERN.search(combined):
            return "internship", False
        return "internship", True
    if _CONTRACT_PATTERN.search(_clean_text(title)):
        return "contract", True
    if re.search(r"\btrainee\b", _clean_text(title), re.IGNORECASE):
        return "trainee", True
    return "full_time", True


def _recency_points(posted_date: str | None) -> tuple[int, str]:
    if not posted_date:
        return 1, "Date unknown (+1/5)"
    try:
        cleaned = posted_date.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_days = max(0, (datetime.now(timezone.utc) - dt).days)
        if age_days <= 7:
            return 5, f"Posted {age_days}d ago (+5/5)"
        if age_days <= 30:
            return 3, f"Posted {age_days}d ago (+3/5)"
        return 1, f"Posted {age_days}d ago (+1/5)"
    except ValueError:
        return 1, "Recent (+1/5)"


def classify_and_score_job(
    title: str,
    location: str | None,
    description: str | None = None,
    raw_experience: str | None = None,
    posted_date: str | None = None,
    existing_skills: Iterable[str] | None = None,
    resume_skills: Iterable[str] | None = None,
) -> JobClassification:
    """Classify a job and compute a transparent candidate-profile relevance score."""
    clean_title = _clean_text(title)
    clean_desc = _clean_text(description)
    combined_text = f"{clean_title}\n{clean_desc}"

    category = classify_category(clean_title, clean_desc)
    exp_level, exp_label = classify_experience(clean_title, clean_desc, raw_experience)
    loc_type, india_eligible = classify_location(location, clean_title, clean_desc)
    job_type, internship_eligible = classify_job_type(clean_title, clean_desc)

    extracted_skills = extract_skills_from_text(combined_text)
    merged_skills: list[str] = []
    seen_skills: set[str] = set()
    for skill in [*(existing_skills or []), *extracted_skills]:
        cleaned = str(skill).strip()
        if cleaned and cleaned.lower() not in seen_skills:
            seen_skills.add(cleaned.lower())
            merged_skills.append(cleaned)

    # Experience points (0-35)
    exp_points_map = {
        "fresher": 35,
        "0-1": 33,
        "0-2": 26,
        "not_specified": 18,
        "senior": 0,
    }
    exp_pts = exp_points_map.get(exp_level, 10)

    # Location points (0-25)
    loc_points_map = {
        "india": 25,
        "remote_india": 25,
        "remote_global": 20,
        "remote_unspecified": 12,
        "unknown": 5,
        "international_restricted": 0,
    }
    loc_pts = loc_points_map.get(loc_type, 0)

    # Category points (0-20)
    if category in {"cybersecurity", "networking", "it_support", "python_dev", "other_fresher"}:
        cat_pts = 20
    elif category == "other":
        cat_pts = 8
    else:
        cat_pts = 0

    # Skills overlap (0-15)
    target_skill_set = (
        {s.lower().strip() for s in resume_skills if s and s.strip()}
        if resume_skills
        else set(CANDIDATE_CORE_SKILLS)
    )
    matched = [s for s in merged_skills if s.lower() in target_skill_set]
    if merged_skills:
        skill_pts = min(15, int(round(15 * len(matched) / min(5, len(merged_skills)))))
    else:
        skill_pts = 4 if cat_pts == 20 else 0

    recency_pts, recency_note = _recency_points(posted_date)

    total_score = exp_pts + loc_pts + cat_pts + skill_pts + recency_pts

    # Determine eligibility status
    exclusion_reasons: list[str] = []
    if exp_level == "senior":
        exclusion_reasons.append(f"requires {exp_label}")
    if not india_eligible:
        exclusion_reasons.append(f"location {loc_type.replace('_', ' ')}")
    if category in {"excluded", "other"}:
        exclusion_reasons.append(f"non-target category ({category})")
    if job_type == "internship" and not internship_eligible:
        exclusion_reasons.append("unpaid internship")

    status = "excluded" if exclusion_reasons else "active"
    if status == "excluded":
        total_score = min(total_score, 25)

    parts = [
        f"Experience: {exp_label} (+{exp_pts}/35)",
        f"Location: {loc_type.replace('_', ' ').title()} (+{loc_pts}/25)",
        f"Category: {category.replace('_', ' ').title()} (+{cat_pts}/20)",
        f"Skills: {', '.join(matched[:4]) if matched else 'General'} (+{skill_pts}/15)",
        recency_note,
    ]
    if exclusion_reasons:
        parts.append(f"Excluded: {'; '.join(exclusion_reasons)}")

    return JobClassification(
        category=category,
        experience_level=exp_level,
        experience_label=exp_label,
        location_type=loc_type,
        india_eligible=india_eligible,
        job_type=job_type,
        status=status,
        relevance_score=max(0, min(100, total_score)),
        match_explanation=" | ".join(parts),
        skills=merged_skills,
    )
