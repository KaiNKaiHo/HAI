"""Errors and checkpoints ("break points") for the pipeline.

Every stage of the flow calls `checkpoint(...)`. It logs where we are, and if
`HAI_DEBUG_BREAK=1` is set it also drops into the debugger when an error is
raised, so you can inspect the state at the exact stage that failed.
"""
import logging
import os

logger = logging.getLogger("hai")


class PipelineError(Exception):
    """Base error. `stage` says which step of the flow failed."""

    status_code = 500

    def __init__(self, stage: str, message: str):
        self.stage = stage
        self.message = message
        super().__init__(f"[{stage}] {message}")


class ConfigError(PipelineError):
    """Missing or invalid configuration, e.g. OPENAI_API_KEY not set."""

    status_code = 500


class InvalidInputError(PipelineError):
    """The user sent a bad image or an empty description."""

    status_code = 400


class ModelRequestError(PipelineError):
    """The call to OpenAI failed (network, auth, rate limit, ...)."""

    status_code = 502


class UnexpectedImageCountError(PipelineError):
    """The model did not return the expected number of images."""

    status_code = 502

    def __init__(self, stage: str, expected: int, got: int):
        self.expected = expected
        self.got = got
        super().__init__(stage, f"expected {expected} image(s), got {got}")


class InvalidStateError(PipelineError):
    """An action was called in the wrong order, e.g. "Next" before "Accept"."""

    status_code = 409


class SessionNotFoundError(PipelineError):
    status_code = 404


def checkpoint(stage: str, **info) -> None:
    """Log that the flow reached `stage`, with some context."""
    details = ", ".join(f"{k}={v}" for k, v in info.items())
    logger.info("checkpoint %s %s", stage, details)


def fail(error: PipelineError) -> PipelineError:
    """Log an error and, if HAI_DEBUG_BREAK=1, open the debugger right here."""
    logger.error("error at %s: %s", error.stage, error.message)
    if os.getenv("HAI_DEBUG_BREAK") == "1":
        breakpoint()  # noqa: T100 - intentional, controlled by HAI_DEBUG_BREAK
    return error
