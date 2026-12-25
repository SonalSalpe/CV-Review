"""Step 1 of "find, then judge": find the CV lines that belong to each requirement.

"""
import math
import os
import re
import threading
from array import array
from collections import Counter

from ollama import Client

EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
TOP_K = 5          # lines from the meaning search
TOP_WORDS = 3      # extra lines from the word search
TOP_SENTENCE_WORDS = 2   # plus this many more from the word search that are real sentences, not skill lists

client = Client(host=os.getenv("OLLAMA_URL", "http://localhost:11434"), timeout=600)

BULLETS = "•▪◦●○■□➢►✓-–—*·|"
PLACEHOLDER = re.compile(r"\[(NAME|EMAIL|PHONE|LINK)\]")     # contact lines are not evidence


def clean(line):
    return line.strip().strip(BULLETS + " \t").strip()


# Words that make up CV section headings, in English and German. Only used for short lines made of
# these words alone ("Work experience", "Training & Certifications"), which have no capitals or colon.
HEADING_WORDS = set("""summary profile objective about me experience work professional employment career history
education academic qualifications qualification skills skill technical tools technologies technology languages
language projects certifications certificates certification training courses awards achievements recognitions
publications interests hobbies references contact details personal information volunteering internships
competencies expertise strengths and of
berufserfahrung ausbildung kenntnisse sprachen projekte zertifikate studium bildung profil werdegang
fähigkeiten weiterbildung sonstiges""".split())


def is_heading(line):
    """EXPERIENCE, WORK EXPERIENCE, Skills:, BERUFSERFAHRUNG.
    Not a short capital skill such as SQL, AWS, DATEV or HTML/CSS: a CAPITALS heading must be
    letters and spaces only, with at least 6 letters. Those skills stay normal CV lines."""
    text = line.rstrip(":").strip()
    words = text.split()
    if not 1 <= len(words) <= 4 or re.search(r"\d", text):
        return False
    if line.endswith(":"):
        return True
    named = [w for w in re.split(r"\s*&\s*|\s+", text.casefold()) if w]
    if re.fullmatch(r"[^\W\d_]+(?:\s*&\s*|\s+[^\W\d_]+)*(?:\s+[^\W\d_]+)*", text) \
            and all(w in HEADING_WORDS for w in named) and not all(w in ("and", "of", "me") for w in named):
        return True
    return text.isupper() and bool(re.fullmatch(r"[^\W\d_]+(?:[ &][^\W\d_]+)*", text.replace(" & ", "&"))) \
        and len(re.findall(r"[^\W\d_]", text)) >= 6


LIST_SEPARATOR = r"[,;|]"


def is_word_list(line):
    """'Python, Docker, MySQL, Azure' or 'Bitbucket | VS Code | Azure' - several short items, not a sentence."""
    items = [i.strip() for i in re.split(LIST_SEPARATOR, line) if i.strip()]
    return len(items) >= 3 and all(len(i.split()) <= 4 for i in items)


def split_cv(cv_text):
    """Cut the CV into units. Each unit is one CV line:
       line    - the text shown to the judge and allowed as a quote (exactly as in the CV)
       section - the heading above it, so 'Docker' under SKILLS is understood as a skill
       parts   - what gets embedded: the whole line, plus each item of a word list, so 'Docker' is
                 not drowned by the 15 other tools on the same line. The best part counts.
    """
    units, section, open_bullet = [], "", False
    for raw in cv_text.splitlines():
        line = clean(raw)
        if not line or PLACEHOLDER.search(line) or len(re.findall(r"[^\W\d_]", line)) < 2:
            open_bullet = False
            continue
        if is_heading(line):
            section, open_bullet = line.rstrip(":").strip(), False
            continue
        starts_with_bullet = raw.strip()[:1] in BULLETS
        # PDF line wrap: the line continues the previous one if it starts in lower case,
        # or if the previous line was a bullet that did not end its sentence
        if units and units[-1]["section"] == section and not starts_with_bullet and (
                line[0].islower() or (open_bullet and not units[-1]["line"].endswith((".", "!", "?")))):
            units[-1]["line"] += " " + line
            continue
        units.append(dict(line=line, section=section))
        open_bullet = starts_with_bullet

    for unit in units:
        line = unit["line"]
        label, _, rest = line.partition(":")
        if rest and len(label.split()) <= 3 and is_word_list(rest):      # "Languages: Python, Java, Go"
            prefix, items = f"{unit['section']} {label}".strip(), rest
        elif is_word_list(line):
            prefix, items = unit["section"], line
        else:
            prefix, items = unit["section"], None
        whole = f"{unit['section']}: {line}" if unit["section"] else line
        unit["parts"] = [whole]                          # the whole line is always searchable
        if items:
            unit["parts"] += [f"{prefix}: {i.strip()}" if prefix else i.strip()
                              for i in re.split(LIST_SEPARATOR, items) if i.strip()]
    return units


# ---------------------------------------------------------------- word search (BM25)

def words(text):
    """Lower-case words cut to their first 6 letters, so word forms match in any language:
    development / developer / developed -> 'develo', Entwicklung / Entwickler -> 'entwic'.
    'Node.js' -> node, js."""
    return [t[:6] for t in re.findall(r"[^\W_]+", text.casefold()) if len(t) >= 2]


def word_scores(requirement, units):
    """BM25 score of every CV line for the requirement. Rare words in the CV weigh most."""
    docs = [words(u["line"]) for u in units]
    n = len(docs)
    average = sum(map(len, docs)) / n or 1
    df = Counter(w for doc in docs for w in set(doc))
    scores = []
    for doc in docs:
        counts, score = Counter(doc), 0.0
        for w in set(words(requirement)):
            if counts[w]:
                idf = max(0.0, math.log((n - df[w] + 0.5) / (df[w] + 0.5)))
                tf = counts[w]
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(doc) / average))
        scores.append(score)
    return scores


# ---------------------------------------------------------------- meaning search (embeddings)

# Every text is embedded only once per app session. The quick ranking (shortlist.py) embeds all CV
# lines; the judge step then finds them here instead of asking Ollama again. Same for requirements,
# which are the same for every CV of one job. Oldest entries are dropped beyond VECTOR_CACHE_LIMIT.
_vector_cache = {}
VECTOR_CACHE_LIMIT = 40_000          # about 330 MB at most for bge-m3 vectors


_cache_lock = threading.Lock()       # the app and the background checker share the cache


def embed(texts):
    with _cache_lock:
        known = {t: _vector_cache[(EMBED_MODEL, t)] for t in texts if (EMBED_MODEL, t) in _vector_cache}
    missing = list(dict.fromkeys(t for t in texts if t not in known))
    for start in range(0, len(missing), 64):              # Ollama is called outside the lock
        batch = missing[start:start + 64]
        for text, vector in zip(batch, client.embed(model=EMBED_MODEL, input=batch).embeddings):
            known[text] = array("d", normalise(vector))
    with _cache_lock:
        for text in missing:
            _vector_cache[(EMBED_MODEL, text)] = known[text]
        while len(_vector_cache) > VECTOR_CACHE_LIMIT:
            del _vector_cache[next(iter(_vector_cache))]
    return [known[t] for t in texts]


def normalise(vector):
    length = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / length for x in vector]


def similarity(a, b):
    return sum(x * y for x, y in zip(a, b))       # vectors are normalised, so this is the cosine


def meaning_scores(requirement_vector, part_vectors, part_owner, n_units):
    """Best score per CV line (a word list counts by its best item)."""
    best = [-1.0] * n_units
    for vector, owner in zip(part_vectors, part_owner):
        best[owner] = max(best[owner], similarity(requirement_vector, vector))
    return best


def top(scores, k, minimum=None):
    order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
    return [i for i in order if minimum is None or scores[i] > minimum]


def job_line_positions(cv_text, units):
    """Lines that describe a job (next to a date range, studies excluded). Found from dates, not words."""
    from cv_judging import extract_jobs, is_study      # imported here: cv_judging will import this file
    contexts = [j["context"] for j in extract_jobs(cv_text) if j["context"] and not is_study(j["context"])]
    return [i for i, u in enumerate(units) if any(c and c in u["line"] for c in contexts)]


def word_hits(requirement, units):
    """Lines found by the word search: the best TOP_WORDS lines, plus up to TOP_SENTENCE_WORDS more
    lines that are sentences. Short skill lists ('Languages: Python, SQL') score high on BM25 because
    they are short, and would otherwise crowd out the job line that really shows the skill."""
    scores = word_scores(requirement, units)
    chosen = top(scores, TOP_WORDS, minimum=0.0)
    extra = [i for i in top(scores, 15, minimum=0.0)
             if i not in chosen and not is_word_list(units[i]["line"])]
    return chosen + extra[:TOP_SENTENCE_WORDS]


def find_evidence(checklist_rows, cv_text, k=TOP_K):
    """{requirement id: [CV lines]} for every scored requirement, in CV order.
    Each line says which search found it: 'meaning', 'words' and/or 'job'."""
    from cv_judging import years_needed
    units = split_cv(cv_text)
    if not units:
        return {}
    parts, owner = [], []
    for index, unit in enumerate(units):
        for part in unit["parts"]:
            parts.append(part)
            owner.append(index)
    part_vectors = embed(parts)
    jobs = job_line_positions(cv_text, units)

    rows = [row for row in checklist_rows if row["weight"] > 0]
    requirement_vectors = embed([row["requirement"] for row in rows])
    found = {}
    for row, vector in zip(rows, requirement_vectors):
        meaning = meaning_scores(vector, part_vectors, owner, len(units))
        by = {}
        for i in top(meaning, k):
            by.setdefault(i, []).append("meaning")
        for i in word_hits(row["requirement"], units):
            by.setdefault(i, []).append("words")
        if years_needed(row["requirement"]):
            for i in jobs:
                by.setdefault(i, []).append("job")
        found[row["id"]] = [dict(units[i], score=round(meaning[i], 3), found_by=by[i], position=i)
                            for i in sorted(by)]
    return found


if __name__ == "__main__":
    # Self-test without Ollama: python retrieval.py
    CV = """[NAME]
PYTHON DEVELOPER MUSTERSTADT, GERMANY [PHONE]
Experienced with the latest cutting-edge development tools and procedures.
SKILLS
Python
MySQL, Docker, React, Azure, Git
HTML/CSS
Kubernetes
SQL
LANGUAGES
German (B1), English (C1)
WORK EXPERIENCE
Front-End Developer (Student Research Assistant) at Universität Musterstadt, Musterstadt
September 2022 — Present
• Developed responsive web applications using React, NextJS, and
TailwindCSS for internal research tools.
• Collaborated with senior developers to understand client requirements.
Python Developer at Example Tech, Musterstadt
April 2020 — July 2021
• Collaborated with clients to understand their business processes.
EDUCATION
MSc. in Computer Science, Universität Musterstadt, Musterstadt
November 2021 — Present
Skills: Excel, DATEV, SAP FI, Power BI
"""
    units = split_cv(CV)
    for u in units:
        print(f"{u['section']:16} | {u['line']}")
    lines = [u["line"] for u in units]
    sections = {u["line"]: u["section"] for u in units}

    # splitting
    assert words("Developer development developed APIs") == ["develo"] * 3 + ["apis"]
    assert "[NAME]" not in lines and "SKILLS" not in lines and "WORK EXPERIENCE" not in lines
    assert "HTML/CSS" in lines and "SQL" in lines and sections["Kubernetes"] == "SKILLS"   # capital skills are not headings
    assert "Developed responsive web applications using React, NextJS, and TailwindCSS for internal research tools." in lines
    assert "MSc. in Computer Science, Universität Musterstadt, Musterstadt" in lines
    assert "Python Developer at Example Tech, Musterstadt" in lines
    assert next(u for u in units if u["line"].startswith("MySQL"))["parts"][2] == "SKILLS: Docker"
    assert next(u for u in units if u["line"].startswith("Skills:"))["parts"][2] == "EDUCATION Skills: DATEV"
    assert is_word_list("Bitbucket | Visual Studio Code | Microsoft Azure Cloud Services | CI/CD")
    assert not is_word_list("Developed Python code for the algorithmic logic, and verified functions")
    assert is_heading("BERUFSERFAHRUNG") and is_heading("Skills:") and is_heading("EDUCATION & TRAINING")
    assert not is_heading("DATEV") and not is_heading("HTML/CSS") and not is_heading("AWS")
    for heading in ["Work experience", "Skills", "Tools", "Training & Certifications", "Hobbies & Interests",
                    "Technical Skills", "Berufserfahrung"]:
        assert is_heading(heading), heading
    for not_heading in ["Analytical skills", "Key Account Management", "Python", "Leadership and Collaboration skills",
                        "Automation."]:
        assert not is_heading(not_heading), not_heading

    # word search: rare words win, common words ("with", "experience") count little
    req = "Solid backend/API development experience with Python, .NET Core, Node.js"
    best = [lines[i] for i in top(word_scores(req, units), 3, minimum=0.0)]
    assert "Python" in best and "Python Developer at Example Tech, Musterstadt" in best, best
    assert not any("[PHONE]" in line for line in lines)                   # contact line left out
    assert lines.index("MySQL, Docker, React, Azure, Git") in \
        top(word_scores("Experience with Azure or other cloud platforms", units), 3)

    # job lines come from the dates, not from words
    jobs = [lines[i] for i in job_line_positions(CV, units)]
    assert jobs == ["Front-End Developer (Student Research Assistant) at Universität Musterstadt, Musterstadt",
                    "Python Developer at Example Tech, Musterstadt"], jobs
    # the word search keeps a real job line next to lines that only share rare words
    U = [dict(line=t, section="X") for t in [
        "Languages: Python, TypeScript, JavaScript, C#, SQL",
        "Frameworks: Python, Django, Flask, FastAPI, Celery",
        "Automation and integration of release tools.",
        "Test automation framework integration work.",
        "Integration and automation of build servers.",
        "Developed REST APIs and microservices in Python (FastAPI) and Node.js, deployed on Azure.",
        "Built a customer portal with React and TypeScript.",
        "Databases: SQL Server, PostgreSQL, Cosmos DB, MongoDB"]]
    q = "Solid Python skills for automation and integrations"
    before = top(word_scores(q, U), TOP_WORDS, minimum=0.0)
    after = word_hits(q, U)
    assert 5 not in before and 5 in after and len(set(after)) == len(after), (before, after)
    print("word hits ok")
    print("All checks passed.")
