import re

import phonenumbers

NOT_A_NAME = re.compile(
    r"\b(curriculum|vitae|resume|cv|profile|summary|contact|developer|engineer|manager|"
    r"analyst|consultant|student|experience|education|skills)\b", re.I)


def redact_emails(text):
    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"

    parts = re.split(r"(\||\n)", text)
    redacted_parts = []

    for part in parts:
        compact_text = re.sub(r"\s+", "", part)

        if re.fullmatch(email_pattern, compact_text):
            redacted_parts.append("[EMAIL]")
        else:
            redacted_part = re.sub(email_pattern, "[EMAIL]", part)
            redacted_parts.append(redacted_part)

    return "".join(redacted_parts)


def redact_phone_numbers(text, default_region="DE"):
    matches = list(
        phonenumbers.PhoneNumberMatcher(text, default_region)
    )

    for match in reversed(matches):
        text = text[:match.start] + "[PHONE]" + text[match.end:]

    return text


# A run of at least 10 digits, with spaces, dashes, dots, slashes or brackets between them:
# phone numbers without a country code that the phone library does not recognise for Germany
# ("0123456789 / 0987654321"). Dates have fewer digits ("2012 - 2016" has 8).
PHONE_FALLBACK = re.compile(r"\+?\(?\d[\d\s().\-/]{8,}\d")
PROFILE_LINK = re.compile(r"(?:https?://)?(?:www\.)?(?:[a-z]{2}\.)?(?:linkedin\.com|github\.com|xing\.com|"
                          r"gitlab\.com)/\S+", re.I)


YEAR_TOKEN = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")


def redact_long_numbers(text):
    def replace(match):
        found = match.group()
        if len(re.sub(r"\D", "", found)) < 10 or len(YEAR_TOKEN.findall(found)) >= 2:   # "01/2019 - 12/2021"
            return found
        return "[PHONE]"
    return PHONE_FALLBACK.sub(replace, text)


def redact_links(text):
    """Profile links usually contain the person's name (linkedin.com/in/first-last)."""
    return PROFILE_LINK.sub("[LINK]", text)


def redact_first_line_name(text):
    """CVs usually start with the candidate's name. The name detector often misses names
    written in capitals, so a first line that looks like a name is masked directly."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        words = stripped.split()
        looks_like_name = (
            2 <= len(words) <= 4
            and all(re.fullmatch(r"[^\W\d_][\w.'’-]*", w) for w in words)
            and not NOT_A_NAME.search(stripped)
        )
        if looks_like_name:
            lines[index] = line.replace(stripped, "[NAME]")
            text = "\n".join(lines)
            # the same full name written elsewhere in the CV
            text = re.sub(re.escape(stripped), "[NAME]", text, flags=re.I)
        return text
    return text


def redact_personal_details(cv_text):
    text = redact_emails(cv_text)
    text = redact_phone_numbers(text)
    text = redact_long_numbers(text)
    text = redact_links(text)
    text = redact_first_line_name(text)

    return text


if __name__ == "__main__":
    # Self-test without the phone library's German rules: python redaction.py
    assert redact_long_numbers("Musterstadt | 0123456789 / 0987654321 | x") == "Musterstadt | [PHONE] | x"
    for keep in ["01/2019 - 12/2021", "2012 - 2016", "Mar'17 - June'20", "Germany, 57076", "by 95%"]:
        assert redact_long_numbers(keep) == keep, keep
    assert redact_links("linkedin.com/in/first-last-123/ | Musterstadt") == "[LINK] | Musterstadt"
    assert redact_links("https://www.github.com/someone") == "[LINK]"
    print("All checks passed.")
