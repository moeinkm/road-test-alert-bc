from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api
from app.core.config import settings
from app.exceptions import (
    SubscriptionException,
    LeadException,
    AuthException,
    ValidationException,
    WebhookException
)
from app.exceptions.error_types import ErrorType

app = FastAPI(title=settings.PROJECT_NAME)


# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # In production, replace with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
@app.exception_handler(SubscriptionException)
async def subscription_exception_handler(request: Request, exc: SubscriptionException):
    """Handle subscription-specific exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_code": exc.error_code.value,
            "type": ErrorType.SUBSCRIPTION_ERROR.value
        }
    )

@app.exception_handler(LeadException)
async def lead_exception_handler(request: Request, exc: LeadException):
    """Handle lead-specific exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_code": exc.error_code.value,
            "type": ErrorType.LEAD_ERROR.value
        }
    )

@app.exception_handler(AuthException)
async def auth_exception_handler(request: Request, exc: AuthException):
    """Handle authentication-specific exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_code": exc.error_code.value,
            "type": ErrorType.AUTH_ERROR.value
        }
    )

@app.exception_handler(ValidationException)
async def validation_exception_handler(request: Request, exc: ValidationException):
    """Handle validation-specific exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_code": exc.error_code.value,
            "type": ErrorType.VALIDATION_ERROR.value
        }
    )

@app.exception_handler(WebhookException)
async def webhook_exception_handler(request: Request, exc: WebhookException):
    """Handle webhook-specific exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_code": exc.error_code.value,
            "type": ErrorType.WEBHOOK_ERROR.value
        }
    )

@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """Handle remaining ValueError exceptions (fallback)"""
    error_msg = str(exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"Internal server error: {error_msg}",
            "error_code": "INTERNAL_ERROR",
            "type": ErrorType.VALUE_ERROR.value
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle any other unhandled exceptions"""
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"Internal server error: {str(exc)}",
            "error_code": "INTERNAL_ERROR",
            "type": ErrorType.GENERAL_ERROR.value
        }
    )

# Include routers
app.include_router(api.api_router, prefix=settings.API_V1_STR)