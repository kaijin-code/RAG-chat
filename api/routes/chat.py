import asyncio
import json
from queue import Queue
from threading import Thread

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from api.deps import get_pipeline
from auth.dependencies import get_current_user
from core.pipeline import RAGPipeline
from models.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])

_SENTINEL = object()


@router.post("/chat")
async def chat(
    request: ChatRequest,
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    token_queue: Queue = Queue()
    user_id = current_user["id"]

    def _run_sync():
        try:
            for token in pipeline.stream_query(
                request.question,
                conversation_id=request.conversation_id,
                user_id=user_id,
            ):
                token_queue.put(token)
        except Exception as e:
            token_queue.put(f"生成回答时出错: {e}")
        finally:
            token_queue.put(_SENTINEL)

    async def event_generator():
        Thread(target=_run_sync, daemon=True).start()
        while True:
            try:
                token = await asyncio.to_thread(token_queue.get, timeout=60)
            except Exception:
                break
            if token is _SENTINEL:
                break
            if isinstance(token, str) and token.startswith("__META__"):
                meta_json = token[len("__META__"):]
                yield f"data: {json.dumps({'type': 'meta', 'data': json.loads(meta_json)}, ensure_ascii=False)}\n\n"
            elif isinstance(token, str) and token.startswith("__SOURCES__"):
                sources_json = token[len("__SOURCES__"):]
                yield f"data: {json.dumps({'type': 'sources', 'data': json.loads(sources_json)}, ensure_ascii=False)}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'token', 'data': token}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
