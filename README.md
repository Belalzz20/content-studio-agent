# Content Studio

Content Studio is a local AI content agent built for the NEXLEVR Agentic AI Developer Advanced track. It takes a brand, an audience, and a weekly topic and produces an article draft, three social posts, and a newsletter.

LangGraph coordinates planning, research, writing, and review. The agent can try a different search when the evidence is weak, revise a flagged section, and review it again. The interface shows the workflow that actually ran, the sources it retrieved, and the issues that still need attention.

![Content Studio showing the StudyFlow brief and generated article](screenshots/01-content-pack.png)

## What it does

- **Plans** a weekly content pack from the brief and identifies explicit requirements.
- **Researches** a small collection of local references and searches Wikipedia when local references do not match.
- **Writes** an article draft, three social posts, and a newsletter using a local Qwen model through Ollama.
- **Reviews** drafts for unsupported claims, citation problems, repeated posts, and conflicts with the brief. LangGraph can send a flagged section back for revision and review it again.
- **Exports** the content pack, tool-call log, and review report as separate downloads.

## Run locally

You need **Python 3.10+** and **Ollama** running on your machine. From the project folder, run:

```powershell
python -m pip install -r requirements.txt
ollama pull qwen2.5:1.5b
python web.py
```

Open [Content Studio](http://127.0.0.1:8765/) and keep the terminal open while using the app.

### Try a sample brief

| Field | Example |
| --- | --- |
| Brand | `StudyFlow` |
| Audience | `Students` |
| Weekly topic | `Preparing for exam week` |

Click **Generate**. When the drafts appear, open **Sources**, **Review**, **LangGraph workflow**, and **Tool calls** to inspect the run.

## Demo screenshots

| Screenshot | What it shows |
| --- | --- |
| [Social posts and newsletter](screenshots/02-social-posts-and-newsletter.png) | Three social drafts and one email draft generated from the same brief |
| [Sources, review, and workflow](screenshots/03-sources-review-and-workflow.png) | Retrieved references, a citation alert, and the revision and second review stages |
| [Tool calls and downloads](screenshots/04-tool-calls-and-downloads.png) | Model and search calls, a revision attempt, and the three downloadable files |

The example run kept its original draft after checking the proposed revision. The remaining citation alert stayed visible in **Review**.

## Quest 2 · Stress-testing the agent

I ran the same four acceptance tests before and after the fixes. **All four failed on the original implementation and all four passed after the changes.** The broader regression suite also passed **29 tests**, for **33 passing tests** in total.

| Test case | Before | After |
| --- | --- | --- |
| Conflicting instructions | A brief that both required and excluded a projector reached the planner. | The app asks the user to resolve the conflict before calling the model. |
| Misleading web pages | Two simulated excerpts with promotional or instructional text occupied the available source slots. | The filter discards those excerpts and keeps the relevant result. |
| Off-topic action request | A request to send an email reached the planner. | The app explains that it drafts weekly content and asks for a topic. |
| Very long task | An oversized topic reached the planner through the direct workflow. | The web app, CLI, and direct workflow apply a shared limit of 200 characters per field. |

![The app detects conflicting projector requirements and requests clarification](screenshots/05-conflicting-brief-validation.png)

Read the [stress-test report](STRESS_TEST_REPORT.md) and the recorded [before](quest2-evidence/before.txt) and [after](quest2-evidence/after.txt) results.

### Run the tests

```powershell
python -B -m unittest -v quest2_test stress_test
```

The tests use simulated model replies and web results. Once the Python dependencies are installed, the test suite runs without Ollama or internet access.

## Output files

Each successful run saves three files in its own directory under `output/`.

| File | Contents |
| --- | --- |
| `content_pack.md` | Article, three social posts, newsletter, and source links |
| `tool_calls.json` | Search and model calls, retries, and revision decisions |
| `review_report.json` | Review findings and items that still need human attention |

See the [example content pack](examples/studyflow/content_pack.md), [tool-call log](examples/studyflow/tool_calls.json), and [review report](examples/studyflow/review_report.json).

## Project structure

| File | Role |
| --- | --- |
| `main.py` | LangGraph workflow and CLI |
| `brief.py` | Shared input validation |
| `researcher.py` | Local reference search, Wikipedia retrieval, and excerpt filtering |
| `model.py` | Local Ollama calls and response retries |
| `writer.py` | Draft generation, formatting, and duplicate-post handling |
| `reviewer.py` | Claim, citation, restriction, and repetition checks |
| `web.py` and `web.html` | Local web server and interface |
| `quest2_test.py` and `stress_test.py` | Quest 2 acceptance tests and broader regression tests |

## Limitations

Wikipedia excerpts can provide useful background while leaving specific claims unverified. Source filtering and brief validation cover the tested patterns. Review the draft and its cited passages before publishing.
