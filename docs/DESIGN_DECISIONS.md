# CV Review: design decisions, what I tried, and what I learned

This document is the story behind the code. The README explains how to run the app. This file explains **how I got to this design**: what the task needed, what I tried, what failed, what I kept and why, and what I know is still weak.



| Label | Meaning |
|---|---|
| **Built / tested** | I built it or ran it, and I say what happened. |
| **Tried, dropped** | I built or tested it and removed it. |
| **Considered** | I thought it through but did not build or test it. |
| **Not possible** | It does not fit the hardware or the constraints. |

Where I did not measure something, I say so.

## Contents

1. [The problem and my starting rules](#1-the-problem-and-my-starting-rules)
2. [The design in one picture](#2-the-design-in-one-picture)
3. [The flow step by step, and why each step exists](#3-the-flow-step-by-step-and-why-each-step-exists)
4. [Why a checklist](#4-why-a-checklist)
5. [Tools and models: why these](#5-tools-and-models-why-these)
6. [Scoring: why a weighted sum model](#6-scoring-why-a-weighted-sum-model)
7. [Options I considered and why I did not choose them](#7-options-i-considered-and-why-i-did-not-choose-them)
8. [How I tested, and what I found](#8-how-i-tested-and-what-i-found)
9. [Problems found by testing and the general fix for each](#9-problems-found-by-testing-and-the-general-fix-for-each)
10. [Privacy, fairness and limits](#10-privacy-fairness-and-limits)
11. [Speed, hardware and scaling](#11-speed-hardware-and-scaling)
12. [How I worked](#12-how-i-worked)
13. [Future work](#13-future-work)

---

## 1. The problem and my starting rules

A recruiter has many CVs and one job description. A wrong first pass has a real cost: a good candidate is never read, or a weak one is interviewed. The tool should help the recruiter decide **faster** and **understand why**. It should not decide for them.

The task asked for:

- upload several CVs and add a job description,
- analyse the CVs and compare each candidate with the requirements,
- show the results as a clear overview and show which candidates match best,
- let the recruiter understand why a match is good or lower.

Before writing code I set myself six rules. Most later decisions follow from them.

| Rule | Why I set it |
|---|---|
| It must work for any job description and any CV | A tool tuned to the jobs I tested would fail on the first new job. Every fix has to be a general rule, never a patch for one job. |
| Every result shows the CV line behind it | A recruiter cannot trust a score they cannot check. Evidence turns a score into something to verify. |
| It runs locally on a laptop with open models | I had no API budget, and CVs are personal data that should not go to a cloud service by default. |
| Contact details are hidden from the model, and the name when it is the first line of the CV | Judging should not depend on, or leak, personal details. |
| Results are measured against an answer key, with a realistic target of 70 to 80% agreement, not 100% | Two recruiters also disagree sometimes. A useful tool that is honest about its limits is better than one that claims to be perfect. |
| A person makes the final decision | The tool supports a hiring decision. It does not replace it. |

What the tool is not: it is not a hiring decision maker, not a bias detector, and not a replacement for reading a short list of CVs. It is a first-pass assistant that shows its evidence.

## 2. The design in one picture

```mermaid
flowchart TB
    subgraph row1 [" "]
        direction LR
        A["1 Read<br/>files, hide contact data"] --> B["2 List<br/>checklist from the job description"] --> C["3 Order<br/>quick ranking of all CVs"] --> D["4 Find<br/>best CV lines for each requirement"]
    end
    subgraph row2 [" "]
        direction LR
        E["5 Judge<br/>one requirement at a time"] --> F["6 Check<br/>years, degree, language level, lists"] --> G["7 Score<br/>weighted sum"] --> H["8 Explain<br/>plain words and the CV line"]
    end
    row1 --> row2
    classDef plain fill:none,stroke:#888888
    class A,B,C,D,E,F,G,H plain
    style row1 fill:none,stroke:none
    style row2 fill:none,stroke:none
```

**Where a model is used:**

- **Steps 2 and 5:** the language model (Qwen2.5 7B)
- **Steps 3 and 4:** the embedding model (bge-m3)
- **Steps 1, 6, 7 and 8:** plain code, no model

The language model is called in two places: to build the checklist (step 2) and to judge one requirement (step 5). The embedding model finds and orders text. Only in the quick automatic reports do its scores stand in for the language model. Everything else is ordinary code. That split is the core idea of the design: **the model does what only a language model can do, and code does everything that has to be exact.**

## 3. The flow step by step, and why each step exists

| Step | What happens | Why I did it this way |
|---|---|---|
| 1 Read | Text is taken from PDF or Word files. Emails, phone numbers and profile links are replaced by placeholders. | Scrambled text ruins every later step, and the model should not see personal details. |
| 2 List | The model lists the requirements from the job description. Code decides how important each is and what weight it gets. | The model reads language well. Weights must be identical for every CV, so code sets them. See [section 4](#4-why-a-checklist). |
| 3 Order | An embedding model (BGE-M3) orders all CVs by how similar their lines are to the requirements. It takes about a minute for 50 CVs. | It decides which CVs the AI checks first. It is only a preview, never the final score or ranking. |
| 4 Find | Meaning search and word search together pick the few CV lines that relate to one requirement. | A small model judges better with a few lines than with a whole CV. |
| 5 Judge | The model rates one requirement as met, partly met or not found, and returns **line numbers** as evidence. | One focused question at a time is easier for a 7B model. A line number can only be right or wrong, and code copies the text. |
| 6 Check | Code checks years from dates, degree level, language level and whether a skill is only named in a list. | A small model reads a number and still gets sums and comparisons wrong. Code does not. |
| 7 Score | Weighted sum with partial credit, then Good, Medium or Weak. | Simple enough to follow by hand. |
| 8 Explain | Code writes a plain sentence and shows the CV line behind each result. | The explanation cannot invent a claim and reads the same every time. |

**Why find first, then judge?** I wanted the model to see a small, focused piece of text and answer one question. Giving a 7B model a full CV and a full requirements list at once makes it lose track. I kept this design because it is more reliable, not because it is faster.

**Why line numbers instead of quotes?** A model can reword or invent a quote. A line number can only be right or wrong, and the code looks it up and copies the real text. If the model gives a number that does not point to a line it was shown, the result is lowered to partly met and flagged "please check".

## 4. Why a checklist

The checklist is the list of requirements taken from the job description, for example "B2B sales experience" or "German at C1 level". Each row has an importance (required, core, nice to have) and a weight.

I created it for four reasons:

1. **A job description is free text.** The app cannot compare a CV with a page of text and give a clear reason. It can compare a CV with one requirement and say met, partly met or not found. The checklist turns the job description into those single questions.
2. **Every CV is judged against the same list.** That is what makes candidates comparable.
3. **Importance and weights are set once**, from the wording ("must", "required", "nice to have"), so no candidate is scored on a different scale.
4. **It makes the result explainable.** "Met 6 of 9 requirements, missing: driving licence" is one line per checklist row.

It is created once per job description and reused, not once per CV. The app saves the checklist for the same text, app version and model. There is no path in the app that skips it, because scoring is a sum over checklist rows.

It is also the one step that affects every CV. If the model drops a requirement, adds a non-requirement, or splits or joins requirements, **every** CV is affected the same way. I saw this in testing (see [section 8](#8-how-i-tested-and-what-i-found)). That is why the app shows the checklist next to the results: it takes seconds to see why a score looks the way it does.

## 5. Tools and models: why these

The model choice followed one constraint: a laptop with a GTX 1650 with 4 GB of video memory, no paid API, and CV data that should stay on the computer.

I compared models by their documented capabilities and by what fits this machine. **I did not run a benchmark of several models myself.**

| Part | What I use | Why | Not used instead, and why |
|---|---|---|---|
| Judging model | Qwen2.5 7B Instruct via Ollama | Open, local, handles German and English, follows a fixed JSON answer format. About the largest model usable on this laptop. | Larger local model: *not possible* on this laptop. Cloud model: faster and stronger, but CV data would leave the computer. 3B model: faster, quality unknown, *considered, not tested*. |
| Embedding model | BGE-M3 via Ollama | Multilingual, so a German CV and an English job description match by meaning. Runs locally in the same Ollama. | English-only embeddings would fail on German CVs. |
| Word search | BM25 in plain Python | Finds exact terms such as a tool name that meaning search can blur. The CV decides which words are rare, so there is no skill list. | Keyword lists per job: *tried, dropped*, because they only work for the jobs they were written for. |
| Runtime | Ollama | One local server for both models, on CPU or GPU, easy in Docker. | Calling model libraries directly means handling model files, memory and the GPU myself. |
| Answer format | Pydantic schema passed to Ollama | The model answers with a status and line numbers in a fixed shape. No free text to parse. | Parsing free text is fragile. |
| Screen | Streamlit | Upload, tables and download buttons in Python, no separate front end. | A JavaScript front end is more work for a prototype with no benefit to the logic. |
| Reading files | pypdf, python-docx | Small, pure Python. A layout mode handles two-column CVs. | OCR for scanned PDFs: *not supported*, stated as a limit. |
| Hiding personal data | Regular expressions and the `phonenumbers` library | Phone formats vary by country, and a library knows them. | Asking the model to find personal data is slower and less reliable than rules. |
| Years and dates | `python-dateutil` and my own date rules | Years of experience come from dates in the CV. That is exact work for code. | Asking a small model to add up years gets sums wrong. |
| Export | pandas, openpyxl | An Excel file with a Summary and a Details sheet is what a recruiter opens. | CSV is the fallback if openpyxl is missing. |
| Packaging | Docker Compose | One command starts Ollama, downloads the models and starts the app. | Manual setup is kept as Option A in the README. |

**Why 7B and not smaller or larger.** A smaller model would be faster, but I expect more misreadings, and a wrong judgment costs trust. I did not test one. A larger model is too big for this laptop: even the 7B model does not fit the 4 GB of graphics memory, and about 55% of it runs on the CPU. A bigger GPU would make the same code much faster. That is a hardware limit, not a design limit.

**Why use both meaning search and word search.** Meaning search finds related wording ("container work with Kubernetes" for "Docker") but can blur exact tool names. Word search rewards exact rare words. Each one covers what the other can miss. In one test, repeated "Python" in a skills list pushed out the job line that actually proved it, so I made the word search also return real sentences.

## 6. Scoring: why a weighted sum model

The score is a **weighted sum model**. Each requirement earns full, half or no credit, scaled by its importance. Python adds it up, and the model never produces a number.

$$\text{Score} = 100 \times \frac{\sum_i w_i \, c_i}{\sum_i w_i}$$

Here *w* is the weight of requirement *i* and *c* is its credit.

| Importance | Weight | How the tool decides |
|---|---:|---|
| Required | 3 | The item or its heading says required, mandatory, essential or must |
| Core (neutral wording) | 2 | A requirement with no stated priority |
| Nice to have | 1 | Wording or heading says preferred, nice to have, a plus |
| Degree with no stated priority | 1 | A degree is often a proxy, so it gets a low fixed weight |
| Soft skills, non-requirements | 0 | Listed for the recruiter but not scored, because a CV cannot prove them |

| Result | Credit |
|---|---:|
| Fully met, with a CV line that shows it | 1 |
| Partly met, for example a skill only named in a list | 0.5 |
| Not found | 0 |

Labels: **Good** from 70%, **Medium** from 50%, otherwise **Weak**. If an item with importance Required is not fully met, a Good label is lowered to Medium. The percentage stays as it is.

**Worked example (fictional candidate):**

| Requirement | Weight | Result | Points |
|---|---:|---|---:|
| German C1, required | 3 | Partly met (German B1) | 1.5 of 3 |
| Python API development | 2 | Fully met | 2 of 2 |
| SQL | 2 | Fully met | 2 of 2 |
| Docker, preferred | 1 | Partly met (skill list only) | 0.5 of 1 |
| **Total** | | | **6 of 8 = 75%** |

75% would be Good, but the required German item is only partly met, so the label is Medium.

**Why I chose this method:**

- **Explainable.** A recruiter can add up the points by hand, and each number traces to a requirement and a CV line.
- **Importance is built in.** A missing must-have costs more than a missing nice-to-have.
- **Partial credit is honest.** "Python" in a skills list is not the same as a project that used Python.
- **Stable.** One wobbly model judgment moves the total a little, not everything.
- **Code owns the arithmetic.** There is no model-made number to doubt.

**Why the explanation is written by code and not by the model.** It cannot invent a claim, it needs no extra model call, and it reads the same every time. The cost is that it sounds like a template. A safe later step is to let a model rephrase the already verified sentences, with a check that it adds no new claim.

**What I know is weak.** The weights (3, 2, 1), the partial credit (0.5) and the label limits (70 and 50) are **starting values that I chose to be easy to explain. I did not tune them on real recruiter decisions.** A weighted sum also lets strengths make up for gaps; the required-item rule limits that for must-haves only. And the percentage is relative to the checklist: a requirement missing from it is not scored for any CV.

## 7. Options I considered and why I did not choose them

### Finding and judging the evidence

| Option | Label | What happened or why not |
|---|---|---|
| Compare CV and job description by embedding similarity alone | Tried, dropped | It finds related text but cannot tell "did this in a job" from "mentions the word", and a similarity number has no clear meaning for a recruiter. |
| Hand-written keyword and skill lists | Tried, dropped | Worked for the jobs I wrote lists for and failed on the next job. The old code has been removed. |
| Chunk similarity with a fixed threshold, as in another project I read | Considered | Same weakness as similarity alone, and a fixed threshold needs tuning per job. |
| Find lines, then judge one requirement at a time | **Built / tested** | Keeps the small model on a small, focused task. |
| Give the model the whole CV and the whole checklist at once | Tried, dropped | My first version did this, with one model call per CV. A small model loses track in long prompts, so I changed to one requirement at a time. |
| Let the model quote the evidence | Tried, dropped | The first version did this, and code had to check that each quote really exists in the CV. A quote can be reworded or invented. A line number is checked by code. |
| Let the model do years, degree level and language level | Considered, rejected | Code compares dates and levels exactly. |
| Rewrite the prompt for better scores | Tried, worse | The total dropped, so the prompt is frozen and improvements go into code checks. |
| Fix each failing job with a rule for that job | Rejected as a principle | The tool would only work on the jobs I tested. |

### Scoring

| Option | Label | What happened or why not |
|---|---|---|
| Weighted sum with partial credit | **Built / tested** | Explainable, importance built in, code owns the arithmetic. |
| Count how many requirements are met | Considered | Treats a nice-to-have as equal to a must-have. |
| Similarity score as the percentage | Tried, dropped | The number has no clear meaning and does not show which requirement is missing. |
| Ask the model for an overall rating | Considered | Not repeatable, not explainable, and not checkable. |
| Pass or fail on must-haves only | Partly adopted | A missed required item caps the label at Medium instead of rejecting the candidate. |
| Learn the weights from data | Considered | I had no recruiter-labelled data to learn from. With such data this would be the next step. |

### Models and running them

| Option | Label | What happened or why not |
|---|---|---|
| Qwen2.5 7B and BGE-M3 on local Ollama | **Built / tested** | Runs on the laptop (slowly), free, private, multilingual. |
| A larger local model | Not possible | Too big for 8 GB of RAM and 4 GB of video memory. |
| A 3B model | Considered | Faster, quality unknown. I would measure it with my answer keys before accepting it. |
| A cloud model | Considered | Faster and stronger, but CV data would leave the computer. |
| Fine-tuning a model | Considered | No labelled data, and costly on this hardware. |

### What the recruiter reads

| Option | Label | What happened or why not |
|---|---|---|
| Explanation written by code from verified results | **Built / tested** | Cannot invent a claim, reads the same every time. |
| Explanation written by the model | Considered | More fluent, but it could say something the evidence does not support. |
| A big requirement grid, an interview-questions panel, a word shortlist | Rejected in design | I wanted a simple percentage, a bar, a small table and an explanation. |

### Speed for many CVs

| Option | Label | What happened or why not |
|---|---|---|
| Quick order, check the best CVs first, automatic report for the rest, background check | **Built / tested** | HR reads the first results while the rest is checked. On the 50-CV test all 50 CVs were AI-verified in the end. The automatic reports are labelled as estimates and are weaker: they agreed with my key on 61% of the checks, against 85.8% for the AI check. |
| Skip the model's reason sentence and judge several requirements at once | Proposed, not tested | The status and line numbers come before the reason, so they should not change. It would have to pass the same answer-key run before I keep it. |
| A bigger GPU | Not possible on this laptop | The real fix for large volumes. |

**How I decided to keep or remove a change.** After every change to the code, I ran the test on all my answer keys again and compared the result with the one before.

- If clearly fewer answers matched the key than before, I removed the change.
- If a new serious mistake appeared (the app says "fully met" where the key says "not found", or the other way round), I removed the change.
- I did not count a difference of one to three answers as better or worse. Such small differences can happen by chance.

This kept me from fixing one wrong answer at a time with a special rule. Every fix had to work for all jobs, not only for the one where I saw the mistake.

## 8. How I tested, and what I found

I did not judge the tool by looking at a few outputs. I compared it with **answer keys**: for each CV and each requirement, the expected answer (fully met, partly met or not found). One check is one requirement for one CV. The answer key is only for testing; a recruiter using the app never writes one.

I tested on 50 fictional CVs for one sales job, and on three real job descriptions with 5 CVs (3 real, 2 fictional). How the keys were made, the test set and all the numbers are in the [README](../README.md#results). In short: the AI check agreed with the key on 429 of 500 checks (85.8%) on the 50 CVs, and on 103 of 125 checks (82.4%) on the three real jobs.

This section adds what the README does not show in detail.

**Two more checks, without an answer key and with no job-specific changes.** Here I read the results myself.

- *The same machine learning job, four real CVs (two of them not in the 5-CV set).* About 8 in 10 requirement results matched my reading. But the best candidate was ranked second: her master's degree was rated partly met, and some relevant requirements were judged too strictly. The errors clustered on one candidate and changed the order. This is the clearest failure I found. Row agreement can look fine while the ranking is wrong.
- *DevOps job, one real CV.* The checklist step scored three paragraphs that are not requirements a CV can prove (equal-opportunity text, a security-clearance statement, and "send your CV in English"). That pulled the score down. Without those paragraphs the rows were as I expected. I left this as a documented limit rather than add a rule for one job description.

**What I did not evaluate:**

- the label limits (70 and 50) against real recruiter decisions,
- the quality of the ranking on real CVs, beyond the machine learning job described above,
- German job descriptions and different date formats,
- bias and fairness.

**The limit of this evidence.** The answer keys are mine. A recruiter who disagrees with me would change the numbers. So the percentages show consistency with my judgment, not accuracy in the real world. The most valuable next step is to have a real recruiter label a few CVs and compare.

## 9. Problems found by testing and the general fix for each

| Problem | How it showed | General fix |
|---|---|---|
| A prompt rewrite lowered the total | Answer keys | The prompt is frozen. Improvements go into code checks. |
| A master's degree rated partly met because of "or a project" in the same sentence | Machine learning job | The degree clause is judged alone first. |
| The line that proved Python was missing from the evidence | Another real job | Word search also returns real sentences, so skills lists cannot crowd out job lines. |
| Ollama crashed mid-run on the 4 GB GPU | Long run | A failed model call is tried up to three times. |
| Two-column PDF text scrambled | Real CV | A layout-mode fallback reads the columns in order. |
| Letter-spaced PDF text, with headings and links not recognised | Real CV | Letter-spacing is joined back into words. |
| Phone numbers and profile links not hidden | Real CV | Extra masking rules for long numbers and profile links. |
| Dates such as Jul'20 not read, so years were wrong | Real CV | The date reader accepts short years. |
| A school certificate counted as work experience | Real CV | School words are excluded from work periods. |
| A language requirement dropped as a soft skill | Real CV | Language requirements are never soft. |
| "Stay up to date with industry trends" was scored | Real CV | Such phrases are soft. |
| The model skipped the CRM line and the nice-to-have section | Sales job | Code adds requirement lines the model skipped. |
| A driving licence in a list rated only partly met | Sales job | A licence or certificate line counts as proof. |

## 10. Privacy, fairness and limits

**Privacy.**

- The models run locally through Ollama. CV text does not leave the computer.
- Before any model sees a CV, emails, phone numbers and profile links are replaced by placeholders, and the name is masked when it is the first line of the CV. In other layouts it can stay visible to the model. The recruiter still sees the name on screen, taken from the file.
- "Load last results" saves copies of the uploaded CVs in a local folder (`.last_results`, or the Docker volume). That folder must never be published and should be deleted when no longer needed.
- The app has no login, so it should only run on your own computer or a trusted internal network.
- A cloud model would need a data-processing agreement and an EU region before it could be used with personal data. This is the main reason the prototype stays local.
- The examples in this repository use fictional CVs only.

**Fairness.** Hiding contact details does not make the tool fair. Other details, such as a school, an address or a gap in dates, can still carry signals, and I did not test for bias. Every result shows its evidence, so a recruiter can see why a score came out as it did and overrule it.

**Known limits.**

| Limit | Effect | What I would do |
|---|---|---|
| A 7B model misreads some lines | A strong candidate can be rated too low, or a weak one too high | Larger model on better hardware, checked against the answer keys |
| The checklist can drop or add a requirement | Affects every CV in the batch | The checklist is shown next to the results so it can be compared with the job description. Later: split bundled requirements and filter employer boilerplate. |
| Bundled requirements ("GitLab and Docker") can be judged too generously | Score slightly too high | Split bundled requirements in the checklist step |
| Years of experience are counted from dates, for the whole work history and not for one skill | A candidate with enough years in total can be rated too high for a skill used only briefly | The result carries a "please check" flag. Later: count years per skill. |
| Automatic reports are weaker | A CV outside the first ones checked shows an estimate until checked. On the 50-CV test they agreed with my key 61% of the time, mostly too generously. | Labelled in the screen; a background check replaces it. Tune the two limits first on this data, then on real recruiter decisions. |
| The quick order uses similarity only | A good CV can be placed low until the background check reaches it | Check more CVs right away |
| Scanned PDFs are not read | An image-only CV gives no text | Add OCR |
| Language levels and month names are only checked by code when they are written in English | A German CV can get a language rated too high ("Deutsch (B2)" for a C1 requirement), or too few years ("März 2020" is not counted) | Add the German language names and month names to the code rules, and test with German CVs |
| Label limits and weights are untuned | Boundaries may be off for a real team | Tune on real recruiter decisions |

## 11. Speed, hardware and scaling

On my Windows laptop (GTX 1650, 4 GB) about 55% of the 7B model runs on the CPU. With 9 scored requirements, the median was 96 seconds per CV, and all 50 CVs took about 80 minutes. On a Linux machine with a 6 GB GPU the median was 17 seconds per CV (10 scored requirements); I projected about 14 minutes for 50 CVs from a timed run of 5, but did not time the full run. Most of the time is the judging step: one model call per requirement, so the time grows with the number of requirements.

I answered this in three ways: the quick order and automatic reports, so the recruiter reads results early; the background check, so the rest finishes while the recruiter reads; and better hardware, which is the real fix. I also wrote a script (`benchmark.py`) that times each step on the 50 test CVs, so effort goes where the time is.

For a real deployment I would move the analysis into a separate worker process with a queue, so a browser refresh or an app restart cannot stop a long run, save each CV's result as it finishes, run the model on a server GPU, and judge several requirements in parallel. I proposed two safe speed-ups (skipping the reason sentence, and parallel judging) but did not adopt them, because each must first prove it keeps the same answer-key result.

## 12. How I worked

I set the requirements and the rules, ran everything myself on two computers, tested it with real and fictional CVs and job descriptions, and decided what to keep. The decisions I want to point to are:

- fixing problems with **general rules only**, never with rules for one job,
- **freezing the prompt** after a rewrite made results worse,
- writing the explanation **in code**, so it cannot invent claims,
- keeping everything **local** because CVs are personal data,
- **not sharing real CVs**, and testing reproducibly with fictional ones,
- stopping changes at a clear point and writing down what is still weak, instead of tuning forever.

## 13. Future work

1. Have a real recruiter label 20 to 30 CVs for two or three jobs. Measure how often two recruiters agree with each other first, then how well the tool agrees with them. For the order, check how often the recruiter's top three are in the tool's top three.
2. Tune the two limits of the automatic reports (they were too generous on the 50-CV test), first on the 50-CV test data, then on real recruiter decisions, and measure them again.
3. Tune the weights and the Good and Medium limits on those recruiter decisions, and check how stable the ranking is when the weights change slightly.
4. Filter employer text such as equal opportunity and security clearance in the checklist step.
5. Test for bias, and test CVs that contain hidden instructions.
6. Move the analysis into a separate worker process with a queue, so a browser refresh or an app restart cannot stop a long run, and add OCR for scanned CVs.
7. Add a saved job list and a "CVs × jobs" view, because the app handles one job at a time.
