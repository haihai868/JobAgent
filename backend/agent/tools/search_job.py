from langchain_core.tools import tool
from app.schemas.job import JobSearchRequest
from app.services.job_service import JobService
import uuid
from app.core.database import get_db
from sqlalchemy.orm import Session
from fastapi import Depends

@tool(args_schema=JobSearchRequest)
def search_jobs_in_db(request: JobSearchRequest, db: Session = Depends(get_db)):
    return JobService.search_jobs(db, uuid.uuid4(), request)

@tool(args_schema=JobSearchRequest)
def search_jobs_in_internet(request: JobSearchRequest):
    pass