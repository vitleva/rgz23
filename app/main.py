from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app import services
from app.db import SessionLocal
from app.exceptions import DomainError, InvalidData
from app.schemas import ActionRequest, ActionsOut, ErrorOut, HealthOut, HistoryOut, Status, ThesisCreate, ThesisList, ThesisOut
from app.states import state_for

app = FastAPI(title='Учёт ВКР', version='1.0', responses={403: {'model': ErrorOut}, 404: {'model': ErrorOut}, 409: {'model': ErrorOut}, 422: {'model': ErrorOut}})
PREFIX = '/api/v1/theses'
Role = Annotated[str, Header(alias='X-Role', min_length=1, max_length=32)]
Actor = Annotated[str, Header(alias='X-Actor', min_length=1, max_length=150)]


def error(status, code, detail):
    return JSONResponse(status_code=status, content={'error': code, 'detail': detail})


@app.exception_handler(DomainError)
async def domain_error(request: Request, exc: DomainError):
    return error(exc.status_code, exc.code, exc.detail)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    detail = '; '.join('.'.join(map(str, e['loc'])) + ': ' + e['msg'] for e in exc.errors())
    return error(422, 'VALIDATION_ERROR', detail)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, 'HTTP_ERROR', str(exc.detail))


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return error(503, 'DATABASE_ERROR', 'База данных недоступна или операция не выполнена')


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return error(500, 'INTERNAL_ERROR', 'Внутренняя ошибка сервера')

@app.post(PREFIX, response_model=ThesisOut, status_code=201)
def create(data: ThesisCreate, role: Role, actor: Actor):
    with SessionLocal.begin() as db:
        thesis = services.create_thesis(db, data, role, actor)
    return thesis


@app.get(PREFIX, response_model=ThesisList)
def get_list(status: Annotated[list[Status] | None, Query()] = None,
             created_from: datetime | None = None, created_to: datetime | None = None,
             group_name: str | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 20,
             offset: Annotated[int, Query(ge=0)] = 0):
    created_from = normalize_date(created_from)
    created_to = normalize_date(created_to)
    if created_from and created_to and created_from > created_to:
        raise InvalidData('created_from должен быть не позже created_to')
    with SessionLocal() as db:
        return services.list_theses(db, status, created_from, created_to, group_name, limit, offset)


def normalize_date(value):
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@app.get(PREFIX + '/{id}', response_model=ThesisOut)
def get_one(id: UUID):
    with SessionLocal() as db:
        return services.get_thesis(db, id)


@app.get(PREFIX + '/{id}/actions', response_model=ActionsOut)
def get_actions(id: UUID, role: Role):
    with SessionLocal() as db:
        thesis = services.get_thesis(db, id)
        return {'actions': state_for(thesis.status).actions_for(role)}


@app.post(PREFIX + '/{id}/actions/{action}', response_model=ThesisOut)
def action(id: UUID, action: str, data: ActionRequest, role: Role, actor: Actor):
    with SessionLocal.begin() as db:
        thesis = services.execute_action(db, id, action, data, role, actor)
    return thesis


@app.get(PREFIX + '/{id}/history', response_model=list[HistoryOut])
def history(id: UUID):
    with SessionLocal() as db:
        return services.get_history(db, id)


@app.get('/health', response_model=HealthOut, responses={503: {'model': ErrorOut}})
def health():
    try:
        with SessionLocal() as db:
            db.execute(text('SELECT 1'))
    except SQLAlchemyError:
        return error(503, 'DATABASE_UNAVAILABLE', 'База данных недоступна')
    return {'status': 'ok', 'db': 'ok'}
