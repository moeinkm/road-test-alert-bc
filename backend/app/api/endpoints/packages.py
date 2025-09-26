from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

from app.crud.crud_package import PackageRepository
from app.db.session import get_db
from app.schemas import PackageResponse

router = APIRouter()


@router.get("", response_model=List[PackageResponse])
async def get_packages(db: Session = Depends(get_db)):
    """Get all available packages from local database"""
    package_repo = PackageRepository(db)
    
    # Get all packages from local database only
    packages = package_repo.get_all()

    return packages
