from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.auth import authenticate, current_user
from app.services import extract_and_save_facts, get_facts
from app.schemas import FactsResponse, ForwardRequest, InfoResponse, LoginRequest, TokenResponse

router = APIRouter()


@router.get("/info")
async def info() -> InfoResponse:
    return InfoResponse(description="Сервис извлечения и хранения памяти о пользователе для чатовой LLM.")


@router.post("/login")
async def login(data: LoginRequest) -> TokenResponse:
    return TokenResponse(access_token=authenticate(data.username, data.password))


@router.get("/facts")
async def facts(
    user_id: int = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FactsResponse:
    return await get_facts(session, user_id)


@router.post("/forward")
async def forward(
    data: ForwardRequest,
    user_id: int = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> FactsResponse:
    return await extract_and_save_facts(session, user_id, data)
