import logging
import sys
import os
import argparse
from typing import Optional

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.db.session import SessionLocal
from app.models import User, Center
from app.schemas import UserCreate
from app.crud import crud_user
from app.core.security import get_password_hash
from app.external_services.crawlers.icbc_centers_crawler import ICBCCentersCrawler

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def create_admin_user(db) -> bool:
    """Create admin user if it doesn't exist. Returns True if created, False if already exists."""
    existing_user = crud_user.get_user_by_email(db, "admin@example.com")
    if existing_user:
        logger.info("ℹ️ Admin user already exists")
        return False
    
    try:
        admin_user_data = UserCreate(
            email="admin@example.com",
            password="admin123"  # In production, this should be set via environment variable
        )
        crud_user.create_user(db, admin_user_data)
        logger.info("✅ Successfully created admin user")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to create admin user: {e}")
        raise


def seed_centers_data(force: bool = False) -> bool:
    """Fetch and seed ICBC centers. Returns True if successful, False otherwise."""
    try:
        with SessionLocal() as db:
            existing_center = db.scalar(select(Center.id).limit(1))
            
            if existing_center and not force:
                logger.info("ℹ️ ICBC centers already exist, skipping center seeding")
                return True
            
            logger.info("🕷️ Fetching ICBC test centers...")
            crawler = ICBCCentersCrawler()
            crawler.run()
            logger.info("✅ Successfully fetched and inserted ICBC test centers")
            return True
            
    except Exception as e:
        logger.warning(f"⚠️ Failed to fetch ICBC centers: {e}")
        logger.info("ℹ️ You can run the crawler manually later or add sample data")
        return False


def run(seed_users: bool = True, seed_centers: bool = True, force: bool = False):
    """Main seeding function with configurable options."""
    logger.info("🌱 Starting database seeding...")
    
    try:
        with SessionLocal() as db:
            # Seed users if requested
            if seed_users:
                create_admin_user(db)
            
            # Seed centers if requested
            if seed_centers:
                seed_centers_data(force)
            
            logger.info("🎉 Database seeding completed successfully!")
            
    except SQLAlchemyError as e:
        logger.error(f"❌ Database error during seeding: {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error during seeding: {e}")
        raise

def main():
    """Main entry point with command line argument parsing."""
    parser = argparse.ArgumentParser(description="Seed the database with initial data")
    parser.add_argument(
        "--users", 
        action="store_true", 
        default=True,
        help="Seed users (default: True)"
    )
    parser.add_argument(
        "--no-users", 
        action="store_true",
        help="Skip seeding users"
    )
    parser.add_argument(
        "--centers", 
        action="store_true", 
        default=True,
        help="Seed centers (default: True)"
    )
    parser.add_argument(
        "--no-centers", 
        action="store_true",
        help="Skip seeding centers"
    )
    parser.add_argument(
        "--force", 
        action="store_true",
        help="Force re-seeding even if data already exists"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Determine what to seed
    seed_users = args.users and not args.no_users
    seed_centers = args.centers and not args.no_centers
    
    if not seed_users and not seed_centers:
        logger.error("❌ Nothing to seed. Use --users and/or --centers")
        return 1
    
    try:
        run(seed_users=seed_users, seed_centers=seed_centers, force=args.force)
        return 0
    except Exception as e:
        logger.error(f"❌ Seeding failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
