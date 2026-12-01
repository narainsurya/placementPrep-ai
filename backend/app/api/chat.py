from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.config import Settings, get_settings
from app.core.rate_limit import limit_chat_requests
from app.core.security import get_current_user
from app.models.auth import AuthenticatedUser
from app.models.chat import ChatFilterOptions, ChatRequest, ChatResponse
from app.services.rag import answer_placement_query, stream_placement_query
from app.services.retrieval import get_available_filter_options

router = APIRouter(prefix="/chat", tags=["chatbot"])


@router.get("/filters", response_model=ChatFilterOptions)
def list_chat_filters(
    _current_user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ChatFilterOptions:
    """Return available company, batch, round, and domain filters for authenticated students."""
    return get_available_filter_options(settings)


@router.post(
    "",
    response_model=ChatResponse,
    dependencies=[Depends(limit_chat_requests)],
)
def chat_query(
    payload: ChatRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Answer a placement question using metadata filtering, hybrid retrieval, and Gemini."""
    return answer_placement_query(payload, settings)


@router.post(
    "/stream",
    dependencies=[Depends(limit_chat_requests)],
)
def chat_stream(
    payload: ChatRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream source metadata and Gemini answer tokens over Server-Sent Events."""
    return StreamingResponse(
        stream_placement_query(payload, settings),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

