"""Health check endpoint."""

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.config import Settings

router = APIRouter(prefix="/api", tags=["health"])


class HealthResponse(BaseModel):
    """Structured response returned by the health check endpoint."""

    status: str
    service: str
    version: str
    environment: str


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    """Report service readiness without exposing internal system details."""
    settings: Settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )
