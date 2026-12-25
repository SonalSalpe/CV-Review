# Test data: Key Account Manager

One job description and 50 fictional CVs. All people, companies, e-mail addresses and phone numbers are invented.

| File | What it is |
|---|---|
| `JD6_Sales_Key_Account_Manager.docx` | The job description |
| `cvs/` | 50 CVs: 35 DOCX and 15 PDF, 38 in English and 12 in German |
| `extras/CV_Max_Scanmann_scanned.pdf` | A scanned CV with no text. The app should report it as unreadable. |
| `answer_key_jd6.csv` | The expected answer for each CV and requirement (500 rows). 22 rows are marked `UNSURE`. |
| `overview.csv` | One row per CV: its group, expected fit and what it tests |
| `make_test_cvs.py` | The script that creates the CVs, the answer key and the overview |

How to run the test and the results: see the [main README](../../README.md#results).