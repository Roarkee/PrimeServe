from fastapi import FastAPI
from .routes import router as main_router

app = FastAPI(
    title="PrimeServe Auth & Identity Service",
    description="Multi-tenant restaurant identity, branch, employee, invitation, RBAC, and device management service.",
    version="1.0.0",
)

app.include_router(main_router)
