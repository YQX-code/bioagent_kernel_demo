"""Kernel package.

Keep package import side effects minimal so local tools can be imported
without requiring the full LLM stack.
"""

__all__ = [
    "controller",
    "llm_client",
    "roles",
    "tool_registry",
]
