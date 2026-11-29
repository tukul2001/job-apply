"""CORS origins must be configurable via the CORS_ORIGINS env var.

Unset -> the safe local-dev defaults. Set -> parsed list of origins.
"""
import importlib

import app.core.config as cfg


def _reload():
    return importlib.reload(cfg)


def test_default_origins_when_unset(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    c = _reload()
    assert c.cors_origins() == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://10.0.0.94:5173",  # LAN IP for Windows access
        "http://100.88.147.4:5173",  # Tailscale IP
    ]


def test_custom_origins_parsed(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com, https://admin.example.com")
    c = _reload()
    assert c.cors_origins() == ["https://app.example.com", "https://admin.example.com"]


def test_empty_env_falls_back_to_defaults(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "   ")
    c = _reload()
    # whitespace-only is treated as unset
    assert c.cors_origins() == c._DEFAULT_CORS_ORIGINS
