"""End-to-end test of the Streamlit app with synthetic data (no network access)."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import strategy as s
from tests.conftest import make_prices, make_tb3ms

APP = str(Path(__file__).resolve().parents[1] / "app.py")
KEY_FIGURES = ["Average return p.a.", "Volatility p.a.", "Sharpe ratio", "Maximum drawdown"]


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(s, "load_prices", lambda *a, **k: make_prices())
    monkeypatch.setattr(s, "load_tb3ms", lambda *a, **k: make_tb3ms())
    st.cache_data.clear()
    yield AppTest.from_file(APP, default_timeout=60)
    st.cache_data.clear()


def test_app_runs_with_defaults(app):
    at = app.run()
    assert not at.exception
    assert [m.label for m in at.metric] == KEY_FIGURES
    # prospectus scenario: no comparison figures, only a neutral note
    assert all(m.delta == "prospectus scenario" for m in at.metric)
    assert len(at.success) == 0 and len(at.info) == 0      # no banner in the prospectus scenario


def test_app_compares_a_variant_with_the_prospectus_settings(app):
    at = app.run()
    at.sidebar.slider[0].set_value(6)
    at.sidebar.slider[1].set_value(25)
    at.run()
    assert not at.exception
    assert [m.label for m in at.metric] == KEY_FIGURES
    assert len(at.success) == 0
    assert any("variant" in i.value for i in at.info)
    # at least one key figure now shows its change against the prospectus settings
    assert any("vs prospectus" in m.delta for m in at.metric)


def test_quick_scenarios_and_reset_set_the_inputs(app):
    at = app.run()
    at.sidebar.button(key="preset_slow").click().run()
    assert not at.exception
    assert at.sidebar.slider[0].value == 12
    assert any("Feb 2007 instead of Jan 2007" in c.value for c in at.caption)
    at.sidebar.button(key="reset").click().run()
    assert at.sidebar.slider[0].value == 10 and at.sidebar.slider[1].value == 10
    assert len(at.info) == 0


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
