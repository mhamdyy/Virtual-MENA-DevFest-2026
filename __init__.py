"""Singapore Rush Hour Transit Assistant Package.

Exposes the emergency_responder agent and app for ADK Web and CLI tools.
"""

try:
    from .agent import app, root_agent
except ImportError:
    from agent import app, root_agent

__all__ = ["root_agent", "app"]
