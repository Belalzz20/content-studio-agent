# Content Studio

A local AI content agent for the NEXLEVR Agentic AI Developer advanced track. Give it a brand, audience, and weekly topic. LangGraph routes planning, source retrieval, drafting, and review. The output contains an article, three social posts, a newsletter, evidence, and issues for human review.

## Run the demo

Install Python 3.10 or later and start Ollama. From the project folder:

```powershell
python -m pip install -r requirements.txt
ollama pull qwen2.5:1.5b
python web.py
```

Open [Content Studio](http://127.0.0.1:8765/), enter a brief, and select **Generate**. Keep the terminal open while using the page. The timer runs while the local model works. If port 8765 is already in use, run `python web.py --port 8766` and open the printed address.

If you already have the project's Windows virtual environment, run `.\.venv\Scripts\python.exe web.py`. Open **LangGraph workflow** in the results to see which stages ran.

| Field | Demo brief with local references | Demo brief with online references |
| --- | --- | --- |
| Brand | StudyFlow | Balcony Bloom |
| Audience | Students | Beginners with small apartment balconies |
| Weekly topic | Preparing for exam week | How to set up a small balcony herb garden using three pots |

## Outputs

The page shows the drafts, clickable citations, source notes, review findings, and tool calls. Each run creates a separate directory in `output/` with three downloadable files:

- `content_pack.md` contains the article, three posts, newsletter, and source links.
- `tool_calls.json` records source searches and model calls, including retries and any duplicate-post fallback.
- `review_report.json` records suspected unsupported claims, unknown citations, brand assets that need verification, and repeated posts.

The browser demo checks a small local collection first. If it finds no local matches, it sends a short topic query to Wikipedia. When search returns no results or the model rates the web excerpts as background only, the graph can request one additional query. The wording of the drafts is generated locally. The review combines deterministic checks with a local model assessment. When a fixable issue appears, the graph can rewrite one section and run the review again. Remaining findings stay in the report. Read the cited passage and the review report before using the drafts.

## Checks and design

```powershell
python -B stress_test.py
python -B quest2_test.py
```

The tests use simulated model replies and do not require an internet connection after dependencies are installed. See [the stress-test report](STRESS_TEST_REPORT.md) for the cases and fixes. `main.py` defines the LangGraph state, nodes, and conditional edges. `researcher.py` retrieves sources, `model.py` handles local inference, and `reviewer.py` applies deterministic checks. `web.py` serves the local demo and downloads.

An optional CLI run uses the same pipeline:

```powershell
python main.py --model qwen2.5:1.5b --web-search --brand "Balcony Bloom" --audience "Beginners" --topic "How to set up a small balcony herb garden"
```

Use `python main.py --template` for the offline StudyFlow example. Regular CLI runs use Ollama.

For a portfolio or internship demo, show a complete generation, expand **Tool calls**, and open **Review** to explain one flagged claim. The [submission kit](SUBMISSION.md) includes the demo outline and drafts for the submission post and email. The original program submission checklist is available on the [NEXLEVR rules page](https://www.nexlevr.app/rules).
