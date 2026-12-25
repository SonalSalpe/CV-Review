"""Shared rules that need exact answers: years of work from the dates in a CV, language levels and
degree levels. Also holds the model name and the Ollama connection used by judging.py."""
import os
import re
from datetime import date, datetime

from dateutil import parser as date_parser
from ollama import Client

MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")

client = Client(host=os.getenv("OLLAMA_URL", "http://localhost:11434"), timeout=1800)   # slow CPU: allow up to 30 minutes

RANK = {"not_found": 0, "partial": 1, "full": 2}
BACK = {value: key for key, value in RANK.items()}


# ---------------------------------------------------------------- text helpers

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def years_needed(text):
    """'2+ years', 'five years' -> number. 'several years' -> None."""
    pattern = r"\b(\d+|" + "|".join(NUMBER_WORDS) + r")\s*\+?\s*years?\b"
    match = re.search(pattern, text, re.I)
    if not match:
        return None
    value = match.group(1).lower()
    return float(NUMBER_WORDS.get(value, value))


# ---------------------------------------------------------------- work history (code, not model)

MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
DATE = rf"(?:{MONTH}\.?\s*['’]\s*\d{{2}}|{MONTH}\.?\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}}-\d{{2}}|\d{{4}})"
END_WORDS = r"present|now|current|today|ongoing|heute"
RANGE = re.compile(rf"\b({DATE})\s*(?:[-–—]+|to|until|bis)\s*({DATE}|{END_WORDS})\b", re.I)
STUDY = re.compile(r"^\s*(m\.?sc|b\.?sc|b\.e|m\.e|b\.?tech|m\.?tech|mba|bachelor|master|diploma|phd|"
                   r"doctor|abitur|ausbildung|studium)\b", re.I)


SCHOOL = re.compile(r"\b(universit\w*|institute|college|school|polytechnic|academy|hochschule|"
                    r"secondary|hsc|ssc|matriculation|a[- ]levels?|gymnasium|realschule)\b", re.I)
ROLE = re.compile(r"\b(assistant|intern|internship|engineer|developer|analyst|manager|consultant|freelance|"
                  r"working student|werkstudent|researcher|tutor|lead|architect|administrator|specialist|"
                  r"trainee|scientist|programmer|tester|designer)\b", re.I)


def is_study(context):
    """Study lines: degree names, or a school/university line without any job role."""
    return bool(STUDY.search(context)) or (bool(SCHOOL.search(context)) and not ROLE.search(context))


def _letters(text):
    return len(re.findall(r"[A-Za-z]{3,}", text))


def extract_jobs(cv_text):
    """Every date range in the CV, with the text next to it (role or school)."""
    lines = cv_text.splitlines()
    jobs = []
    for index, line in enumerate(lines):
        for match in RANGE.finditer(line):
            before = line[:match.start()].strip(" \t-–—•|:,(")
            after = line[match.end():].strip(" \t-–—•|:,)")
            if _letters(before) >= 2:
                context = before
            elif _letters(after) >= 2:
                context = after
            else:
                context = ""
                for step in (-1, -2, 1):           # nearest non-empty neighbour line
                    k = index + step
                    if 0 <= k < len(lines) and _letters(lines[k]) >= 2:
                        context = lines[k].strip(" \t•-–—")
                        break
            jobs.append(dict(context=context[:120], start=match.group(1), end=match.group(2)))
    return jobs


def parse_month(text, is_end, today):
    text = text.strip()
    if text.lower() in ("present", "now", "current", "today", "heute", "ongoing"):
        return today
    try:
        if re.fullmatch(r"\d{4}", text):
            return date(int(text), 12 if is_end else 1, 1)
        short = re.fullmatch(r"([A-Za-z]+)\.?\s*['’]\s*(\d{2})", text)      # Jul'20, Apr’19
        if short:
            yy = int(short.group(2))
            year = 2000 + yy if yy <= today.year % 100 + 1 else 1900 + yy
            return date_parser.parse(f"{short.group(1)} {year}", default=datetime(2000, 1, 1)).date()
        slash = re.fullmatch(r"(\d{1,2})/(\d{4})", text)
        if slash:
            return date(int(slash.group(2)), int(slash.group(1)), 1)
        return date_parser.parse(text, default=datetime(2000, 1, 1)).date()
    except (ValueError, OverflowError):
        return None


def years_from_ranges(ranges, today=None):
    """ranges = [(start_text, end_text), ...]. Overlaps are merged, then added up in years."""
    today = today or date.today()
    spans = []
    for start_text, end_text in ranges:
        start, end = parse_month(start_text, False, today), parse_month(end_text, True, today)
        if start and end and end > start:
            spans.append((start, end))

    spans.sort()
    total_days, current = 0, None
    for start, end in spans:
        if current and start <= current[1]:
            current = (current[0], max(current[1], end))
        else:
            if current:
                total_days += (current[1] - current[0]).days
            current = (start, end)
    if current:
        total_days += (current[1] - current[0]).days
    return round(total_days / 365.25, 1)


def work_years(cv_text, today=None):
    """Total years of work history in the CV (studies excluded, overlaps merged)."""
    jobs = [j for j in extract_jobs(cv_text) if not is_study(j["context"])]
    return years_from_ranges([(j["start"], j["end"]) for j in jobs], today)


# ---------------------------------------------------------------- language levels


LEVEL_REQUIRED = re.compile(r"\b(fluen\w*|proficien\w*|native|level|[abc][12])\b", re.I)
LEVEL_WORDS = re.compile(
    r"\b(native|mother tongue|fluent|fluency|proficient|proficiency|advanced|intermediate|business|"
    r"professional|basic|beginner|[abc][12]|muttersprach\w*|fließend|verhandlungssicher)\b", re.I)


CEFR = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
LANGUAGES = ["german", "english", "french", "spanish", "italian", "dutch", "portuguese"]


# ---------------------------------------------------------------- degree levels

DEGREE_LEVELS = [   # (rank, pattern) - checked from the highest level down
    (4, re.compile(r"\b(ph\.?d|doctorate|doctoral|dr\.?-ing)\b", re.I)),
    (3, re.compile(r"\b(master\w*|m\.?sc|m\.?eng|m\.?tech|mba|m\.?a|diplom(?!a))\b", re.I)),
    (2, re.compile(r"\b(bachelor\w*|b\.?sc|b\.?eng|b\.?tech|b\.?e|b\.?a)\b", re.I)),
    (1, re.compile(r"\b(diploma)\b", re.I)),
]
LEVEL_NAME = {1: "diploma", 2: "bachelor", 3: "master", 4: "PhD"}


def degree_level(text):
    for rank, pattern in DEGREE_LEVELS:
        if pattern.search(text):
            return rank
    return 0


if __name__ == "__main__":
    # Self-test without Ollama: python cv_judging.py
    today = date(2026, 12, 3)

    assert years_needed("2+ years of professional experience") == 2
    assert years_needed("At least five years of Python development experience") == 5
    assert years_needed("Several years of experience") is None
    assert years_from_ranges([("2019-01", "2021-01"), ("2020-01", "2022-01")], today) == 3.0
    assert years_from_ranges([("September 2022", "Present")], today) == 4.3
    assert years_from_ranges([("Jul'20", "Jul'22")], today) == 2.0

    CV = """MAX MUSTERMANN
EXPERIENCE
Front-End Developer (Student Research Assistant) at Beispiel University, Musterstadt
September 2022 — Present
Python Developer at Example Tech, Musterstadt
April 2020 — July 2021
Python Developer Intern at Sample Soft, Musterstadt
December 2019 — July 2020
EDUCATION
MSc. in Computer Science, Beispiel University, Musterstadt
November 2021 — Present
B.E. in Information Technology, Example College of Engineering
June 2016 — May 2019
Diploma in Computer Technology, Sample Polytechnic
July 2013 — May 2016
"""
    assert len(extract_jobs(CV)) == 6
    assert 5.5 <= work_years(CV, today) <= 6.2          # studies excluded, overlaps merged
    assert not is_study("Beispiel University | Student Research Assistant")
    assert is_study("Beispiel University Germany,") and is_study("Example Institute of Engineering")
    assert degree_level("M.Sc. Computer Science") == 3 and degree_level("Skills: Python") == 0
    print("All checks passed.")
