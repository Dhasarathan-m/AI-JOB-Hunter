"""Shared extraction utilities for job descriptions and resumes."""

from __future__ import annotations

import re

KNOWN_SKILLS: tuple[str, ...] = (
    "Python",
    "SQL",
    "Go",
    "Rust",
    "Java",
    "JavaScript",
    "TypeScript",
    "Bash",
    "PowerShell",
    "C++",
    "C#",
    "AWS",
    "Azure",
    "GCP",
    "Docker",
    "Kubernetes",
    "Terraform",
    "Ansible",
    "Linux",
    "Windows",
    "Git",
    "CI/CD",
    "DevSecOps",
    "AppSec",
    "SIEM",
    "Splunk",
    "ELK",
    "Kibana",
    "Datadog",
    "SOAR",
    "EDR",
    "XDR",
    "SOC",
    "Incident Response",
    "Threat Hunting",
    "Threat Intelligence",
    "Vulnerability Management",
    "Penetration Testing",
    "Red Team",
    "Blue Team",
    "OWASP",
    "Burp Suite",
    "Metasploit",
    "Wireshark",
    "Nmap",
    "Nessus",
    "Qualys",
    "IAM",
    "Zero Trust",
    "Okta",
    "Active Directory",
    "SAML",
    "OAuth",
    "OIDC",
    "PKI",
    "TLS",
    "DNS",
    "Firewall",
    "IDS",
    "IPS",
    "Cloud Security",
    "Network Security",
    "Cryptography",
    "Malware Analysis",
    "Reverse Engineering",
    "Forensics",
    "GRC",
    "Risk Assessment",
    "Compliance",
    "NIST",
    "ISO 27001",
    "SOC 2",
    "GDPR",
    "HIPAA",
    "PCI DSS",
    "MITRE ATT&CK",
    "REST API",
    "FastAPI",
    "Django",
    "Flask",
    "Machine Learning",
    "Data Analysis",
    "Data Science",
    "Pandas",
    "NumPy",
    "CCNA",
    "TCP/IP",
    "React",
    "Next.js",
)

_SKILL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        skill,
        re.compile(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", re.IGNORECASE),
    )
    for skill in KNOWN_SKILLS
]

_YEARS_PATTERN = re.compile(
    r"(?:minimum|min\.?|at\s+least|requires?|experience(?:\s+of)?|up\s+to)?\s*"
    r"(\d{1,2}\s*(?:\+|-\s*\d{1,2})?\s*(?:years?|yrs?)\s*(?:of\s+experience)?)",
    re.IGNORECASE,
)
_SENIORITY_PATTERN = re.compile(
    r"\b(fresher|intern|entry[\s-]level|graduate trainee|trainee|junior|associate|mid[\s-]level|senior|staff|principal|lead|director)\b",
    re.IGNORECASE,
)
_EDUCATION_PATTERN = re.compile(
    r"\b(ph\.?d\.?|doctorate|master'?s|m\.s\.|mba|bachelor'?s|b\.s\.|b\.tech|degree in [a-z\s]+)\b",
    re.IGNORECASE,
)


def extract_skills_from_text(text: str | None) -> list[str]:
    """Extract canonical skill names present in arbitrary text."""
    if not text:
        return []

    found: list[str] = []
    for canonical, pattern in _SKILL_PATTERNS:
        if pattern.search(text):
            found.append(canonical)
    return found


def extract_experience_from_text(text: str | None) -> str | None:
    """Extract experience requirement summary from text when available."""
    if not text:
        return None
    years_match = _YEARS_PATTERN.search(text)
    if years_match:
        return years_match.group(1).strip()
    seniority_match = _SENIORITY_PATTERN.search(text)
    if seniority_match:
        return seniority_match.group(1).strip().title()
    return None


def extract_education_from_text(text: str | None) -> str | None:
    """Extract education requirement summary from text when available."""
    if not text:
        return None
    match = _EDUCATION_PATTERN.search(text)
    if match:
        return match.group(1).strip()
    return None
