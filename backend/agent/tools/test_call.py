from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
import uuid

from app.core.database import SessionLocal


def search_jobs_in_db(request: JobSearchRequest):
    """
    Search jobs in the database based on the user's job search criteria.
    """

    db = SessionLocal()

    try:
        return JobService.search_jobs(db=db, user_id=uuid.uuid4(), request=request)
    finally:
        db.close()

jobs = search_jobs_in_db(JobSearchRequest(target_role="front"))
print(jobs)