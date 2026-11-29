"""End-to-end test of the Streamlit app with synthetic data (no network access)."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import strategy as s
from tests.conftest import make_prices, make_tb3ms

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(s, "load_prices", lambda *a, **k: make_prices())
    monkeypatch.setattr(s, "load_rf", lambda *a, **k: s.tb3ms_to_monthly(make_tb3ms()))
    st.cache_data.clear()
    yield AppTest.from_file(APP, default_timeout=60)
    st.cache_data.clear()


def test_app_runs_with_defaults(app):
    at = app.run()
    assert not at.exception
    assert len(at.metric) == 4
    assert [m.label for m in at.metric] == ["Average return p.a.", "Volatility p.a.",
                                            "Sharpe ratio", "Maximum drawdown"]
    assert len(at.success) == 1 and "match the prospectus" in at.success[0].value
    assert len(at.info) == 0


def test_app_shows_variant_when_inputs_change(app):
    at = app.run()
    at.sidebar.slider[0].set_value(6)
    at.sidebar.slider[1].set_value(25)
    at.run()
    assert not at.exception
    assert len(at.metric) == 4
    assert len(at.success) == 0
    assert any("variant" in i.value for i in at.info)


def test_app_reports_data_errors_gracefully(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("No price data returned by Yahoo Finance")

    monkeypatch.setattr(s, "load_prices", boom)
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=60).run()
    st.cache_data.clear()
    assert not at.exception
    assert len(at.error) == 1
    assert len(at.metric) == 0


def test_app_moves_the_start_for_a_12_month_average(app):
    at = app.run()
    at.sidebar.slider[0].set_value(12)
    at.run()
    assert not at.exception
    assert any("Feb 2007 instead of Jan 2007" in c.value for c in at.caption)
