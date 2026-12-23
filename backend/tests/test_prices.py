import pandas as pd

from app import prices


class FakeTicker:
    history_metadata = {"regularMarketPrice": 25.38, "regularMarketTime": 1797956864, "exchangeTimezoneName": "Europe/Paris"}

    def history(self, **kw):
        ix = pd.to_datetime(["2026-12-17 16:00", "2026-12-18 09:00", "2026-12-18 17:00", "2026-12-21 17:00", "2026-12-22 16:00"])
        return pd.DataFrame({"Close": [24.7, 24.95, 25.355, 25.555, 25.40]}, index=ix.tz_localize("Europe/Paris"))


def test_missing_recent_days_come_from_hourly_quotes():
    daily = pd.Series([24.0, 24.88], index=pd.to_datetime(["2026-12-16", "2026-12-17"]))
    s = prices._fill_recent(FakeTicker(), daily)
    assert list(s) == [24.0, 24.88, 25.355, 25.555, 25.38]
    assert s.index[-1] == pd.Timestamp("2026-12-22")


def test_daily_quotes_kept_when_hourly_fails():
    daily = pd.Series([24.0], index=pd.to_datetime(["2026-12-16"]))
    assert prices._fill_recent(object(), daily) is daily
