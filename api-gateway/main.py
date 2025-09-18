"""
WeChat Daily Insight API Gateway
混合架构的API网关，整合 chatlog 和 wechat-insight-engine
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException, Request, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from datetime import datetime, date, timedelta

# 导入本地模块
from mcp_server import get_mcp_server, MCPServer
from hybrid_source import HybridDataSource

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ==================== 数据模型 ====================

class MessageQuery(BaseModel):
    """消息查询参数"""
    date: str = Field(default=None, description="日期 (YYYY-MM-DD)")
    start_date: Optional[str] = Field(default=None, description="开始日期")
    end_date: Optional[str] = Field(default=None, description="结束日期")
    talker: Optional[str] = Field(default=None, description="对话者ID")
    group: Optional[str] = Field(default=None, description="群组ID")
    limit: int = Field(default=1000, ge=1, le=10000, description="返回数量限制")
    offset: int = Field(default=0, ge=0, description="偏移量")
    format: str = Field(default="json", pattern="^(json|csv|text)$", description="输出格式")


class ReportRequest(BaseModel):
    """报告生成请求"""
    date: str = Field(..., description="日期 (YYYY-MM-DD)")
    type: str = Field(default="daily", pattern="^(daily|weekly|monthly)$", description="报告类型")
    format: str = Field(default="markdown", pattern="^(markdown|html|pdf|excel)$", description="输出格式")
    include_charts: bool = Field(default=True, description="是否包含图表")
    custom_template: Optional[str] = Field(default=None, description="自定义模板")


class AnalysisRequest(BaseModel):
    """分析请求"""
    date: str = Field(..., description="日期")
    analysis_type: str = Field(default="comprehensive", description="分析类型")
    options: Dict[str, Any] = Field(default={}, description="分析选项")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    services: Dict[str, str]
    version: str


# ==================== 应用生命周期管理 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("Starting WeChat Daily Insight API Gateway...")
    
    # 初始化服务
    app.state.mcp_server = get_mcp_server()
    app.state.data_source = HybridDataSource()
    
    # 检查服务状态
    await check_services_status()
    
    logger.info("API Gateway started successfully")
    
    yield
    
    # 关闭时
    logger.info("Shutting down API Gateway...")
    
    # 清理资源
    if hasattr(app.state, 'mcp_server'):
        await app.state.mcp_server.client.aclose()
    
    logger.info("API Gateway shut down")


async def check_services_status():
    """检查依赖服务状态"""
    services_status = {}
    
    # 检查 chatlog
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:5030/health", timeout=5)
            services_status['chatlog'] = 'healthy' if response.status_code == 200 else 'unhealthy'
    except:
        services_status['chatlog'] = 'unavailable'
        logger.warning("chatlog service is not available")
    
    # 检查 Redis
    try:
        import aioredis
        redis = await aioredis.create_redis_pool('redis://localhost:6379')
        await redis.ping()
        services_status['redis'] = 'healthy'
        redis.close()
        await redis.wait_closed()
    except:
        services_status['redis'] = 'unavailable'
        logger.warning("Redis service is not available")
    
    return services_status


# ==================== FastAPI 应用初始化 ====================

app = FastAPI(
    title="WeChat Daily Insight API",
    description="混合架构的微信聊天日报系统 API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该设置具体的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 依赖注入 ====================

async def get_mcp(request: Request) -> MCPServer:
    """获取 MCP 服务器实例"""
    return request.app.state.mcp_server


async def get_data_source(request: Request) -> HybridDataSource:
    """获取混合数据源"""
    return request.app.state.data_source


# ==================== API 端点 ====================

@app.get("/", tags=["General"])
async def root():
    """API 根路径"""
    return {
        "service": "WeChat Daily Insight API Gateway",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "mcp": "/mcp",
            "api": "/api/v1/*"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["General"])
async def health_check():
    """健康检查端点"""
    services_status = await check_services_status()
    
    return HealthResponse(
        status="healthy" if all(s == "healthy" for s in services_status.values()) else "degraded",
        timestamp=datetime.now().isoformat(),
        services=services_status,
        version="1.0.0"
    )


# ==================== MCP 协议端点 ====================

@app.get("/mcp", tags=["MCP"])
async def mcp_endpoint(request: Request, mcp: MCPServer = Depends(get_mcp)):
    """MCP Streamable HTTP 端点"""
    return await mcp.handle_request(request)


@app.post("/mcp", tags=["MCP"])
async def mcp_post_endpoint(request: Request, mcp: MCPServer = Depends(get_mcp)):
    """MCP Streamable HTTP POST 端点"""
    return await mcp.handle_request(request)


# ==================== 消息相关 API ====================

@app.get("/api/v1/messages", tags=["Messages"])
async def get_messages(
    query: MessageQuery = Depends(),
    data_source: HybridDataSource = Depends(get_data_source)
):
    """获取聊天消息"""
    try:
        # 确定日期范围
        if query.start_date and query.end_date:
            date_range = (query.start_date, query.end_date)
        elif query.date:
            date_range = query.date
        else:
            # 默认今天
            date_range = datetime.now().strftime("%Y-%m-%d")
        
        # 获取消息
        messages = await data_source.get_messages(
            date=date_range,
            talker=query.talker or query.group,
            limit=query.limit,
            offset=query.offset,
            format=query.format
        )
        
        return messages
        
    except Exception as e:
        logger.error(f"Error getting messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/contacts", tags=["Contacts"])
async def get_contacts(
    type: str = Query(default="all", regex="^(all|friend|group)$"),
    data_source: HybridDataSource = Depends(get_data_source)
):
    """获取联系人列表"""
    try:
        contacts = await data_source.get_contacts(type=type)
        return contacts
    except Exception as e:
        logger.error(f"Error getting contacts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/sessions", tags=["Sessions"])
async def get_sessions(
    active_only: bool = Query(default=False),
    data_source: HybridDataSource = Depends(get_data_source)
):
    """获取会话列表"""
    try:
        sessions = await data_source.get_sessions(active_only=active_only)
        return sessions
    except Exception as e:
        logger.error(f"Error getting sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 分析相关 API ====================

@app.post("/api/v1/analysis/keywords", tags=["Analysis"])
async def analyze_keywords(
    request: AnalysisRequest,
    data_source: HybridDataSource = Depends(get_data_source)
):
    """关键词分析"""
    try:
        keywords = await data_source.analyze_keywords(
            date=request.date,
            **request.options
        )
        return keywords
    except Exception as e:
        logger.error(f"Error analyzing keywords: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analysis/sentiment", tags=["Analysis"])
async def analyze_sentiment(
    request: AnalysisRequest,
    data_source: HybridDataSource = Depends(get_data_source)
):
    """情感分析"""
    try:
        sentiment = await data_source.analyze_sentiment(
            date=request.date,
            **request.options
        )
        return sentiment
    except Exception as e:
        logger.error(f"Error analyzing sentiment: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/analysis/todos", tags=["Analysis"])
async def extract_todos(
    request: AnalysisRequest,
    data_source: HybridDataSource = Depends(get_data_source)
):
    """提取待办事项"""
    try:
        todos = await data_source.extract_todos(
            date=request.date,
            **request.options
        )
        return todos
    except Exception as e:
        logger.error(f"Error extracting todos: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 报告生成 API ====================

@app.post("/api/v1/reports", tags=["Reports"])
async def generate_report(
    request: ReportRequest,
    data_source: HybridDataSource = Depends(get_data_source)
):
    """生成报告"""
    try:
        report = await data_source.generate_report(
            date=request.date,
            report_type=request.type,
            output_format=request.format,
            include_charts=request.include_charts,
            custom_template=request.custom_template
        )
        
        # 根据格式返回不同的响应
        if request.format == "html":
            return StreamingResponse(
                content=report['content'],
                media_type="text/html"
            )
        elif request.format == "pdf":
            return StreamingResponse(
                content=report['content'],
                media_type="application/pdf",
                headers={"Content-Disposition": f"attachment; filename=report_{request.date}.pdf"}
            )
        else:
            return report
            
    except Exception as e:
        logger.error(f"Error generating report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/reports/templates", tags=["Reports"])
async def get_report_templates():
    """获取可用的报告模板"""
    templates = [
        {
            "id": "daily",
            "name": "每日报告",
            "description": "标准的每日聊天分析报告"
        },
        {
            "id": "weekly",
            "name": "周报",
            "description": "一周的聊天数据汇总分析"
        },
        {
            "id": "monthly",
            "name": "月报",
            "description": "月度深度分析报告"
        },
        {
            "id": "custom",
            "name": "自定义",
            "description": "根据需求定制的报告模板"
        }
    ]
    return {"templates": templates}


# ==================== 统计相关 API ====================

@app.get("/api/v1/stats/overview", tags=["Statistics"])
async def get_overview(
    date: str = Query(default=None, description="日期 (YYYY-MM-DD)"),
    data_source: HybridDataSource = Depends(get_data_source)
):
    """获取统计概览"""
    if not date:
        date = datetime.now().strftime("%Y-%m-%d")
    
    try:
        stats = await data_source.get_statistics(date=date)
        return stats
    except Exception as e:
        logger.error(f"Error getting statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/stats/trends", tags=["Statistics"])
async def get_trends(
    days: int = Query(default=7, ge=1, le=30),
    data_source: HybridDataSource = Depends(get_data_source)
):
    """获取趋势数据"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        trends = await data_source.get_trends(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )
        
        return trends
    except Exception as e:
        logger.error(f"Error getting trends: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 错误处理 ====================

@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """404 错误处理"""
    return JSONResponse(
        status_code=404,
        content={"error": "Not Found", "path": str(request.url.path)}
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc: Exception):
    """500 错误处理"""
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal Server Error", "message": str(exc)}
    )


# ==================== 启动入口 ====================

if __name__ == "__main__":
    import uvicorn
    
    # 从环境变量读取配置
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    reload = os.getenv("API_RELOAD", "true").lower() == "true"
    
    # 启动服务器
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )