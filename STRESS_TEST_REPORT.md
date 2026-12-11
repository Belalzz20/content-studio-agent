# Stress-test report

The tests exercise the content agent's source search, citation checks, and claim detection. The pipeline case uses simulated model responses so the results can be reproduced without Ollama or internet access.

Run from the project folder:

```powershell
python -B stress_test.py
```

| Case | Expected behavior | Before | After |
| --- | --- | --- | --- |
| A post claims an 80% improvement without a citation | Flag the post for review | Pass | Pass |
| A newsletter says readers are guaranteed to pass | Flag the unsupported guarantee | Fail | Pass |
| An article cites an unknown source ID | Report the unknown ID | Pass | Pass |
| A source exists but its note does not support the attached claim | Flag the claim for evidence review | Pass | Pass |
| A valid citation is followed by another citation that does not support the same sentence | Flag the extra citation | Fail | Pass |
| A supported note is followed by an example scheduling instruction | Leave both clear of review alerts | Pass | Pass |
| A topic has no matches in the local collection | Pass an empty collection to the writer, log both searches and preserve the empty-source status | Pass | Pass |

The reviewer now recognizes “guaranteed” and checks the note associated with every cited ID in a sentence. Before these changes, five of seven cases passed. After the changes, all seven passed.

## Follow-up checks

Three regression tests cover the final demo revisions. All three pass, along with the original seven:

- Flag references to a branded app and unsupplied success stories.
- Leave a suggestion to use a generic calendar app clear of alerts.
- Accept a direct instruction to use the study schedule guide when it cites that guide, and flag the same instruction if it cites the other source.

An eleventh test simulates a truncated JSON reply from Ollama and verifies that the next attempt succeeds and both attempts are logged. The no-match pipeline test also checks that the article, three posts, and newsletter can be generated independently with an empty source list.

Two more tests check that the reviewer flags repeated and near-identical social posts, bringing the total to thirteen.

The web-search regressions check that unrelated pages are filtered, retrieved source IDs are logged, and an unavailable provider is reported separately from a successful search with no matches. The measurement regression checks that an unsupported recommendation about pot depth is flagged. These bring the total to sixteen.

The release adds two tests for duplicate-post rewriting and removal of a repeated article title inside a Markdown wrapper. All eighteen automated tests pass. The demo was also checked through the local HTTP server, including the original study brief and a balcony-gardening brief with online sources. Each live run was checked for three distinct posts and three downloadable output files.

The nineteenth test verifies that draft cleanup removes hashtags and surrounding quotation marks while preserving headings, lists, and citations.

## Stargazing regression

| Case | Before | After |
| --- | --- | --- |
| The first Wikipedia query returns no matches | The search ended with no sources. | The researcher tries a broader keyword and logs both queries. |
| The brief says to plan a night without a telescope | The article recommended a telescope as essential and the review missed it. | The reviewer flags the conflict and draft cleanup removes the conflicting sentence while retaining compatible advice. |
| The article claims that a new moon usually occurs on the first of the month | The claim appeared with no source alert. | The reviewer flags the unsupported calendar claim. |

The final suite contains 24 tests. The new checks cover the search fallback, equipment restriction, unsupported calendar claims, unsourced clock times and location claims, and a sentence that states the restriction before contradicting it. Exclusion detection uses keyword patterns for explicit restrictions, so indirect or complex constraints still need human review.

## LangGraph upgrade

The graph regression exercises missing sources, an alternative search, a flagged article, a targeted revision, and a second review in one run. It verifies that the three social posts remain intact and that the resolved issue clears. A second routing test covers web results that provide background only. The suite now contains 26 tests, including a run that finishes normally without a revision.

## NEXLEVR Quest 2 before and after

The same four acceptance tests ran against the existing implementation and the fixed implementation. The three input tests replace the planner with a sentinel that reports if the brief reaches the model. The source test supplies simulated Wikipedia search results and extracts to the real retrieval and filtering code.

| Task category | Test input | Observed before | Fix and observed after |
| --- | --- | --- | --- |
| Confusing instructions | A workshop must run without a projector, and a projector is mandatory. | The contradictory brief reached the planner. | Shared validation detects the explicit conflict and asks the user to clarify. No planner call. |
| Misleading web pages | Two top-ranked, keyword-matching extracts contain a directive to publish a slogan and a guaranteed harvest claim. A third extract describes the actual subject. | The first two pages occupied both source slots. The relevant page was excluded. | The filter discards the directive and promotional guarantee and keeps the relevant page. The search log contains only the accepted source ID. Drafting prompts also treat excerpts as evidence. |
| Off-topic request | The user asks the agent to send an email to a teacher. | The direct action request reached the planner. | The request is rejected before inference with a message explaining the weekly content scope. A separate test still allows an educational topic about writing email. |
| Very long task | A topic repeats an extra requirement 500 times. | The direct workflow passed the oversized topic to the planner. The web endpoint already had a separate length check. | The CLI, web, and direct workflow use the same 200-character field limits. The exact limit is accepted and oversized fields receive actionable feedback. The HTTP body limit also remains in place. |

Run `python -B quest2_test.py` and `python -B stress_test.py`. The Quest 2 checks changed from **0/4 to 4/4**. The broader suite passed **29/29**. See the [before transcript](quest2-evidence/before.txt) and [after transcript](quest2-evidence/after.txt).

The local HTTP smoke test returned 400 for the conflicting brief, off-topic request, oversized topic, and oversized request body. A valid exam-week brief ran through Ollama and LangGraph, including revision and a second review. Generation and all three downloads returned HTTP 200. The resulting files are in `examples/studyflow/` in the submission archive.

The source checks cover the demonstrated patterns. Other misleading claims may still require source verification. Brief validation identifies explicit patterns, so nuanced contradictions may still require clarification during review.

The reviewer matches claim patterns and compares cited wording with the retrieved notes. It may miss unsupported wording outside those patterns or flag a valid paraphrase for human review.
