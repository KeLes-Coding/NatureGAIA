# -*- coding: utf-8 -*-
"""
FastAPI 服务启动入口
运行: python api_server.py
访问: http://localhost:8000/docs
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.api.main:app", host="0.0.0.0", port=8000, reload=True)
