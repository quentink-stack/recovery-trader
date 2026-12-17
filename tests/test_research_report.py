import json
from datetime import date, datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import Mock

from recovery_trader.domain.market import DailyBar
from recovery_trader.integrations.news import NewsArticle
from recovery_trader.research.context import EarningsEvidence, build_research_context
from recovery_trader.research.earnings import EarningsBrief, PeriodAlignment
from recovery_trader.research.report import REPORT_RESPONSE_SCHEMA, build_prompt, category_evidence_coverage, estimate_prompt_budget, evidence_coverage_score, generate_report, maximum_recovery_score, parse_report


class ResearchReportTests(TestCase):
    def setUp(self) -> None:
        self.context = build_research_context(
            "TEST",
            [DailyBar(date(2026, 8, 21), 100, 105, 98, 102), DailyBar(date(2026, 8, 24), 103, 110, 101, 108)],
            [NewsArticle("TEST earnings", "Example News", "https://example.com", None)],
            as_of=date(2026, 8, 24),
        )

    def report_payload(self, rating: str = "neutral") -> dict:
        return {
            "summary": "Evidence is mixed.",
            "score_categories": {category: {"rating": rating, "evidence": f"Evidence for {category}."} for category in ("market", "earnings", "news", "macro", "regulation", "sentiment")},
            "catalysts": ["Potential catalyst"],
            "risks": ["Potential risk"],
            "uncertainties": ["Missing data"],
        }

    def test_prompt_contains_context_and_json_instructions(self) -> None:
        prompt = build_prompt(self.context)

        self.assertIn('"ticker": "TEST"', prompt)
        self.assertIn("Return JSON only", prompt)
        self.assertIn("Never make the market rating negative from this flag alone", prompt)
        self.assertIn("relative strength is neutral", prompt)
        self.assertNotIn("TEST earnings", prompt)
        self.assertIn('"news": []', prompt)

    def test_prompt_budget_reserves_reasoning_and_output_capacity(self) -> None:
        budget = estimate_prompt_budget("x" * 4_000, num_ctx=8_192, response_reserve=3_000)

        self.assertEqual(budget.prompt_chars, 4_000)
        self.assertEqual(budget.estimated_prompt_tokens, 1_000)
        self.assertEqual(budget.safe_input_headroom, 4_192)
        self.assertFalse(budget.exceeds_safe_budget)

    def test_prompt_budget_warns_when_reserve_would_be_consumed(self) -> None:
        budget = estimate_prompt_budget("x" * 24_000, num_ctx=8_192, response_reserve=3_000)

        self.assertEqual(budget.estimated_prompt_tokens, 6_000)
        self.assertEqual(budget.safe_input_headroom, -808)
        self.assertTrue(budget.exceeds_safe_budget)

        with self.assertRaises(ValueError):
            estimate_prompt_budget("prompt", num_ctx=4_096, response_reserve=4_096)

    def test_report_is_validated_and_score_is_calculated(self) -> None:
        payload = self.report_payload("positive")
        payload["score_categories"]["news"]["rating"] = "negative"

        report = parse_report(json.dumps(payload), "test")

        self.assertEqual(report.ticker, "TEST")
        self.assertEqual(report.score, 80)
        self.assertEqual(report.risks, ("Potential risk",))

    def test_market_and_earnings_have_more_influence_than_sentiment(self) -> None:
        market_negative = self.report_payload("positive")
        market_negative["score_categories"]["market"]["rating"] = "negative"
        sentiment_negative = self.report_payload("positive")
        sentiment_negative["score_categories"]["sentiment"]["rating"] = "negative"

        market_report = parse_report(json.dumps(market_negative), "TEST")
        sentiment_report = parse_report(json.dumps(sentiment_negative), "TEST")

        self.assertEqual(market_report.score, 70)
        self.assertEqual(sentiment_report.score, 90)

    def test_generation_uses_prompt_and_parses_response(self) -> None:
        client = Mock()
        client.generate.return_value = json.dumps(self.report_payload())
        stages: list[str] = []

        report = generate_report(self.context, client, on_stage=stages.append)

        self.assertEqual(report.recovery_score, 50)
        self.assertEqual(report.evidence_coverage, 3)
        client.generate.assert_called_once()
        self.assertTrue(client.generate.call_args.kwargs["json_response"])
        self.assertEqual(client.generate.call_args.kwargs["response_schema"], REPORT_RESPONSE_SCHEMA)
        self.assertEqual(stages, ["Generating report with local Qwen3", "Validating the structured report"])

    def test_evidence_coverage_uses_market_depth_and_news_source_breadth(self) -> None:
        bars = [
            DailyBar(date(2026, 7, 27) + timedelta(days=index), 100, 102, 99, 101)
            for index in range(20)
        ]
        articles = [
            NewsArticle(
                f"TEST article {index}",
                ("Publisher A", "Publisher B", "Publisher C")[index % 3],
                f"https://example.com/{index}",
                datetime(2026, 8, 20 + index, tzinfo=timezone.utc),
                "Accessible article excerpt." if index < 3 else None,
            )
            for index in range(5)
        ]
        context = build_research_context("TEST", bars, articles, as_of=date(2026, 8, 24))

        coverage = category_evidence_coverage(context)

        self.assertEqual(coverage["market"], 100)
        self.assertEqual(coverage["news"], 100)
        self.assertEqual(coverage["sentiment"], 50)
        self.assertEqual(coverage["earnings"], 0)
        self.assertEqual(evidence_coverage_score(coverage), 55)

    def test_news_coverage_uses_only_readable_articles_and_freshness(self) -> None:
        headline_only = [
            NewsArticle(
                f"Unverified headline {index}",
                f"Publisher {index}",
                f"https://example.com/{index}",
                datetime(2026, 8, 24, tzinfo=timezone.utc),
            )
            for index in range(5)
        ]
        fresh = NewsArticle(
            "Fresh report",
            "Publisher A",
            "https://example.com/fresh",
            datetime(2026, 8, 24, tzinfo=timezone.utc),
            "Fresh validated evidence.",
        )
        stale = NewsArticle(
            "Stale report",
            "Publisher A",
            "https://example.com/stale",
            datetime(2026, 5, 1, tzinfo=timezone.utc),
            "Stale validated evidence.",
        )

        headline_coverage = category_evidence_coverage(
            build_research_context("TEST", [], headline_only, as_of=date(2026, 8, 24))
        )
        fresh_coverage = category_evidence_coverage(
            build_research_context("TEST", [], [fresh], as_of=date(2026, 8, 24))
        )
        stale_coverage = category_evidence_coverage(
            build_research_context("TEST", [], [stale], as_of=date(2026, 8, 24))
        )

        self.assertEqual(headline_coverage["news"], 0)
        self.assertEqual(headline_coverage["sentiment"], 0)
        self.assertEqual(fresh_coverage["news"], 43)
        self.assertEqual(stale_coverage["news"], 28)

    def test_earnings_coverage_uses_freshness_adjusted_confidence(self) -> None:
        brief = EarningsBrief(
            date(2026, 8, 1),
            "2026 Q2",
            PeriodAlignment(True, "Aligned."),
            None,
            100,
            "Constructive comparable-period trend",
            (),
            (),
        )
        context = build_research_context(
            "TEST",
            [],
            [],
            as_of=date(2026, 8, 24),
            earnings=EarningsEvidence(brief=brief, confidence=42),
        )

        coverage = category_evidence_coverage(context)

        self.assertEqual(coverage["earnings"], 42)

    def test_low_coverage_attenuates_directional_rating_toward_neutral(self) -> None:
        payload = self.report_payload("neutral")
        payload["score_categories"]["earnings"]["rating"] = "positive"
        full_coverage = {category: 100 for category in payload["score_categories"]}
        low_freshness = {**full_coverage, "earnings": 20}

        full_report = parse_report(json.dumps(payload), "TEST", category_coverage=full_coverage)
        stale_report = parse_report(json.dumps(payload), "TEST", category_coverage=low_freshness)

        self.assertEqual(full_report.recovery_score, 62)
        self.assertEqual(stale_report.recovery_score, 52)
        self.assertLess(stale_report.recovery_score, full_report.recovery_score)

    def test_no_sources_produce_zero_evidence_coverage(self) -> None:
        context = build_research_context("TEST", [], [], as_of=date(2026, 8, 24))

        coverage = category_evidence_coverage(context)

        self.assertTrue(all(value == 0 for value in coverage.values()))
        self.assertEqual(evidence_coverage_score(coverage), 0)

    def test_recovery_ceiling_uses_the_same_category_coverage_and_rounding_as_the_score(self) -> None:
        for coverage, expected in (
            ({}, 50),
            ({"market": 100, "earnings": 100, "news": 100, "sentiment": 50}, 90),
            ({"market": 100, "earnings": 52, "news": 15, "sentiment": 8}, 73),
        ):
            with self.subTest(coverage=coverage):
                report = parse_report(json.dumps(self.report_payload("positive")), "TEST", category_coverage=coverage)
                self.assertEqual(maximum_recovery_score(report.category_coverage), expected)
                self.assertEqual(report.recovery_score, expected)

    def test_missing_category_is_recorded_as_an_explicit_uncertainty(self) -> None:
        payload = self.report_payload()
        payload["score_categories"].pop("macro")

        report = parse_report(json.dumps(payload), "TEST")

        self.assertEqual(report.assessments["macro"].rating, "neutral")
        self.assertEqual(report.assessments["macro"].evidence, "The local model did not provide an assessment for this category.")
        self.assertIn("The local model did not assess: Macro.", report.uncertainties)

    def test_missing_summary_and_optional_lists_are_recorded_as_uncertainties(self) -> None:
        payload = self.report_payload()
        payload.pop("summary")
        payload["catalysts"] = "not a list"
        payload.pop("uncertainties")

        report = parse_report(json.dumps(payload), "TEST")

        self.assertIn("did not provide a narrative summary", report.summary)
        self.assertEqual(report.catalysts, ())
        self.assertIn("The local model did not provide a narrative summary.", report.uncertainties)
        self.assertIn("The local model did not provide a valid catalysts list.", report.uncertainties)
        self.assertIn("The local model did not provide a valid uncertainties list.", report.uncertainties)

    def test_top_level_or_list_category_container_is_recovered(self) -> None:
        top_level_payload = self.report_payload()
        top_level_payload.update(top_level_payload.pop("score_categories"))

        top_level_report = parse_report(json.dumps(top_level_payload), "TEST")
        self.assertEqual(top_level_report.score, 50)

        list_payload = self.report_payload()
        list_payload["score_categories"] = [
            {"category": category, **assessment}
            for category, assessment in self.report_payload()["score_categories"].items()
        ]
        list_report = parse_report(json.dumps(list_payload), "TEST")

        self.assertEqual(list_report.score, 50)
        self.assertEqual(list_report.assessments["market"].evidence, "Evidence for market.")

    def test_descriptive_qwen_category_headings_are_recovered(self) -> None:
        payload = self.report_payload()
        payload["analysis"] = {
            "categories": [
                {"name": "Market analysis", "rating": "positive", "rationale": "Price trend is improving."},
                {"name": "Financial performance", "rating": "neutral", "rationale": "No earnings data supplied."},
                {"name": "News and events", "rating": "neutral", "rationale": "Headlines are mixed."},
                {"name": "Macroeconomic conditions", "rating": "neutral", "rationale": "No macro data supplied."},
                {"name": "Regulatory considerations", "rating": "neutral", "rationale": "No regulatory data supplied."},
                {"name": "Investor sentiment analysis", "rating": "negative", "rationale": "News tone is cautious."},
            ]
        }
        payload.pop("score_categories")

        report = parse_report(json.dumps(payload), "TEST")

        self.assertEqual(report.assessments["market"].rating, "positive")
        self.assertEqual(report.assessments["earnings"].evidence, "No earnings data supplied.")
        self.assertEqual(report.assessments["sentiment"].rating, "negative")

    def test_categories_inside_an_unknown_wrapper_are_recovered(self) -> None:
        payload = self.report_payload()
        payload["research_output"] = {
            "sections": [
                {"topic": "Market analysis", "rating": "positive", "evidence": "Momentum improved."},
                {"topic": "Earnings analysis", "rating": "neutral", "evidence": "No earnings data."},
                {"topic": "News analysis", "rating": "neutral", "evidence": "Headlines were mixed."},
                {"topic": "Macro analysis", "rating": "neutral", "evidence": "No macro data."},
                {"topic": "Regulatory analysis", "rating": "neutral", "evidence": "No regulatory data."},
                {"topic": "Sentiment analysis", "rating": "negative", "evidence": "Tone was cautious."},
            ]
        }
        payload.pop("score_categories")

        report = parse_report(json.dumps(payload), "TEST")

        self.assertEqual(report.recovery_score, 60)
        self.assertEqual(report.assessments["regulation"].evidence, "No regulatory data.")

    def test_report_without_recognizable_categories_is_rejected(self) -> None:
        no_categories_payload = self.report_payload()
        no_categories_payload.pop("score_categories")

        with self.assertRaisesRegex(ValueError, "did not include any recognizable category assessments"):
            parse_report(json.dumps(no_categories_payload), "TEST")

    def test_extra_model_metadata_and_category_casing_are_tolerated(self) -> None:
        payload = self.report_payload()
        payload["score_categories"]["Market outlook"] = {"rating": "positive", "evidence": "Extra metadata."}
        payload["score_categories"]["MARKET"] = payload["score_categories"].pop("market")

        report = parse_report(json.dumps(payload), "TEST")

        self.assertEqual(report.score, 50)

    def test_common_model_rating_aliases_and_list_evidence_are_normalized(self) -> None:
        payload = self.report_payload()
        payload["score_categories"]["news"] = {"rating": "mixed", "evidence": ["Headline one", "Headline two"]}

        report = parse_report(json.dumps(payload), "TEST")

        self.assertEqual(report.assessments["news"].rating, "neutral")
        self.assertEqual(report.assessments["news"].evidence, "Headline one; Headline two")
