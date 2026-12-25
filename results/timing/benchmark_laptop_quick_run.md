### Benchmark (2026-12-18)

**System**

| | |
|---|---|
| OS | Windows 11 |
| Python | 3.13.9 |
| CPU | Intel64 Family 6 Model 158 Stepping 10, GenuineIntel |
| CPU cores | 8 |
| GPU | NVIDIA GeForce GTX 1650, 4096 MiB |
| Ollama | not reachable |
| LLM | qwen2.5:7b |
| Embedding model | bge-m3 |
| Placement: bge-m3:latest | 100% GPU |

**Run:** 50 CVs, 10 requirements

| Step | CVs | Total | Per CV | Note |
|---|---|---|---|---|
| 1. Checklist from the JD (Qwen) | - | 225.4 s | - | fresh |
| 2. Read + redact | 50 | 1.5 s | 0.0 s |  |
| 3. Quick ranking (bge-m3) | 50 | 181.6 s | 3.6 s | includes embedding every CV line once |
| 4. Automatic reports (no LLM) | 50 | 1.6 s | 0.0 s | embeddings already cached |
