"""
Meridian Support — Google ADK multi-agent package.

ADK discovers root_agent from this module when you run:
    uv run adk web meridian
    uv run adk run meridian

Caching note (Bug 3 fix):
    The original system had cache_control: ephemeral in the Anthropic API payload —
    an Anthropic-specific construct that has no effect on the Gemini API (hence the
    cache_creation_input_tokens: 0 in every trace). ADK on Gemini uses ContextCacheConfig
    at the App layer instead. For the adk web path, ADK creates its own App; for the
    programmatic path (main.py), ContextCacheConfig is attached to the Runner's App.
    Gemini 2.0+ also applies implicit prefix caching automatically for repeated identical
    prompt prefixes across calls within the same API key session.
"""

# Force LiteLlm registration in ADK's model registry before any agent is constructed.
# Without this explicit import, the optional registration in google.adk.models.__init__
# can silently fail, leaving the 'anthropic/...' model prefix unresolved.
import google.adk.models  # noqa: F401

from meridian.agent import root_agent

__all__ = ["root_agent"]
