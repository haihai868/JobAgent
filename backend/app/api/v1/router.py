from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.cvs import router as cvs_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.saved_jobs import router as saved_jobs_router
from app.api.v1.analysis import router as analysis_router
from app.api.v1.agent import router as agent_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.admin import admin_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(cvs_router)
api_router.include_router(profiles_router)
api_router.include_router(jobs_router)
api_router.include_router(saved_jobs_router)
api_router.include_router(analysis_router)
api_router.include_router(agent_router)
api_router.include_router(notifications_router)
api_router.include_router(admin_router)

