from fastapi import APIRouter
from app.api.endpoints import auth, centers, lead, subscription, packages, webhooks, health

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(centers.router, prefix="/centers", tags=["centers"])
api_router.include_router(lead.router, prefix="/lead", tags=["lead"])
api_router.include_router(subscription.router, prefix="/subscriptions", tags=["subscriptions"])
api_router.include_router(packages.router, prefix="/packages", tags=["packages"])
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
api_router.include_router(health.router, prefix='', tags=["health"])
