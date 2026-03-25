"""
Core decorator utilities for the Statistical Data Validation Pipeline.

Provides reusable function decorators that add cross-cutting concerns
(logging, timing, error tracking) to endpoint handlers without
modifying their core logic.
"""

import functools
import inspect
import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, TypeVar

logger = logging.getLogger("validator_lm")

F = TypeVar("F", bound=Callable[..., Any])


def log_request(func: F) -> F:
    """Decorator that logs entry, exit, and errors for any function.

    **What is a decorator in Python?**

    A decorator is a higher-order function that takes another function
    as input and returns a new function that *wraps* the original.  The
    ``@decorator`` syntax is syntactic sugar for reassigning the name:

        @log_request
        async def my_endpoint(): ...

    is equivalent to:

        async def my_endpoint(): ...
        my_endpoint = log_request(my_endpoint)

    Decorators follow the *open/closed principle* — they extend the
    behaviour of a function (open for extension) without modifying its
    source code (closed for modification).

    **Relationship to FastAPI's ``@app.get`` / ``@app.post``**

    FastAPI's route decorators (``@app.get("/path")``) also wrap
    functions, but their purpose is *registration*: they register the
    function in the URL-routing table so the ASGI server can dispatch
    incoming requests to it.  ``@log_request`` is a *behavioural*
    decorator: it adds logging around the function's execution without
    altering its registration or routing.  The two kinds compose
    naturally — FastAPI registers the already-wrapped function.

    **Why ``functools.wraps`` is necessary**

    When a decorator replaces a function with a wrapper, the wrapper's
    ``__name__``, ``__doc__``, and ``__module__`` would shadow the
    original's metadata.  ``functools.wraps(func)`` copies these
    attributes from the original to the wrapper, which is essential
    for:
      - FastAPI's automatic OpenAPI schema generation (uses
        ``__name__`` and ``__doc__`` for operation IDs and
        descriptions).
      - Debugging and stack traces (readable function names).
      - Introspection tools like ``help()`` and ``inspect``.

    Args:
        func: The function to decorate.  May be either a regular
              (synchronous) function or an ``async def`` coroutine.

    Returns:
        A wrapper function with identical signature and metadata
        that logs timing, entry, exit, and errors.
    """
    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            """Async wrapper that logs entry, exit, timing, and errors."""
            timestamp = datetime.now(timezone.utc).isoformat()
            logger.info(
                f"[REQUEST] {func.__name__} called at {timestamp}"
            )
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                logger.info(
                    f"[RESPONSE] {func.__name__} completed in {elapsed:.4f}s"
                )
                return result
            except Exception as e:
                logger.error(
                    f"[ERROR] {func.__name__} raised "
                    f"{type(e).__name__}: {e}"
                )
                raise

        return async_wrapper  # type: ignore[return-value]
    else:
        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            """Sync wrapper that logs entry, exit, timing, and errors."""
            timestamp = datetime.now(timezone.utc).isoformat()
            logger.info(
                f"[REQUEST] {func.__name__} called at {timestamp}"
            )
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                logger.info(
                    f"[RESPONSE] {func.__name__} completed in {elapsed:.4f}s"
                )
                return result
            except Exception as e:
                logger.error(
                    f"[ERROR] {func.__name__} raised "
                    f"{type(e).__name__}: {e}"
                )
                raise

        return sync_wrapper  # type: ignore[return-value]
