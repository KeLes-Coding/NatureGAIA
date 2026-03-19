# -*- coding: utf-8 -*-
"""FastAPI 应用入口"""
from fastapi import FastAPI
from src.api.routes.tasks import router as tasks_router

app = FastAPI(
    title="NatureGAIA API",
    description="LightManus Agent 框架的 HTTP 接口层",
    version="1.0.0",
)

app.include_router(tasks_router)


@app.get("/health")
def health():
    return {"status": "ok"}
