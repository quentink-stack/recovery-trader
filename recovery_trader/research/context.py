"""Combine market data and news into an Ollama-ready research context."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

from recovery_trader.domain.market import DailyBar
from recovery_trader.integrations.news import ARTICLE_EXCERPT_LIMIT, NewsArticle
from recovery_trader.integrations.sec_edgar import CompanyProfile, EarningsFacts, EarningsRelease
from recovery_trader.research.earnings import EarningsBrief, brief_to_payload
from recovery_trader.research.market_features import MarketFeatures, build_market_features
from recovery_trader.research.sector_benchmarks import (
    EXTREME_SECTOR_EXCESS_CUTOFF_PP,
    SECTOR_RELATIVE_PREDICTIVE_CONFIDENCE,
)


# Keep this aligned with the deterministic category weights in report.py.  The
# SEC preview does not yet change the report score, but it can show how much of
# the earnings category is supportable by the available, timely evidence.
EARNINGS_RECOVERY_WEIGHT = 25
EXTREME_RVOL_THRESHOLD = 3.0


@dataclass(frozen=True)
class MarketSummary:
    latest_day: str
    latest_close: float
    lookback_start: str
    lookback_close: float
    return_pct: float
    high: float
    low: float
    bar_count: int


@dataclass(frozen=True)
class EarningsEvidence:
    """SEC data, deterministic interpretation, and freshness metadata."""

    cik: str | None = None
    release: EarningsRelease | None = None
    facts: EarningsFacts | None = None
    profile: CompanyProfile | None = None
    brief: EarningsBrief | None = None
    error: str | None = None
    public_release_date: date | None = None
    days_since_release: int | None = None
    event_freshness: int | None = None
    estimated_next_earnings_date: date | None = None
    days_until_next_expected_earnings: int | None = None
    raw_data_coverage: int = 0
    confidence: int = 0
    available_recovery_weight: float = 0.0


@dataclass(frozen=True)
class ResearchContext:
    ticker: str
    as_of: str
    market: MarketSummary | None
    news: tuple[NewsArticle, ...]
    earnings: EarningsEvidence | None = None
    market_bars: tuple[DailyBar, ...] = ()
    market_features: MarketFeatures | None = None

    @property
    def readable_news(self) -> tuple[NewsArticle, ...]:
        """Return only articles with validated text that Qwen may analyze."""
        readable = tuple(article for article in self.news if article.excerpt and article.excerpt.strip())
        return readable[:ARTICLE_EXCERPT_LIMIT]

    def to_payload(self) -> dict:
        """Return JSON-serializable evidence for an Ollama prompt."""
        payload = {
            "ticker": self.ticker,
            "as_of": self.as_of,
            "market": asdict(self.market) if self.market else None,
            "news": [
                {
                    "title": article.title,
                    "publisher": article.publisher,
                    "published_at": article.published_at.isoformat() if article.published_at else None,
                    "excerpt": article.excerpt,
                }
                for article in self.readable_news
            ],
        }
        features = self.market_features
        if features is not None:
            drop_scope = {
                "signal_day": features.signal_day,
                "stock_return_pct": round(features.close_to_close_drop_pct, 4),
            }
            if features.rvol_20 is not None:
                drop_scope["relative_volume"] = {
                    "rvol_20": features.rvol_20,
                    "extreme_volume": features.rvol_20 > EXTREME_RVOL_THRESHOLD,
                    "threshold": EXTREME_RVOL_THRESHOLD,
                }
            if features.event_return_z_score is not None:
                drop_scope["event_return_statistics"] = {
                    "z_score": round(features.event_return_z_score, 4),
                    "baseline_mean_pct": round(features.prior_return_mean_pct, 4),
                    "baseline_sample_stdev_pct": round(features.prior_return_stdev_pct, 4),
                    "baseline_return_count": features.z_score_return_count,
                    "baseline_window": "preceding 60 trading sessions, excluding signal day",
                }
            if features.spy_return_pct is not None and features.excess_drop_vs_spy_pct is not None:
                drop_scope.update(
                    {
                        "spy_return_pct": round(features.spy_return_pct, 4),
                        "excess_vs_spy_pct": round(features.excess_drop_vs_spy_pct, 4),
                    }
                )
            if (
                features.sector_name
                and features.sector_benchmark
                and features.sector_return_pct is not None
                and features.excess_drop_vs_sector_pct is not None
            ):
                drop_scope.update(
                    {
                        "sector": features.sector_name,
                        "sector_benchmark": features.sector_benchmark,
                        "sector_return_pct": round(features.sector_return_pct, 4),
                        "excess_vs_sector_pct": round(features.excess_drop_vs_sector_pct, 4),
                        "extreme_company_specific_risk": (
                            features.excess_drop_vs_sector_pct <= EXTREME_SECTOR_EXCESS_CUTOFF_PP
                        ),
                        "extreme_cutoff_pct_points": round(EXTREME_SECTOR_EXCESS_CUTOFF_PP, 4),
                        "predictive_confidence_percent": SECTOR_RELATIVE_PREDICTIVE_CONFIDENCE,
                    }
                )
            payload["drop_scope"] = drop_scope
        if self.earnings is not None and self.earnings.brief is not None:
            payload["earnings"] = {
                "industry": self.earnings.profile.sic_description if self.earnings.profile else None,
                "public_release_date": self.earnings.public_release_date.isoformat() if self.earnings.public_release_date else None,
                "days_since_release": self.earnings.days_since_release,
                "event_freshness_percent": self.earnings.event_freshness,
                "evidence_confidence_percent": self.earnings.confidence,
                "estimated_next_earnings_date": (
                    self.earnings.estimated_next_earnings_date.isoformat()
                    if self.earnings.estimated_next_earnings_date
                    else None
                ),
                "days_until_next_expected_earnings": self.earnings.days_until_next_expected_earnings,
                "brief": brief_to_payload(self.earnings.brief),
            }
        return payload


def build_research_context(
    ticker: str,
    bars: list[DailyBar],
    articles: list[NewsArticle],
    *,
    as_of: date | None = None,
    lookback_bars: int = 30,
    earnings: EarningsEvidence | None = None,
    benchmark_bars: list[DailyBar] | None = None,
    sector_bars: list[DailyBar] | None = None,
    sector_name: str | None = None,
    sector_benchmark: str | None = None,
    minimum_drop_pct: float = 5.0,
) -> ResearchContext:
    """Build a compact context from recent bars and already-fetched news."""
    normalized_ticker = ticker.strip().upper()
    if not normalized_ticker:
        raise ValueError("Ticker cannot be empty.")
    if lookback_bars < 1:
        raise ValueError("Lookback bars must be positive.")

    ordered_bars = sorted(bars, key=lambda bar: bar.day)
    recent_bars = ordered_bars[-lookback_bars:]
    market_features = build_market_features(
        ordered_bars,
        benchmark_bars or [],
        minimum_drop_pct,
        signal_start_day=recent_bars[0].day if recent_bars else None,
        sector_bars=sector_bars,
        sector_name=sector_name,
        sector_benchmark=sector_benchmark,
    )
    market = None
    if recent_bars:
        first_bar, latest_bar = recent_bars[0], recent_bars[-1]
        market = MarketSummary(
            latest_day=latest_bar.day.isoformat(),
            latest_close=latest_bar.close,
            lookback_start=first_bar.day.isoformat(),
            lookback_close=first_bar.close,
            return_pct=(latest_bar.close / first_bar.close - 1) * 100,
            high=max(bar.high for bar in recent_bars),
            low=min(bar.low for bar in recent_bars),
            bar_count=len(recent_bars),
        )

    return ResearchContext(
        normalized_ticker,
        (as_of or date.today()).isoformat(),
        market,
        tuple(articles),
        earnings=earnings,
        market_bars=tuple(recent_bars),
        market_features=market_features,
    )
