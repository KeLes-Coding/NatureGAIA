# -*- coding: utf-8 -*-
"""
SQLAlchemy + MySQL 连接管理
支持通过环境变量或 .env 文件配置连接串
"""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:password@localhost:3306/naturegaia"
)


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI 依赖注入用：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """创建所有表（首次运行时调用）"""
    from src.db.models import Base as ModelBase  # noqa: F401
    ModelBase.metadata.create_all(bind=engine)
    print("[DB] 数据库表初始化完成")


def check_db_connection() -> bool:
    """检查数据库连接是否可用"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        print(f"[DB] 连接检查失败: {e}")
        return False
