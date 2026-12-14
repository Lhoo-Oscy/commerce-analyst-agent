from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from .config import Settings
from .ingest import metadata
from .schemas import CreateAnalysis, ResumeAnalysis
from .service import AnalysisService, BusyError


@lru_cache
def get_service():
    return AnalysisService(Settings.load())


@asynccontextmanager
async def lifespan(app):
    service = get_service()
    yield
    service.close()
    get_service.cache_clear()


app = FastAPI(title="Commerce Analyst Agent", version="0.1.0", lifespan=lifespan)


def translate_error(exc):
    if isinstance(exc, KeyError):
        return HTTPException(404, "任务不存在")
    if isinstance(exc, BusyError):
        return HTTPException(409, str(exc))
    if isinstance(exc, FileNotFoundError):
        return HTTPException(503, str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(409 if "继续" in str(exc) or "数据" in str(exc) else 422, str(exc))
    return HTTPException(500, "服务内部错误，请检查本地日志")


@app.get("/health")
def health():
    settings = Settings.load()
    try:
        info = metadata(settings.warehouse)
    except FileNotFoundError:
        info = None
    return {"status": "ok", "mode": settings.mode, "model_configured": bool(settings.api_key),
            "data_ready": info is not None, "data": info}


@app.post("/analyses")
def create_analysis(body: CreateAnalysis):
    try:
        return get_service().create(body.question, body.variant)
    except Exception as exc:
        raise translate_error(exc) from exc


@app.get("/analyses")
def list_analyses():
    return [{"id": r["id"], "question": r["question"], "status": r["status"], "created": r["created"],
             "backend": r["backend"], "variant": r["variant"]} for r in get_service().store.list()]


@app.get("/analyses/{run_id}")
def read_analysis(run_id: str):
    try:
        return get_service().store.get(run_id)
    except Exception as exc:
        raise translate_error(exc) from exc


@app.post("/analyses/{run_id}/follow")
def follow_analysis(run_id: str, body: ResumeAnalysis):
    try:
        return get_service().follow(run_id, body.answer)
    except Exception as exc:
        raise translate_error(exc) from exc


@app.post("/analyses/{run_id}/resume")
def resume_analysis(run_id: str, body: ResumeAnalysis):
    try:
        return get_service().resume(run_id, body.answer)
    except Exception as exc:
        raise translate_error(exc) from exc


@app.get("/analyses/{run_id}/report", response_class=PlainTextResponse)
def download_report(run_id: str):
    try:
        run = get_service().store.get(run_id)
        if not run.get("report"):
            raise HTTPException(409, "尚未生成报告")
        return run["report"]["markdown"]
    except HTTPException:
        raise
    except Exception as exc:
        raise translate_error(exc) from exc
