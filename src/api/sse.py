import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi.responses import StreamingResponse

_SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


async def _encode(events: AsyncIterator[dict[str, Any]]) -> AsyncIterator[str]:
    async for event in events:
        yield f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


def sse_response(events: AsyncIterator[dict[str, Any]]) -> StreamingResponse:
    """Wrap `{type, data}` events into a Server-Sent Events response."""
    return StreamingResponse(_encode(events), media_type="text/event-stream", headers=_SSE_HEADERS)
