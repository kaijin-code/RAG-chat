from fastapi import APIRouter, Depends

from api.deps import get_pipeline
from auth.dependencies import get_current_user
from core.pipeline import RAGPipeline

router = APIRouter(prefix="/api", tags=["stats"])


@router.get("/stats")
def get_stats(
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    return pipeline.get_stats()
