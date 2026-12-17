"""Checks for the live forecast bookkeeping (no internet needed)."""
import pandas as pd

from wdpt import live


def test_gate_closure_is_noon_berlin_the_day_before():
    assert live.gate_closure_utc("2027-01-15") == pd.Timestamp("2027-01-14 11:00", tz="UTC")   # winter, UTC+1
    assert live.gate_closure_utc("2027-07-15") == pd.Timestamp("2027-07-14 10:00", tz="UTC")   # summer, UTC+2


def test_delivery_days_follow_daylight_saving_time():
    assert len(live.delivery_hours("2027-03-28")) == 23
    assert len(live.delivery_hours("2027-10-31")) == 25
    assert len(live.delivery_hours("2027-01-15")) == 24


def _forecast_file(tmp_path, day, created, value=100.0):
    hours = live.delivery_hours(day)
    fc = pd.DataFrame({"forecast_eur_mwh": value, "low_80_eur_mwh": value - 20, "high_80_eur_mwh": value + 20,
                       "naive_same_hour_yesterday": 50.0, "created_utc": created}, index=hours)
    path = tmp_path / f"{day}.csv"
    fc.to_csv(path)
    return path


def test_score_flags_late_forecasts_and_skips_undelivered_days(tmp_path):
    on_time = _forecast_file(tmp_path, "2027-01-15", "2027-01-14 08:17")
    late = _forecast_file(tmp_path, "2027-01-16", "2027-01-15 12:30")
    future = _forecast_file(tmp_path, "2027-01-17", "2027-01-16 08:17")
    index = live.delivery_hours("2027-01-15").append(live.delivery_hours("2027-01-16"))
    actual = pd.Series(110.0, index=index)                        # no prices yet for the 17th
    board = live.score([on_time, late, future], actual)
    assert list(board["delivery_date"]) == ["2027-01-15", "2027-01-16"]
    assert list(board["before_gate_closure"]) == [True, False]
    assert board.loc[0, "mae_model"] == 10 and board.loc[0, "mae_naive"] == 60
    assert board.loc[0, "inside_80_pct"] == 100


def test_target_day_is_tomorrow_before_gate_closure_and_then_the_day_after():
    before = pd.Timestamp("2027-01-14 09:00", tz="UTC")              # 10:00 Berlin
    after_gate = pd.Timestamp("2027-01-14 11:30", tz="UTC")          # 12:30 Berlin
    evening = pd.Timestamp("2027-01-14 23:30", tz="UTC")             # 00:30 Berlin on the 15th
    assert live.choose_target(before, tomorrow_prices_known=False) == "2027-01-15"
    assert live.choose_target(after_gate, tomorrow_prices_known=False) is None
    assert live.choose_target(after_gate, tomorrow_prices_known=True) == "2027-01-16"
    assert live.choose_target(evening, tomorrow_prices_known=True) == "2027-01-16"   # local date is already the 15th


def test_market_cache_downloads_only_the_last_days(tmp_path, monkeypatch):
    from wdpt import config
    monkeypatch.setattr(config, "LIVE_DIR", tmp_path)
    calls = []

    def fake_download(start, end):
        calls.append((start, end))
        idx = pd.date_range(pd.Timestamp(start).tz_localize("Europe/Berlin"),
                            (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize("Europe/Berlin"),
                            freq="1h", inclusive="left").tz_convert("UTC").rename("time_utc")
        return pd.DataFrame({"price_eur_mwh": 1.0}, index=idx)

    first = live.market_with_cache("2026-11-20", fake_download)
    assert calls[0][0] == config.LIVE_START_DATE and len(calls) == 2           # two 14-day pieces
    calls.clear()
    second = live.market_with_cache("2026-11-22", fake_download)
    assert calls == [("2026-11-17", "2026-11-22")]                            # only the last few days
    assert second.index.is_unique and second.index.max() > first.index.max()
