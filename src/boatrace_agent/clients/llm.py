"""Optional LLM client for candidate/evidence selection (disabled by default)."""


class LLMClient:
    def __init__(self, enabled: bool = False, model: str | None = None) -> None:
        self.enabled = enabled
        self.model = model
        self.invocations = 0

    def select(self, request: dict) -> dict:
        self.invocations += 1
        if not self.enabled:
            raise RuntimeError("LLM is disabled")
        raise NotImplementedError("External LLM selection is out of scope for the dry-run slice")
