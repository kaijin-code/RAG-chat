from fastapi import APIRouter, Depends, HTTPException

from api.deps import get_pipeline
from auth.dependencies import get_current_user
from core.pipeline import RAGPipeline
from models.schemas import ConversationDetail, ConversationMeta

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationMeta])
def list_conversations(
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    return pipeline.list_conversations(user_id=current_user["id"])


@router.post("")
def create_conversation(
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    conv_id = pipeline.create_conversation(user_id=current_user["id"])
    return {"id": conv_id}


@router.get("/{conv_id}", response_model=ConversationDetail)
def get_conversation(
    conv_id: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    try:
        return pipeline.get_conversation(user_id=current_user["id"], conv_id=conv_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{conv_id}")
def delete_conversation(
    conv_id: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    pipeline.delete_conversation(user_id=current_user["id"], conv_id=conv_id)
    return {"message": "deleted"}
