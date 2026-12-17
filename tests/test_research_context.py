from datetime import date, datetime, timedelta, timezone
from statistics import fmean, stdev
from unittest import TestCase

from recovery_trader.domain.market import DailyBar
from recovery_trader.integrations.news import NewsArticle
from recovery_trader.integrations.sec_edgar import CompanyProfile, EarningsFacts, EarningsRelease, SecFiling
from recovery_trader.research.context import build_research_context
from recovery_trader.research.report import build_prompt, category_evidence_coverage
from recovery_trader.research.service import ResearchService


class ResearchContextTests(TestCase):
    def test_signal_rvol_is_context_only_and_strictly_above_three(self):
        def research(volumes, signal):
            bars = [
                DailyBar(date(2026, 1, 1) + timedelta(days=i), 100, 100, 90,
                         100 if i < len(volumes) else 90, volume)
                for i, volume in enumerate([*volumes, signal, 999999])
            ]
            return build_research_context("TEST", bars, [])

        history = [100] * 10 + [200] * 10
        baseline = research(history, None)
        for signal, flag in [(300, False), (450, False), (450.001, True)]:
            context = research([999999, *history], signal)
            self.assertEqual(context.to_payload()["drop_scope"]["relative_volume"], {
                "rvol_20": signal / 150, "threshold": 3.0, "extreme_volume": flag,
            })
            self.assertEqual(category_evidence_coverage(context), category_evidence_coverage(baseline))
        self.assertIn("Never downgrade on volume alone", build_prompt(context))
        for invalid in (None, 0, -1, float("nan"), float("inf")):
            for context in (research(history, invalid), research([invalid, *history[1:]], 600)):
                self.assertNotIn("relative_volume", context.to_payload()["drop_scope"])
        self.assertNotIn("relative_volume", research(history[1:], 600).to_payload()["drop_scope"])

    def test_builds_market_summary_and_serializable_news_payload(self) -> None:
        bars = [
            DailyBar(date(2026, 8, 21), 100, 105, 98, 102),
            DailyBar(date(2026, 8, 20), 95, 101, 94, 100),
            DailyBar(date(2026, 8, 24), 103, 110, 101, 108, 125000, 420, 106.75),
        ]
        article = NewsArticle(
            "TEST earnings",
            "Example News",
            "https://example.com/test",
            datetime(2026, 8, 24, 12, tzinfo=timezone.utc),
            "Revenue grew year over year.",
        )

        context = build_research_context(" test ", bars, [article], as_of=date(2026, 8, 24), lookback_bars=2)

        self.assertEqual(context.ticker, "TEST")
        self.assertEqual(context.market.latest_day, "2026-08-24")  # type: ignore[union-attr]
        self.assertEqual(context.market.lookback_start, "2026-08-21")  # type: ignore[union-attr]
        self.assertEqual(context.market.bar_count, 2)  # type: ignore[union-attr]
        self.assertAlmostEqual(context.market.return_pct, (108 / 102 - 1) * 100)  # type: ignore[union-attr]
        self.assertEqual(len(context.market_bars), 2)
        self.assertEqual(context.market_bars[-1].volume, 125000)
        self.assertEqual(context.market_bars[-1].trade_count, 420)
        self.assertEqual(context.market_bars[-1].vwap, 106.75)
        self.assertEqual(context.to_payload()["news"][0]["published_at"], "2026-08-24T12:00:00+00:00")
        self.assertEqual(context.to_payload()["news"][0]["excerpt"], "Revenue grew year over year.")
        self.assertNotIn("url", context.to_payload()["news"][0])
        self.assertNotIn("market_bars", context.to_payload())
        self.assertNotIn("market_features", context.to_payload())
        self.assertNotIn("earnings", context.to_payload())

    def test_qwen_payload_keeps_three_readable_articles_and_excludes_headlines(self) -> None:
        readable = [
            NewsArticle(
                f"Readable report {index}",
                f"Publisher {index}",
                f"https://example.com/{index}",
                datetime(2026, 8, 24, 12, tzinfo=timezone.utc),
                f"Validated article evidence {index}.",
            )
            for index in range(4)
        ]
        headline_only = NewsArticle(
            "Unverified headline",
            "Publisher 4",
            "https://example.com/headline",
            datetime(2026, 8, 24, 13, tzinfo=timezone.utc),
        )

        context = build_research_context("TEST", [], [headline_only, *readable], as_of=date(2026, 8, 24))

        self.assertEqual(context.news, (headline_only, *readable))
        self.assertEqual(len(context.readable_news), 3)
        self.assertEqual(
            [item["title"] for item in context.to_payload()["news"]],
            ["Readable report 0", "Readable report 1", "Readable report 2"],
        )

    def test_service_batches_ticker_and_spy_for_market_feature_preview(self) -> None:
        class FakeMarketData:
            def daily_bars_for_symbols(
                self, tickers: tuple[str, ...], start: date, end: date
            ) -> dict[str, list[DailyBar]]:
                self.request = tickers, start, end
                days = [date(2026, 7, day) for day in range(1, 24)]
                ticker_bars = [
                    DailyBar(day, 100 + index, 101 + index, 99 + index, 100 + index)
                    for index, day in enumerate(days[:21])
                ]
                ticker_bars.extend(
                    [
                        DailyBar(days[21], 114, 115, 107, 108),
                        DailyBar(days[22], 109, 112, 108, 111),
                    ]
                )
                spy_bars = [
                    DailyBar(days[20], 120, 121, 119, 120),
                    DailyBar(days[21], 119, 120, 118, 118.8),
                    DailyBar(days[22], 119, 120, 118, 119),
                ]
                xlk_bars = [
                    DailyBar(days[20], 200, 201, 199, 200),
                    DailyBar(days[21], 197, 198, 196, 197),
                    DailyBar(days[22], 198, 199, 197, 198),
                ]
                return {"TEST": ticker_bars, "SPY": spy_bars, "XLK": xlk_bars}

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                return []

        market_data = FakeMarketData()
        context = ResearchService(market_data, FakeNewsClient()).collect(  # type: ignore[arg-type]
            "test",
            as_of=date(2026, 7, 23),
            minimum_drop_pct=5.0,
            sector_name="Information Technology",
            sector_benchmark="XLK",
        )

        self.assertEqual(market_data.request[0], ("TEST", "SPY", "XLK"))
        self.assertIsNotNone(context.market_features)
        assert context.market_features is not None
        self.assertAlmostEqual(context.market_features.close_to_close_drop_pct, -10.0)
        self.assertAlmostEqual(context.market_features.spy_return_pct, -1.0)
        self.assertAlmostEqual(context.market_features.excess_drop_vs_spy_pct, -9.0)
        self.assertAlmostEqual(context.market_features.sector_return_pct, -1.5)
        self.assertAlmostEqual(context.market_features.excess_drop_vs_sector_pct, -8.5)
        payload = context.to_payload()
        self.assertNotIn("market_features", payload)
        self.assertEqual(
            payload["drop_scope"],
            {
                "signal_day": "2026-07-22",
                "stock_return_pct": -10.0,
                "spy_return_pct": -1.0,
                "excess_vs_spy_pct": -9.0,
                "sector": "Information Technology",
                "sector_benchmark": "XLK",
                "sector_return_pct": -1.5,
                "excess_vs_sector_pct": -8.5,
                "extreme_company_specific_risk": True,
                "extreme_cutoff_pct_points": -7.3542,
                "predictive_confidence_percent": 40,
            },
        )

    def test_qwen_payload_includes_60_day_event_return_statistics_without_sector_data(self) -> None:
        start = date(2026, 1, 1)
        expected_returns = [0.6 if index % 2 == 0 else -0.4 for index in range(60)]
        closes = [100.0]
        for daily_return in expected_returns:
            closes.append(closes[-1] * (1 + daily_return / 100))
        bars = [
            DailyBar(start + timedelta(days=index), close, close * 1.01, close * 0.99, close)
            for index, close in enumerate(closes)
        ]
        signal_close = closes[-1] * 0.9
        bars.extend(
            [
                DailyBar(start + timedelta(days=61), closes[-1], closes[-1], signal_close, signal_close),
                DailyBar(start + timedelta(days=62), signal_close, signal_close * 1.02, signal_close, signal_close * 1.01),
            ]
        )

        payload = build_research_context("TEST", bars, [], as_of=bars[-1].day).to_payload()

        statistics = payload["drop_scope"]["event_return_statistics"]
        self.assertEqual(statistics["baseline_return_count"], 60)
        self.assertAlmostEqual(statistics["baseline_mean_pct"], round(fmean(expected_returns), 4))
        self.assertAlmostEqual(statistics["baseline_sample_stdev_pct"], round(stdev(expected_returns), 4))
        self.assertLess(statistics["z_score"], -2)
        self.assertNotIn("sector", payload["drop_scope"])

    def test_empty_bars_leave_market_context_empty(self) -> None:
        context = build_research_context("TEST", [], [])

        self.assertIsNone(context.market)
        self.assertEqual(context.to_payload()["market"], None)
        self.assertNotIn("drop_scope", context.to_payload())

    def test_service_collects_market_and_news_evidence(self) -> None:
        class FakeMarketData:
            def daily_bars(self, ticker: str, start: date, end: date) -> list[DailyBar]:
                self.request = ticker, start, end
                return [DailyBar(date(2026, 8, 24), 100, 101, 99, 100)]

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                self.request = ticker, limit
                return []

        market_data, news_client = FakeMarketData(), FakeNewsClient()
        context = ResearchService(market_data, news_client).collect("TEST", as_of=date(2026, 8, 24), lookback_bars=10, news_limit=4)  # type: ignore[arg-type]

        self.assertEqual(context.ticker, "TEST")
        self.assertEqual(market_data.request[0], "TEST")
        self.assertEqual(market_data.request[1], date(2026, 8, 24) - timedelta(days=144))
        self.assertEqual(news_client.request, ("TEST", 4))

    def test_service_reports_evidence_collection_stages(self) -> None:
        class FakeMarketData:
            def daily_bars(self, ticker: str, start: date, end: date) -> list[DailyBar]:
                return [DailyBar(date(2026, 8, 24), 100, 101, 99, 100)]

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                return []

        stages: list[str] = []
        ResearchService(FakeMarketData(), FakeNewsClient()).collect(  # type: ignore[arg-type]
            "TEST",
            as_of=date(2026, 8, 24),
            on_stage=stages.append,
        )

        self.assertEqual(
            stages,
            [
                "Fetching adjusted price history from Alpaca",
                "Fetching recent news",
                "Preparing evidence",
            ],
        )

    def test_service_enriches_news_before_building_qwen_context(self) -> None:
        class FakeMarketData:
            def daily_bars(self, ticker: str, start: date, end: date) -> list[DailyBar]:
                return []

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                return [NewsArticle("TEST update", "Example", "https://example.com", None)]

            def enrich_articles(self, articles: list[NewsArticle]) -> list[NewsArticle]:
                article = articles[0]
                return [NewsArticle(article.title, article.publisher, article.url, article.published_at, "Article detail.")]

        stages: list[str] = []
        context = ResearchService(FakeMarketData(), FakeNewsClient()).collect(  # type: ignore[arg-type]
            "TEST", as_of=date(2026, 8, 24), on_stage=stages.append
        )

        self.assertEqual(context.to_payload()["news"][0]["excerpt"], "Article detail.")
        self.assertIn("Reading accessible news articles", stages)

    def test_service_adds_compact_sec_brief_to_qwen_payload(self) -> None:
        class FakeMarketData:
            def daily_bars(self, ticker: str, start: date, end: date) -> list[DailyBar]:
                return []

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                return []

        class FakeSecClient:
            def cik_for_ticker(self, ticker: str) -> str:
                return "0000320193"

            def filing_history(self, cik: str) -> tuple[SecFiling, ...]:
                return (SecFiling(cik, "0000320193-26-000010", "8-K", date(2026, 8, 1), None, "filing.htm", "Results", ("2.02",)),)

            def company_profile(self, cik: str) -> CompanyProfile:
                return CompanyProfile(cik, 3571, "Electronic Computers")

            def latest_earnings_facts(self, cik: str) -> EarningsFacts:
                return EarningsFacts(cik, "10-Q", date(2026, 7, 30), date(2026, 4, 1), date(2026, 6, 30), 2026, "Q2", 95.0, 20.0, 1.25, 1.24, 30.0, "0000320193-26-000010")

            def latest_earnings_release(self, cik: str, filings: tuple[SecFiling, ...]) -> EarningsRelease:
                return EarningsRelease(filings[0], "earnings.htm", "https://www.sec.gov/earnings.htm")

        context = ResearchService(FakeMarketData(), FakeNewsClient(), FakeSecClient()).collect("TEST", as_of=date(2026, 8, 24))  # type: ignore[arg-type]

        self.assertEqual(context.earnings.cik, "0000320193")  # type: ignore[union-attr]
        self.assertEqual(context.earnings.facts.revenue, 95.0)  # type: ignore[union-attr]
        self.assertEqual(context.earnings.release.exhibit_name, "earnings.htm")  # type: ignore[union-attr]
        self.assertEqual(context.earnings.days_since_release, 23)  # type: ignore[union-attr]
        self.assertEqual(context.earnings.event_freshness, 65)  # type: ignore[union-attr]
        self.assertEqual(context.earnings.confidence, 26)  # type: ignore[union-attr]
        self.assertEqual(context.earnings.available_recovery_weight, 6.5)  # type: ignore[union-attr]
        self.assertIsNone(context.earnings.estimated_next_earnings_date)  # type: ignore[union-attr]
        earnings_payload = context.to_payload()["earnings"]
        self.assertNotIn("source", earnings_payload)
        self.assertNotIn("sic", earnings_payload)
        self.assertEqual(earnings_payload["event_freshness_percent"], 65)
        self.assertEqual(earnings_payload["evidence_confidence_percent"], 26)
        self.assertEqual(earnings_payload["brief"]["conclusion"], "Insufficient comparable-period evidence")

    def test_sec_timing_estimates_next_earnings_from_recent_release_cadence(self) -> None:
        class FakeMarketData:
            def daily_bars(self, ticker: str, start: date, end: date) -> list[DailyBar]:
                return []

        class FakeNewsClient:
            def recent_articles(self, ticker: str, limit: int) -> list[NewsArticle]:
                return []

        releases = (
            SecFiling("0000320193", "0001-26-3", "8-K", date(2026, 8, 1), None, "new.htm", "Results", ("2.02",)),
            SecFiling("0000320193", "0001-26-2", "8-K", date(2026, 5, 2), None, "middle.htm", "Results", ("2.02",)),
            SecFiling("0000320193", "0001-26-1", "8-K", date(2026, 1, 31), None, "old.htm", "Results", ("2.02",)),
        )

        class FakeSecClient:
            def cik_for_ticker(self, ticker: str) -> str:
                return "0000320193"

            def filing_history(self, cik: str) -> tuple[SecFiling, ...]:
                return releases

            def company_profile(self, cik: str) -> CompanyProfile:
                return CompanyProfile(cik, 3571, "Electronic Computers")

            def latest_earnings_facts(self, cik: str) -> EarningsFacts:
                return EarningsFacts(cik, "10-Q", date(2026, 7, 30), date(2026, 4, 1), date(2026, 6, 30), 2026, "Q2", 95.0, 20.0, 1.25, 1.24, 30.0, "0001-26-3")

            def latest_earnings_release(self, cik: str, filings: tuple[SecFiling, ...]) -> EarningsRelease:
                return EarningsRelease(filings[0], "earnings.htm", "https://www.sec.gov/earnings.htm")

        context = ResearchService(FakeMarketData(), FakeNewsClient(), FakeSecClient()).collect("TEST", as_of=date(2026, 8, 24))  # type: ignore[arg-type]

        assert context.earnings is not None
        self.assertEqual(context.earnings.estimated_next_earnings_date, date(2026, 10, 31))
        self.assertEqual(context.earnings.days_until_next_expected_earnings, 68)
        self.assertEqual(context.earnings.raw_data_coverage, 100)
        self.assertEqual(context.earnings.confidence, 26)
