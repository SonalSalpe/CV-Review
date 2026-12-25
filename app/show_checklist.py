"""Show the requirement checklist the tool makes for a job description. No CV needed.
"""
import sys

from jd_checklist import create_jd_checklist
from try_retrieval import read

rows = create_jd_checklist(read(sys.argv[1]))
print(f"{len(rows)} requirements\n")
for r in rows:
    print(f'{r["id"]:5} {r["importance"]:11} weight {r["weight"]}   {r["requirement"]}')
    print(f'      from the JD: "{r["jd_quote"][:110]}"')
    if r["flags"]:
        print(f'      check: {r["flags"]}')
print("\nFor the answer key, req_key is a short piece of the requirement text, lower case, e.g. 'sap'.")
