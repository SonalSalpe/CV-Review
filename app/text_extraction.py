import re

from pypdf import PdfReader
from docx import Document
from docx.text.paragraph import Paragraph


def extract_pdf_text(uploaded_file):
    uploaded_file.seek(0)
    reader = PdfReader(uploaded_file)

    pages_text = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text()

        if text is None or not text.strip():
            raise ValueError(
                f"No readable text found on page {page_number}. "
                "Please provide a text-based PDF or DOCX file."
            )

        pages_text.append(text)

    text = join_spaced_letters("\n\n".join(pages_text).strip())
    if looks_scrambled(text):
        # Designed two-column templates: the normal reading order splits "Jul'20 - Present" into
        # three lines, puts the dates far from the job titles and all headings at the end.
        # Layout mode keeps each line where it is on the page; the columns are then read one by one.
        try:
            layout = [split_columns(page.extract_text(extraction_mode="layout")) for page in reader.pages]
            text = "\n\n".join(layout).strip() or text
        except (TypeError, ValueError):     # older pypdf without layout mode: keep the normal text
            pass
    return text


def join_spaced_letters(text):
    """Some designed CVs put a space between every letter ("E D U C A T I O N", "g i t h u b . c o m").
    Then headings are not recognised and masking cannot find links and addresses. If most pieces of a
    line are single characters, a single space between two single characters is removed and a wider
    gap (2+ spaces) is kept as one word break. Normal lines are never touched."""
    fixed = []
    for line in text.splitlines():
        pieces = re.split(r"(\s+)", line.strip())
        words = pieces[0::2]
        if len(words) >= 5 and sum(len(w) == 1 for w in words) >= 0.7 * len(words):
            out, previous = words[0], words[0]
            for gap, word in zip(pieces[1::2], words[1:]):
                glue = len(gap) == 1 and len(previous) == 1 and len(word) == 1     # "E D U" -> "EDU"
                out += ("" if glue else " ") + word
                previous = word
            line = out
        fixed.append(line)
    return "\n".join(fixed)


# a line that is only a piece of a date range: "-", "Present", "Jul'20", "2019"
DATE_PIECE = re.compile(r"^\s*(?:[-–—]|present|current|now|heute|[A-Za-z]{3,9}\.?\s*['’]?\s*\d{2,4}|\d{4})\s*$",
                        re.I)


def looks_scrambled(text):
    return sum(bool(DATE_PIECE.match(line)) for line in text.splitlines()) >= 3


def split_columns(text):
    """Page text in layout mode, with two columns side by side -> the left column, then the right.
    The gap between the columns is found from the text itself: a position where (almost) no line
    has text, with text on its right in at least a fifth of the lines. Lines that run through the
    gap (a full-width header) stay in the left part, in their place."""
    lines = text.splitlines()
    filled = [line for line in lines if line.strip()]
    if len(filled) < 8:
        return text
    width = max(len(line) for line in filled)
    best, best_right = None, 0
    for x in range(int(width * 0.2), int(width * 0.8)):
        crossing = right = 0
        for line in filled:
            if len(line) <= x - 2:
                continue
            if line[x - 2:x + 2].strip():
                crossing += 1
            elif line[x + 2:].strip():
                right += 1
        if crossing <= 0.1 * len(filled) and right >= 0.2 * len(filled) and right > best_right:
            best, best_right = x, right
    if best is None:
        return text
    left, right_column = [], []
    for line in lines:
        if line[best - 2:best + 2].strip():
            left.append(line.strip())
        else:
            left.append(line[:best].strip())
            right_column.append(line[best:].strip())
    keep = lambda part: "\n".join(line for line in part if line)
    return keep(left) + "\n\n" + keep(right_column)

def extract_docx_text(uploaded_file):
    uploaded_file.seek(0)
    document = Document(uploaded_file)

    text_parts = []

    for item in document.iter_inner_content():
        if isinstance(item, Paragraph):
            text_parts.append(item.text)
        else:
            for row in item.rows:
                cell_texts = []

                for cell in row.cells:
                    cell_texts.append(cell.text)

                text_parts.append(" | ".join(cell_texts))

    return "\n\n".join(text_parts).strip()

def extract_text(uploaded_file):
    filename = uploaded_file.name.lower()

    if filename.endswith(".pdf"):
        return extract_pdf_text(uploaded_file)

    if filename.endswith(".docx"):
        return extract_docx_text(uploaded_file)

    raise ValueError("Please upload a PDF or DOCX file.")


if __name__ == "__main__":
    # Quick checks: python text_extraction.py
    assert join_spaced_letters("E D U C A T I O N") == "EDUCATION"
    assert join_spaced_letters("W O R K  E X P E R I E N C E") == "WORK EXPERIENCE"
    assert join_spaced_letters("g i t h u b . c o m / x y z  |  S i e g e n") == "github.com/xyz | Siegen"
    assert join_spaced_letters("Python developer at Acme, 2019 - 2021") == "Python developer at Acme, 2019 - 2021"
    assert join_spaced_letters("Skills: C, R, Go, Java, SQL, Git") == "Skills: C, R, Go, Java, SQL, Git"
    print("All checks passed.")
