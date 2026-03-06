from __future__ import annotations

import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class RequestIDMiddleware(BaseHTTPMiddleware):
    header_name = "X-Request-ID"

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get(self.header_name, str(uuid4()))
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers[self.header_name] = request_id
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log request start and end with method, path, status_code, latency."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        request_id = getattr(request.state, "request_id", None)
        logger.info(
            "Request started %s %s",
            request.method,
            request.url.path,
            extra={"request_id": request_id} if request_id else {},
        )
        response = await call_next(request)
        latency_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "Request finished %s %s %s %.2fms",
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
            extra={"request_id": request_id} if request_id else {},
        )
        return response
