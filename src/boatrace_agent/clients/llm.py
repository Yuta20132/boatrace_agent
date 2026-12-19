"""Optional LLM client for candidate/evidence selection (disabled by default)."""


class LLMClient:
    def __init__(self, enabled: bool = False, model: str | None = None) -> None:
        self.enabled = enabled
        self.model = model
