import json
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from brief import MAX_BRIEF_FIELD, validate_brief
from main import after_research, run_pipeline
from model import generate
from researcher import research, search_wikipedia
from reviewer import excluded_items, review_content_pack
from writer import clean_article, clean_draft, honor_exclusions, write_social_posts


class AgentStressTest(unittest.TestCase):
    def test_brief_allows_an_article_topic_about_email(self):
        brief = validate_brief("Workshop Notes", "Beginners", "How to send an email to a teacher")
        self.assertEqual(brief["topic"], "How to send an email to a teacher")

    def test_brief_accepts_exact_length_limit(self):
        topic = "x" * MAX_BRIEF_FIELD
        self.assertEqual(validate_brief("Brand", "Beginners", topic)["topic"], topic)

    def setUp(self):
        self.sources = research(["study schedule"])["sources"]
        self.pack = {
            "blog": {"title": "Exam week", "body": "Pick one topic to review today."},
            "social_posts": ["Try a practice question.", "Plan your week.", "Check your notes."],
            "newsletter": {"subject": "StudyFlow", "body": "Schedule a review session."},
        }

    def review(self):
        return review_content_pack(self.pack, self.sources)

    def test_numeric_claim_without_source(self):
        self.pack["social_posts"][0] = "This practice improves recall by 80%."
        issue, = self.review()["issues"]
        self.assertEqual(issue["section"], "social_posts[1]")
        self.assertIn("supporting citation", issue["reason"])

    def test_unsupported_guarantee(self):
        self.pack["newsletter"]["body"] = "You are guaranteed to pass."
        self.assertEqual(self.review()["status"], "needs_review")

    def test_unknown_source(self):
        self.pack["blog"]["body"] = "Review one topic. [S99]"
        issue, = self.review()["issues"]
        self.assertIn("Unknown source ID: S99", issue["reason"])

    def test_measurement_without_evidence(self):
        self.pack["blog"]["body"] = "Choose pots at least 6 inches deep."
        self.assertEqual(self.review()["status"], "needs_review")

    def test_stargazing_exclusion_and_unsupported_calendar_claim(self):
        exclusions = excluded_items("Plan a stargazing night without a telescope")
        self.pack["blog"]["body"] = (
            "Start without a telescope. A basic telescope is essential. "
            "The new moon usually happens around the 1st of the month."
        )
        issues = review_content_pack(self.pack, [], exclusions=exclusions)["issues"]
        self.assertEqual(len(issues), 2)
        self.assertIn("restriction", issues[0]["reason"])
        self.assertIn("citation", issues[1]["reason"])
        filtered = honor_exclusions(self.pack["blog"]["body"], exclusions)
        self.assertIn("Start without a telescope.", filtered)
        self.assertNotIn("essential", filtered)

    def test_web_search_broadens_a_query_with_no_matches(self):
        source = {"id": "S3", "title": "Stargazing", "note": "Example note"}
        with patch("researcher.search_wikipedia", side_effect=[[], [source]]):
            result = research(["What can I look for in the sky?"], "city stargazing")
        self.assertEqual(result["sources"], [source])
        self.assertEqual([call["query"] for call in result["tool_calls"][-2:]],
                         ["city stargazing", "stargazing"])

    def test_exclusion_still_applies_when_same_sentence_acknowledges_it(self):
        sentence = "Plan a night without a telescope by using a small telescope."
        self.assertEqual(honor_exclusions(sentence, {"telescope"}), "")
        self.assertEqual(honor_exclusions("For equipment, a small telescope can be helpful.",
                                          {"telescope"}), "")
        self.assertEqual(honor_exclusions("- A pair of binoculars or a small telescope for a closer look.",
                                          {"telescope"}), "")
        self.assertEqual(honor_exclusions("For beginners, a telescope can be a great addition.",
                                          {"telescope"}), "")
        self.assertEqual(honor_exclusions("Bring a star map and start without a telescope.",
                                          {"telescope"}), "Bring a star map and start without a telescope.")

    def test_flags_exact_time_range_without_flagging_background_source_note(self):
        note = "Amateur astronomy is possible using the unaided eye, binoculars, or telescopes."
        self.pack["blog"]["body"] = f"The ideal time is between 22:00 and 02:00.\n\n{note} [S3]"
        issue, = review_content_pack(self.pack, [{"id": "S3", "note": note}],
                                     exclusions={"telescope"})["issues"]
        self.assertIn("22:00", issue["text"])
        self.assertIn("citation", issue["reason"])

    def test_flags_clock_time_and_specific_location_claim(self):
        self.pack["blog"]["body"] = (
            "Start stargazing at 9 PM. Visit Times Square, known for its minimal light pollution."
        )
        self.assertEqual(len(self.review()["issues"]), 2)

    def test_web_search_filters_unrelated_page_extract(self):
        hits = {"search": [
            {"pageid": 1, "title": "Herb garden"},
            {"pageid": 2, "title": "An unrelated novel"},
            {"pageid": 3, "title": "Herb Garden Adventures"},
        ]}
        extracts = {"pages": {
            "1": {"extract": "A garden can include herbs for culinary use."},
            "2": {"extract": "A novel by an English author."},
            "3": {"extract": "Herb Garden Adventures is a manga about growing herbs."},
        }}
        with patch("researcher.wikipedia_query", side_effect=[hits, extracts]):
            sources = search_wikipedia("balcony herb garden")
        self.assertEqual([source["title"] for source in sources], ["Herb garden"])

    def test_web_search_records_results_and_failures(self):
        source = {"id": "S3", "title": "Container garden", "note": "Example excerpt",
                  "url": "https://en.wikipedia.org/?curid=123", "kind": "web_excerpt"}
        with patch("researcher.search_wikipedia", return_value=[source]) as search:
            result = research(["Which herbs fit in containers?"], "herb container gardening")
        search.assert_called_once_with("herb container gardening")
        self.assertEqual(result["sources"], [source])
        self.assertEqual(result["tool_calls"][-1]["result_ids"], ["S3"])
        with patch("researcher.search_wikipedia", side_effect=URLError("offline")):
            result = research(["Which herbs fit in containers?"], "herb container gardening")
        self.assertEqual(result["web_status"], "unavailable")
        self.assertEqual(result["sources"], [])

    def test_existing_source_that_does_not_support_claim(self):
        self.pack["blog"]["body"] = "This schedule triples recall. [S1]"
        issue, = self.review()["issues"]
        self.assertIn("supports this wording", issue["reason"])

    def test_supported_note_with_extra_wrong_source(self):
        self.pack["blog"]["body"] = f'{self.sources[0]["note"]} [S1] [S2]'
        self.assertEqual(self.review()["status"], "needs_review")

    def test_supported_note_and_example_number(self):
        self.pack["blog"]["body"] = f'{self.sources[0]["note"]} [S1]\n\nOn day 2, pick one topic.'
        self.assertEqual(self.review()["issues"], [])

    def test_invented_brand_app_and_success_stories(self):
        self.pack["social_posts"][:2] = [
            "Try the StudyFlow app today.",
            "Read these success stories from our students.",
        ]
        report = review_content_pack(self.pack, self.sources, "StudyFlow")
        self.assertEqual(len(report["issues"]), 2)
        self.assertTrue(all("brand asset or story" in issue["reason"] for issue in report["issues"]))

    def test_generic_calendar_app_suggestion(self):
        self.pack["social_posts"][0] = "Use a calendar app to schedule your review."
        self.assertEqual(review_content_pack(self.pack, self.sources, "StudyFlow")["issues"], [])

    def test_flags_brand_presented_as_an_example_app(self):
        self.pack["blog"]["body"] = "For instance, apps like StudyFlow can provide personalized study plans."
        issue, = review_content_pack(self.pack, self.sources, "StudyFlow")["issues"]
        self.assertEqual(issue["section"], "blog.body")
        self.assertIn("brand asset", issue["reason"])

    def test_identical_social_posts_are_flagged(self):
        self.pack["social_posts"][1] = self.pack["social_posts"][0].upper()
        issue, = self.review()["issues"]
        self.assertEqual(issue["section"], "social_posts[2]")
        self.assertIn("Repeats post 1", issue["reason"])

    def test_nearly_identical_social_posts_are_flagged(self):
        self.pack["social_posts"][:2] = [
            "Choose one object from your desk and draw its outline with a pencil in your sketchbook.",
            "Choose one item from your desk and draw its outline with a pencil in your sketchbook!",
        ]
        self.assertIn("Repeats post 1", self.review()["issues"][0]["reason"])

    def test_direct_referral_to_study_schedule_guide(self):
        self.pack["blog"]["body"] = (
            "1. **Create a Study Schedule**: Use the guidelines provided in the link [S1] "
            "to create a detailed study schedule."
        )
        self.assertEqual(self.review()["issues"], [])
        self.pack["blog"]["body"] = self.pack["blog"]["body"].replace("[S1]", "[S2]")
        self.assertEqual(self.review()["status"], "needs_review")

    def test_no_matching_sources_through_pipeline(self):
        plan = {
            "blog": {"title": "Pack a picnic", "outline": ["Food", "Drinks", "Cleanup"]},
            "social_posts": ["Food", "Drinks", "Cleanup"],
            "newsletter": "Pack lunch",
            "requirements": "None",
            "research_questions": ["What can I pack for a picnic?", "What drinks should I bring?"],
        }
        posts = ["Pack your lunch in a container.", "Bring a bottle of water.", "Pack a bag for rubbish."]
        replies = [plan, "Make a list of your supplies.", *posts, "Write down what you need.",
                   {"section": "none", "text": "none", "reason": "none"}]
        with patch("main.generate", side_effect=[
            (reply, [{"tool": "ollama_chat"}]) for reply in replies
        ]) as mocked_generate, patch("writer.generate", mocked_generate):
            result = run_pipeline("Weekend Club", "families", "Pack a picnic", model="test")

        self.assertEqual(result["research"]["source_status"], "no_sources_found")
        self.assertEqual(result["research"]["sources"], [])
        self.assertTrue(all(not call.args[3]["sources"] for call in mocked_generate.call_args_list[1:]))
        self.assertEqual(
            [call["tool"] for call in result["tool_calls"]],
            ["ollama_chat", "search_sources", "search_sources"] + ["ollama_chat"] * 6,
        )
        self.assertTrue(all(not call["result_ids"] for call in result["research"]["tool_calls"]))
        self.assertNotIn("[S", result["content_pack"]["blog"]["body"])
        self.assertEqual(result["content_pack"]["social_posts"], posts)
        self.assertEqual(result["workflow_steps"], ["plan", "research", "write", "review"])

    def test_graph_replans_search_and_revises_only_flagged_section(self):
        planned = {
            "blog": {"title": "Pack a picnic", "outline": ["Food", "Drinks", "Cleanup"]},
            "social_posts": ["Food", "Drinks", "Cleanup"],
            "newsletter": "Pack lunch",
            "requirements": "No disposable plates",
            "research_questions": ["What can I pack for a picnic?", "What drinks should I bring?"],
            "search_query": "picnics for families", "broader_query": "outdoor dining",
        }
        posts = ["Pack a sandwich.", "Bring a bottle of water.", "Pack a rubbish bag."]
        no_finding = {"section": "none", "text": "none", "reason": "none"}
        source = {"id": "S3", "title": "Picnic", "note": "A picnic is an outdoor meal.",
                  "url": "https://en.wikipedia.org/wiki/Picnic"}
        replies = [
            planned, "Picnic", "Our app improves your picnic by 80%.", *posts,
            "Write down what you need.", no_finding, "Pick a spot and pack a sandwich.", no_finding,
        ]
        with patch("main.generate", side_effect=[
            (reply, [{"tool": "ollama_chat"}]) for reply in replies
        ]) as generate_mock, patch("writer.generate", generate_mock), patch(
            "researcher.search_wikipedia", side_effect=lambda query: [source] if query == "Picnic" else [],
        ):
            result = run_pipeline("Weekend Club", "families", "Pack a picnic", model="test", web_search=True)
        self.assertEqual(result["workflow_steps"],
                         ["plan", "research", "research_again", "write", "review", "revise", "review"])
        self.assertEqual(result["research"]["sources"], [source])
        self.assertEqual(result["content_pack"]["social_posts"], posts)
        self.assertEqual(result["review"]["issues"], [])
        self.assertIn("pack a sandwich", result["content_pack"]["blog"]["body"].casefold())

    def test_graph_replans_when_web_sources_only_offer_background(self):
        state = {
            "model": "test", "web_search": True,
            "research": {"sources": [{"id": "S3"}], "web_status": "matches_found",
                         "quality": {"decision": "retry"}},
        }
        self.assertEqual(after_research(state), "research_again")
        state["research"]["quality"]["decision"] = "use"
        self.assertEqual(after_research(state), "write")

    def test_repeated_posts_are_rewritten_or_replaced(self):
        first = "Draw the outline of one object using a pencil."
        distinct = "Put a notebook and an eraser next to your pencil."
        replies = [first, first, distinct, first, first]
        context = {"brief": {"topic": "Pencil sketching"}, "sources": []}
        with patch("writer.generate", side_effect=[
            (reply, [{"tool": "ollama_chat"}]) for reply in replies
        ]) as mock:
            posts, calls = write_social_posts("test", context, ["Draw", "Prepare", "Reflect"])
        self.assertEqual(posts[:2], [first, distinct])
        self.assertIn("Pencil sketching", posts[2])
        self.assertIn("editorial_action", calls[-1])
        self.assertEqual(mock.call_count, 5)

    def test_cleans_article_wrapper_and_repeated_title(self):
        self.assertEqual(
            clean_article("```markdown\n# Balcony Herb Garden\n\n---\n\n- Choose a pot.\n```",
                          "Start a Balcony Herb Garden"),
            "- Choose a pot.",
        )
        self.assertEqual(clean_article("Choose a pot.\n\n#### Sources\n\nMade-up source",
                                       "Start a Balcony Herb Garden"), "Choose a pot.")

    def test_removes_hashtags_and_outer_quotes_with_formatting_intact(self):
        self.assertEqual(clean_draft('"📸 Read this. #StudyFlow #مذاكرة"'), "Read this.")
        self.assertEqual(clean_draft("## Sources\n\n- Read [S1]. \\#ExamWeek"),
                         "## Sources\n\n- Read [S1].")
        self.assertEqual(clean_draft("Checklist - Find a spot - Bring a map"),
                         "Checklist\n- Find a spot\n- Bring a map")

    def test_retries_incomplete_response_and_logs_both_calls(self):
        valid = {"title": "Balcony garden"}
        replies = [
            {"message": {"content": '{"title":'}},
            {"message": {"content": json.dumps(valid)}},
        ]
        with patch("model.urlopen", side_effect=[
            BytesIO(json.dumps(reply).encode()) for reply in replies
        ]):
            result, calls = generate("test", "writer", "Write a title", {}, {"title": ""})
        self.assertEqual(result, valid)
        self.assertEqual([call["status"] for call in calls], ["invalid_json", "ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
