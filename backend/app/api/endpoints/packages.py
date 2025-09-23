from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.crud.crud_subscription import PackageRepository
from app.db.session import get_db
from app.schemas import PackageResponse

router = APIRouter()


@router.get("", response_model=list[PackageResponse])
async def get_packages(db: Session = Depends(get_db)):
    """Get all available packages"""
    repo = PackageRepository(db)
    return repo.get_active_packages()
