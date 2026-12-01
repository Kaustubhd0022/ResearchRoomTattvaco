"""Application exception hierarchy."""


class ResearchRoomError(Exception):
    """Base class for all Research Room errors."""


class ConfigurationError(ResearchRoomError):
    """Configuration is missing or invalid."""


class DatabaseError(ResearchRoomError):
    """The database is unreachable or not in the expected state."""


# --- AI ---------------------------------------------------------------------


class AIError(ResearchRoomError):
    """Base class for AI provider failures. ``user_message`` is safe to display."""

    user_message = "The AI service could not complete the request."


class AIConfigurationError(AIError):
    user_message = "AI is not configured. Set AI_PROVIDER and that provider's API key and model in .env."


class AIAuthenticationError(AIError):
    user_message = "The AI provider rejected the credentials or the model is not available to this key."


class AIRateLimitError(AIError):
    user_message = "The AI provider's rate limit or quota was reached. Try again later."


class AIServiceError(AIError):
    user_message = "The AI provider was unreachable or returned an error after retries."


class AIResponseError(AIError):
    user_message = "The AI response was incomplete or did not match the expected structure."


class AIRefusalError(AIResponseError):
    user_message = "The AI model declined to answer this request."


class AIBudgetExceededError(AIError):
    def __init__(self, message: str):
        super().__init__(message)

    @property
    def user_message(self) -> str:  # type: ignore[override]
        return str(self)
