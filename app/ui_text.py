"""Turns finished results into short, readable text for the results screen.
"""
import os
import re

# Requirements are usually written as full JD sentences ("At least 3 years of experience in
# B2B field sales"). For the screen we only want the topic ("B2B field sales"), so these
# lead-in phrases are removed from the start.
LEAD_IN = re.compile(
    r"^(?:(?:(?:at least|min\.?|minimum|several)\s+)?(?:\d+\+?\s+)?years?\s+(?:of\s+)?(?:experience\s+)?(?:in|with)?\s*|"
    r"(?:proven\s+)?track record\s+(?:in|of)\s+|"
    r"(?:practical\s+|hands-on\s+|professional\s+)?experience\s+(?:in|with|of)\s+|"
    r"(?:in-depth\s+|good\s+|very good\s+|solid\s+)?(?:knowledge|understanding)\s+(?:of|in)\s+|"
    r"familiarity\s+with\s+|ability\s+to\s+|proficiency\s+in\s+|"
    r"(?:fluent|valid|very good|good|strong|solid|excellent|extensive|hands-on|in-depth)\s+|"
    r"(?:a|an|the)\s+)+",
    re.I)

LANGUAGES = {"english", "german", "french", "spanish", "italian", "dutch", "portuguese",
             "deutsch", "englisch"}

CORE = {"required", "unspecified", "degree"}
NICE = {"preferred"}


def topic(requirement):
    """'Fluent German (C1 or higher)' -> 'German C1',
    'Experience with a CRM system, ideally Salesforce' -> 'CRM system'."""
    text = " ".join(requirement.split()).strip(" .")

    # language requirements: just the languages and their levels ("English C1 and German C1")
    words = re.findall(r"\b[ABC][12]\b|[A-Za-zÄÖÜäöüß]+", text)
    languages = [w for w in words if w.casefold() in LANGUAGES]
    if languages:
        parts, current = [], None
        for word in words:
            if word.casefold() in LANGUAGES:
                current = word.title()
                parts.append(current)
            elif re.fullmatch(r"[ABC][12]", word) and current and parts[-1] == current:
                parts[-1] = f"{current} {word}"
        return join_words(dict.fromkeys(parts))

    stripped = LEAD_IN.sub("", text)
    sentence_start = stripped == text          # nothing removed: the first word only has a capital
    text = re.sub(r"\s+skills\b", "", stripped, flags=re.I)        # because it starts the sentence

    # long requirements: keep only the first part
    for stop in (", ", "; ", " (e.g", " such as ", " and willingness", " with a ", " or a comparable",
                 " or equivalent", " or a related"):
        cut = text.find(stop)
        if cut >= 3:
            text = text[:cut]
    if len(text) > 45:
        cut = text.find(" and ", 15)
        if cut > 0:
            text = text[:cut]

    text = text.strip(" ,.;:")
    # inside a sentence "Degree in ..." reads better as "degree in ...", but product names
    # (Kubernetes, SAP) keep their capital: only lower-case plain words like these
    first = text.split(" ", 1)[0] if text else ""
    if sentence_start and (first.casefold() in ("degree", "bachelor's", "master's", "university")
                           or (first.endswith("ing") and first[1:].islower())):
        text = text[0].lower() + text[1:]
    return text


def join_words(items):
    """['a', 'b', 'c'] -> 'a, b and c'"""
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def by_weight(results, status):
    return sorted((r for r in results if r["status"] == status), key=lambda r: -r["weight"])


def explanation(results, score):
    """A short paragraph in plain words, built only from the verified results."""
    met, partly, missing = (by_weight(results, s) for s in ("full", "partial", "not_found"))
    sentences = []

    if met and not partly and not missing:
        sentences.append(f"Meets all {len(results)} requirements, including "
                         f"{join_words(topic(r['requirement']) for r in met[:3])}.")
    elif met:
        sentences.append("Shows " + join_words(topic(r["requirement"]) for r in met[:4]) + ".")
    if partly:
        sentences.append("Only partly shown: " + join_words(topic(r["requirement"]) for r in partly[:3]) + ".")
    if missing:
        sentences.append("Not found in the CV: " + join_words(topic(r["requirement"]) for r in missing[:3]) + ".")
    if score["capped"]:
        sentences.append("Not rated Good because a required item is not fully met.")

    to_check = sum(bool(r["flags"]) for r in results)
    if to_check == 1:
        sentences.append("One result is marked for a manual check.")
    elif to_check > 1:
        sentences.append(f"{to_check} results are marked for a manual check.")
    return " ".join(sentences)


def one_liner(results):
    """For the ranking card: the main strength and the main gap in one line."""
    met = by_weight(results, "full")
    gaps = biggest_gaps(results, limit=1)
    parts = []
    if met:
        parts.append("Meets " + join_words(topic(r["requirement"]) for r in met[:2]))
    if gaps:
        parts.append("missing " + gaps[0])
    if not parts:
        return "No requirement is clearly shown in the CV."
    text = "; ".join(parts) + "."
    return text[0].upper() + text[1:]


def biggest_gaps(results, limit=2):
    """The most important core requirements that are not fully met: not found first."""
    core = [r for r in results if r["importance"] in CORE]
    gaps = by_weight(core, "not_found") + by_weight(core, "partial")
    return [topic(r["requirement"]) + (" (partly)" if r["status"] == "partial" else "")
            for r in gaps[:limit]]


def counts(results, group):
    rows = [r for r in results if r["importance"] in group]
    met = sum(r["status"] == "full" for r in rows)
    partly = sum(r["status"] == "partial" for r in rows)
    return len(rows), met, partly


def count_text(results, group):
    total, met, partly = counts(results, group)
    if not total:
        return "–"
    text = f"{met} met"
    if partly:
        text += f" · {partly} partly"
    return text


NOT_A_NAME = re.compile(r"\b(cv|resume|lebenslauf|curriculum|vitae|final|new|test|en|de)\b", re.I)


def display_name(file_name):
    """'Max_Mustermann_CV (1).pdf' -> 'Max Mustermann'. HR sees names; the model never does."""
    stem = os.path.splitext(file_name)[0]
    stem = re.sub(r"\(\d+\)|\d{4,}\w*|[_\-.]+", " ", stem)
    words = [w for w in NOT_A_NAME.sub(" ", stem).split() if w]
    return " ".join(words) or file_name


def job_title(jd_text):
    """The first short line of the JD is usually the job title."""
    for line in jd_text.splitlines():
        line = line.strip()
        if 3 <= len(line) <= 90:
            return line
    return "Job description"


if __name__ == "__main__":
    # Quick checks: python ui_text.py
    assert topic("At least 3 years of experience in B2B field sales") == "B2B field sales"
    assert topic("Fluent German (C1 or higher)") == "German C1"
    assert topic("Very good English skills (B2 or higher)") == "English B2"
    assert topic("Experience with a CRM system, ideally Salesforce") == "CRM system", topic("Experience with a CRM system, ideally Salesforce")
    assert topic("Knowledge of the packaging or food industry") == "packaging or food industry"
    assert topic("Valid driving licence (class B) and willingness to travel up to 60% of the time") == "driving licence (class B)"
    assert topic("Degree in business administration, engineering or a comparable qualification") == "degree in business administration"
    assert join_words(["a", "b", "c"]) == "a, b and c"
    assert topic("Kubernetes, Docker and Linux") == "Kubernetes"
    assert topic("Excellent verbal and written communication skills in English (C1) (German Level C1)") == "English C1 and German C1"
    assert topic("Python skills for automation and integrations") == "Python for automation and integrations"
    assert topic("Several years of experience in the DevOps, platform engineering") == "DevOps"
    assert topic("Degree in (business) informatics or a comparable qualification") == "degree in (business) informatics"
    assert display_name("Max_Mustermann_CV (1).pdf") == "Max Mustermann"
    assert display_name("Erika_Musterfrau_Resume_EN082026.pdf") == "Erika Musterfrau"

    sample = [
        dict(requirement="At least 3 years of experience in B2B field sales", status="full", weight=2,
             importance="unspecified", flags=[]),
        dict(requirement="Fluent German (C1 or higher)", status="partial", weight=2,
             importance="unspecified", flags=["German is level B2, below C1 - please check"]),
        dict(requirement="Valid driving licence (class B)", status="not_found", weight=2,
             importance="unspecified", flags=[]),
        dict(requirement="Knowledge of the packaging or food industry", status="not_found", weight=1,
             importance="preferred", flags=[]),
    ]
    print(explanation(sample, dict(capped=False)))
    print(one_liner(sample))
    print(biggest_gaps(sample), count_text(sample, CORE), count_text(sample, NICE))
    print("All checks passed.")
