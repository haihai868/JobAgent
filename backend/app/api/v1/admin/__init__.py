from fastapi import APIRouter, Depends

from app.api.deps import require_admin
from app.api.v1.admin.ai_monitoring import router as ai_monitoring_router
from app.api.v1.admin.cvs import router as cvs_router
from app.api.v1.admin.dashboard import router as dashboard_router
from app.api.v1.admin.health import router as health_router
from app.api.v1.admin.jobs import router as jobs_router
from app.api.v1.admin.users import router as users_router

admin_router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin)],
)
admin_router.include_router(health_router)
admin_router.include_router(dashboard_router)
admin_router.include_router(users_router)
admin_router.include_router(jobs_router)
admin_router.include_router(cvs_router)
admin_router.include_router(ai_monitoring_router)
