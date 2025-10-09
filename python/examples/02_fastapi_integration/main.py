"""
FastAPI + OpenTelemetry 完整集成示例
展示: FastAPI + SQLAlchemy + Redis + httpx 的完整追踪
"""
import os
import json
import asyncio
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
import redis
import httpx

# 本地模块
from database import get_db, engine, init_db
from models import User, Post
from tracing import init_tracing

# 导入OpenTelemetry
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# ==================== Pydantic模型 ====================

class UserCreate(BaseModel):
    """创建用户的请求模型"""
    name: str
    email: EmailStr


class UserResponse(BaseModel):
    """用户响应模型"""
    id: int
    name: str
    email: str
    created_at: str


class PostCreate(BaseModel):
    """创建文章的请求模型"""
    title: str
    content: str
    user_id: int


class PostResponse(BaseModel):
    """文章响应模型"""
    id: int
    title: str
    content: str
    user_id: int
    created_at: str


# ==================== 初始化应用 ====================

# 创建FastAPI应用
app = FastAPI(
    title="FastAPI + OpenTelemetry Demo",
    description="完整的FastAPI可观测性示例",
    version="1.0.0"
)

# 初始化数据库
init_db()

# 初始化OpenTelemetry (返回tracer用于手动追踪)
tracer = init_tracing(app, engine)

# 初始化Redis客户端
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", 6379)),
    db=int(os.getenv("REDIS_DB", 0)),
    decode_responses=True
)

print("🚀 FastAPI application started successfully!")


# ==================== 健康检查 ====================

@app.get("/health")
async def health_check():
    """健康检查端点"""
    span = trace.get_current_span()
    span.set_attribute("health.check", "ok")
    
    return {
        "status": "healthy",
        "service": "fastapi-otlp-demo",
        "tracing": "enabled",
        "database": "connected",
        "redis": "connected"
    }


# ==================== 用户API ====================

@app.post("/users/", response_model=UserResponse)
async def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """
    创建新用户
    演示: 数据库写入追踪
    """
    span = trace.get_current_span()
    span.set_attribute("user.name", user.name)
    span.set_attribute("user.email", user.email)
    
    try:
        # 创建用户 (SQLAlchemy自动追踪)
        db_user = User(name=user.name, email=user.email)
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        span.add_event("user_created", {"user_id": db_user.id})
        
        # 清除缓存
        with tracer.start_as_current_span("invalidate_cache"):
            redis_client.delete(f"user:{db_user.id}")
        
        return UserResponse(**db_user.to_dict())
    
    except Exception as e:
        span.set_status(Status(StatusCode.ERROR, str(e)))
        span.record_exception(e)
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """
    获取用户信息
    演示: Redis缓存 + 数据库查询追踪
    """
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 1. 检查Redis缓存
    with tracer.start_as_current_span("check_cache") as cache_span:
        cache_span.set_attribute("cache.key", f"user:{user_id}")
        cached = redis_client.get(f"user:{user_id}")
        
        if cached:
            span.add_event("cache_hit", {"user_id": user_id})
            cache_span.set_attribute("cache.hit", True)
            return JSONResponse(content=json.loads(cached))
        
        span.add_event("cache_miss", {"user_id": user_id})
        cache_span.set_attribute("cache.hit", False)
    
    # 2. 查询数据库 (SQLAlchemy自动追踪)
    with tracer.start_as_current_span("query_database") as db_span:
        db_span.set_attribute("db.operation", "SELECT")
        db_span.set_attribute("db.table", "users")
        
        user = db.query(User).filter(User.id == user_id).first()
        
        if not user:
            span.set_status(Status(StatusCode.ERROR, "User not found"))
            raise HTTPException(status_code=404, detail="User not found")
    
    # 3. 写入缓存
    with tracer.start_as_current_span("update_cache") as update_span:
        user_dict = user.to_dict()
        update_span.set_attribute("cache.key", f"user:{user_id}")
        update_span.set_attribute("cache.ttl", 3600)
        
        redis_client.setex(
            f"user:{user_id}",
            3600,  # TTL: 1小时
            json.dumps(user_dict)
        )
    
    return UserResponse(**user_dict)


@app.get("/users/", response_model=List[UserResponse])
async def list_users(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """
    获取用户列表
    演示: 分页查询追踪
    """
    span = trace.get_current_span()
    span.set_attribute("pagination.skip", skip)
    span.set_attribute("pagination.limit", limit)
    
    with tracer.start_as_current_span("query_users_list"):
        users = db.query(User).offset(skip).limit(limit).all()
        span.set_attribute("results.count", len(users))
    
    return [UserResponse(**user.to_dict()) for user in users]


# ==================== 文章API ====================

@app.post("/posts/", response_model=PostResponse)
async def create_post(post: PostCreate, db: Session = Depends(get_db)):
    """
    创建文章
    演示: 关联数据验证 + 写入追踪
    """
    span = trace.get_current_span()
    span.set_attribute("post.title", post.title)
    span.set_attribute("post.user_id", post.user_id)
    
    try:
        # 验证用户存在
        with tracer.start_as_current_span("validate_user"):
            user = db.query(User).filter(User.id == post.user_id).first()
            if not user:
                span.set_status(Status(StatusCode.ERROR, "User not found"))
                raise HTTPException(status_code=404, detail="User not found")
        
        # 创建文章
        with tracer.start_as_current_span("create_post"):
            db_post = Post(
                title=post.title,
                content=post.content,
                user_id=post.user_id
            )
            db.add(db_post)
            db.commit()
            db.refresh(db_post)
        
        span.add_event("post_created", {"post_id": db_post.id})
        
        return PostResponse(**db_post.to_dict())
    
    except HTTPException:
        raise
    except Exception as e:
        span.set_status(Status(StatusCode.ERROR, str(e)))
        span.record_exception(e)
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/posts/", response_model=List[PostResponse])
async def list_posts(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """
    获取文章列表
    """
    span = trace.get_current_span()
    span.set_attribute("pagination.skip", skip)
    span.set_attribute("pagination.limit", limit)
    
    posts = db.query(Post).offset(skip).limit(limit).all()
    span.set_attribute("results.count", len(posts))
    
    return [PostResponse(**post.to_dict()) for post in posts]


@app.get("/posts/{post_id}", response_model=PostResponse)
async def get_post(post_id: int, db: Session = Depends(get_db)):
    """获取文章详情"""
    span = trace.get_current_span()
    span.set_attribute("post.id", post_id)
    
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        span.set_status(Status(StatusCode.ERROR, "Post not found"))
        raise HTTPException(status_code=404, detail="Post not found")
    
    return PostResponse(**post.to_dict())


# ==================== 异步示例 ====================

@app.get("/users/{user_id}/dashboard")
async def get_user_dashboard(user_id: int, db: Session = Depends(get_db)):
    """
    获取用户仪表板数据
    演示: asyncio.gather并行追踪
    """
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    with tracer.start_as_current_span("get_dashboard"):
        # 并行获取多个数据
        user, posts, stats = await asyncio.gather(
            fetch_user_data(user_id, db),
            fetch_user_posts(user_id, db),
            fetch_user_stats(user_id)
        )
        
        return {
            "user": user,
            "posts": posts,
            "stats": stats
        }


async def fetch_user_data(user_id: int, db: Session):
    """获取用户数据"""
    with tracer.start_as_current_span("fetch_user_data") as span:
        span.set_attribute("user.id", user_id)
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user.to_dict()


async def fetch_user_posts(user_id: int, db: Session):
    """获取用户文章"""
    with tracer.start_as_current_span("fetch_user_posts") as span:
        span.set_attribute("user.id", user_id)
        posts = db.query(Post).filter(Post.user_id == user_id).limit(5).all()
        span.set_attribute("posts.count", len(posts))
        return [post.to_dict() for post in posts]


async def fetch_user_stats(user_id: int):
    """获取用户统计 (模拟外部API调用)"""
    with tracer.start_as_current_span("fetch_user_stats") as span:
        span.set_attribute("user.id", user_id)
        span.set_attribute("api.external", True)
        
        # 模拟延迟
        await asyncio.sleep(0.1)
        
        return {
            "total_posts": 10,
            "total_views": 1234,
            "followers": 56
        }


# ==================== 外部API调用示例 ====================

@app.get("/external/joke")
async def get_random_joke():
    """
    获取随机笑话
    演示: HTTP客户端追踪 + 分布式追踪
    """
    with tracer.start_as_current_span("fetch_external_joke") as span:
        span.set_attribute("api.external", True)
        span.set_attribute("http.url", "https://official-joke-api.appspot.com/random_joke")
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                # httpx自动传播traceparent header
                response = await client.get("https://official-joke-api.appspot.com/random_joke")
                response.raise_for_status()
                
                span.set_attribute("http.status_code", response.status_code)
                span.add_event("joke_fetched")
                
                return response.json()
        
        except Exception as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.record_exception(e)
            raise HTTPException(status_code=503, detail="External API unavailable")


# ==================== 启动应用 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

