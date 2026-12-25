### Benchmark (2026-12-18)

**System**

| | |
|---|---|
| OS | Windows 11 |
| Python | 3.13.9 |
| CPU | Intel64 Family 6 Model 158 Stepping 10, GenuineIntel |
| CPU cores | 8 |
| GPU | NVIDIA GeForce GTX 1650, 4096 MiB |
| Ollama | 0.40.24 |
| LLM | qwen2.5:7b |
| Embedding model | bge-m3 |
| Placement: qwen2.5:7b | 45% GPU / 55% CPU |

**Run:** 50 CVs, 10 requirements

| Step | CVs | Total | Per CV | Note |
|---|---|---|---|---|
| 1. Checklist from the JD (Qwen) | - | 0.0 s | - | from cache: delete .checklist_cache to time a fresh run |
| 2. Read + redact | 50 | 0.9 s | 0.0 s |  |
| 3. Quick ranking (bge-m3) | 50 | 56.4 s | 1.1 s | includes embedding every CV line once |
| 4. Automatic reports (no LLM) | 50 | 1.8 s | 0.0 s | embeddings already cached |
| 5. AI check (Qwen) | 50 | 4789.9 s | 95.8 s | 9 scored requirements, one call each; first CV includes model loading |

**AI check per CV:** median 2 min (min 79 s, max 2 min). Projection:
- 50 CVs: every CV AI-checked takes about 80 min. With the shortlist (top 10 AI-checked, the rest automatic), first results after about 17 min; the background check finishes the rest after about 80 min in total.
- 100 CVs: every CV AI-checked takes about 2.7 h. With the shortlist (top 10 AI-checked, the rest automatic), first results after about 18 min; the background check finishes the rest after about 2.7 h in total.
