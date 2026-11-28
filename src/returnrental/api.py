from functools import lru_cache
from pathlib import Path
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .workflow import Session,return_DEFAULT_INPUT,return_DEFAULT_CLOCK
from .profile import return_TITLE,return_ROLE,return_DOCUMENT,return_OUTCOME,return_UNIT,return_ACTION,return_HOLD,return_BASE_CAPACITY,return_CAPACITY_LABEL,return_AREA_NAMES,return_BRIEF
from .return_evidence.service import return_ReceiptStore, return_export_plan, return_verify_receipt_chain, return_signed_batch_totals, return_signed_review_queue
from .return_evidence.contracts import return_ReplayConflict, return_StalePlan

app = FastAPI(title=return_TITLE,description=return_BRIEF,version='1.0.0')
return_WEB = Path(__file__).with_name('web')
app.mount('/assets',StaticFiles(directory=return_WEB),name='assets')

class return_Scenario(BaseModel):
    capacity: int = Field(default=return_BASE_CAPACITY, strict=True, ge=0, le=5000)
    unavailable: list[str] = Field(default_factory=list, max_length=3)

class return_Issue(return_Scenario):
    fingerprint: str = Field(min_length=64,max_length=64)
    key: str = Field(min_length=4,max_length=96)
    operator: str = Field(min_length=1,max_length=64)
    expected_revision: int = Field(ge=0)

@lru_cache(maxsize=3)
def return_from_disk(source,clock,source_mtime,clock_mtime):
    return Session(source,clock)


def current():
    try:
        source = Path(os.environ.get('BATCH_SOURCE',return_DEFAULT_INPUT))
        clock = Path(os.environ.get('BATCH_CLOCK',return_DEFAULT_CLOCK))
        return return_from_disk(source,clock,source.stat().st_mtime_ns,clock.stat().st_mtime_ns)
    except (OSError,ValueError) as return_error:
        raise HTTPException(status_code=422,detail=str(return_error)) from return_error


def return_storage():
    return_destination = Path(os.environ.get('DECISION_LOG','state/receipts.db'))
    return_destination.parent.mkdir(parents=True,exist_ok=True)
    return return_ReceiptStore(return_destination)


def return_preview(session,scenario):
    try:
        return session.document(scenario.capacity,scenario.unavailable)
    except ValueError as return_error:
        raise HTTPException(status_code=422,detail=str(return_error)) from return_error

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def return_workbench():
    return (return_WEB/'index.html').read_text(encoding='utf-8')

@app.get('/health')
def return_health():
    return {'status':'ok','project':'returnrental'}

@app.get('/api/catalog')
def return_catalog():
    return {'title':return_TITLE,'role':return_ROLE,'document':return_DOCUMENT,'outcome':return_OUTCOME,'unit':return_UNIT,'action':return_ACTION,
            'hold':return_HOLD,'capacity':return_BASE_CAPACITY,'capacity_label':return_CAPACITY_LABEL,'areas':return_AREA_NAMES,'brief':return_BRIEF}

@app.get('/api/plan')
def return_active_plan():
    report = current().document()
    return_latest = return_storage().latest()
    return {'report':report,'revision':return_latest.revision if return_latest else 0}

@app.post('/api/preview')
def scenario(request:return_Scenario):
    session = current()
    return {'report':return_preview(session,request),'comparison':session.difference(request.capacity,request.unavailable)}

@app.get('/api/records/{reference}')
def return_record(reference:str):
    try:
        return current().explain(reference)
    except KeyError as return_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from return_error

@app.get('/api/evidence')
def return_evidence():
    return current().evidence()

@app.get('/api/diagnostics')
def return_diagnostics():
    return current().diagnostics()

@app.get('/api/rejections')
def return_rejections():
    return {'rows':current().rejection_manifest()}

@app.get('/api/export')
def return_file_export(capacity:Annotated[int,Query(ge=0,le=5000)]=return_BASE_CAPACITY,
                unavailable:Annotated[list[str] | None,Query()]=None):
    try:
        key,plan,_ = current().preview(capacity,unavailable or ())
    except ValueError as return_error:
        raise HTTPException(status_code=422,detail=str(return_error)) from return_error
    return_file = return_export_plan(plan,key)
    return Response(return_file.contents,media_type='text/csv; charset=utf-8',headers={
        'Content-Disposition':f'attachment; filename="{return_file.filename}"','X-Content-SHA256':return_file.sha256})

@app.post('/api/issue')
def return_issue(request:return_Issue):
    report = return_preview(current(),request)
    if report['fingerprint']!=request.fingerprint:
        raise HTTPException(status_code=409,detail='预览已变更，请重算后签发')
    try:
        return_entry,return_created = return_storage().publish(request.key,request.operator,request.expected_revision,report)
    except (return_StalePlan,return_ReplayConflict) as return_error:
        raise HTTPException(status_code=409,detail=str(return_error)) from return_error
    except ValueError as return_error:
        raise HTTPException(status_code=422,detail=str(return_error)) from return_error
    return JSONResponse(return_entry.public(),status_code=201 if return_created else 200)

@app.get('/api/issued')
def return_signed_index():
    return_book = return_storage()
    return {'history':return_book.timeline(),'integrity':return_verify_receipt_chain(return_book)}

@app.get('/api/issued/{revision}/review')
def return_signed_review(revision:int):
    return_tasks=return_signed_review_queue(return_storage(),revision)
    if return_tasks is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return {'review':return_tasks}

@app.get('/api/issued/{revision}/totals')
def return_signed_totals(revision:int):
    return_result=return_signed_batch_totals(return_storage(),revision)
    if return_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return return_result

@app.get('/api/issued/{revision}')
def return_signed_revision(revision:int):
    return_result=return_storage().revision(revision)
    if return_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return return_result.public()
