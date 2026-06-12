import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from loguru import logger

from api.deps import get_pipeline
from auth.dependencies import get_current_user
from config.settings import settings
from core.pipeline import RAGPipeline
from models.schemas import IngestResult

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("")
def list_documents(
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    return pipeline.list_documents()


@router.post("/upload", response_model=IngestResult)
async def upload_and_ingest(
    file: UploadFile,
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    doc_dir = Path(settings.DOCUMENT_DIR)
    doc_dir.mkdir(parents=True, exist_ok=True)

    save_path = doc_dir / file.filename
    with save_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    logger.info(f"文件已保存: {save_path}")
    result = pipeline.ingest(str(save_path))
    return result


@router.delete("/{source:path}")
def delete_document(
    source: str,
    pipeline: RAGPipeline = Depends(get_pipeline),
    current_user: dict = Depends(get_current_user),
):
    try:
        pipeline.delete_document(source)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"message": f"已删除: {source}"}
