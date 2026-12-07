"""Thin Anthropic client factory, used as a FastAPI dependency so tests can override it."""
import anthropic


def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
