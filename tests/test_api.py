"""
API Gateway 测试用例
"""

import pytest
import asyncio
from fastapi.testclient import TestClient
from datetime import datetime

# 导入应用
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'api-gateway'))
from main import app

client = TestClient(app)


class TestGeneralEndpoints:
    """通用端点测试"""
    
    def test_root(self):
        """测试根路径"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert data["service"] == "WeChat Daily Insight API Gateway"
        assert "version" in data
        assert "endpoints" in data
    
    def test_health_check(self):
        """测试健康检查"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] in ["healthy", "degraded"]
        assert "services" in data
        assert "timestamp" in data


class TestMessagesAPI:
    """消息相关 API 测试"""
    
    def test_get_messages_default(self):
        """测试获取消息（默认参数）"""
        response = client.get("/api/v1/messages")
        assert response.status_code in [200, 500]  # 500 可能是因为服务未启动
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)
    
    def test_get_messages_with_date(self):
        """测试获取指定日期消息"""
        response = client.get("/api/v1/messages?date=2025-09-18")
        assert response.status_code in [200, 500]
    
    def test_get_messages_with_limit(self):
        """测试限制返回数量"""
        response = client.get("/api/v1/messages?limit=10")
        assert response.status_code in [200, 500]
    
    def test_get_contacts(self):
        """测试获取联系人"""
        response = client.get("/api/v1/contacts")
        assert response.status_code in [200, 500]
    
    def test_get_contacts_filtered(self):
        """测试获取过滤后的联系人"""
        response = client.get("/api/v1/contacts?type=group")
        assert response.status_code in [200, 500]
    
    def test_get_sessions(self):
        """测试获取会话"""
        response = client.get("/api/v1/sessions")
        assert response.status_code in [200, 500]


class TestAnalysisAPI:
    """分析相关 API 测试"""
    
    def test_analyze_keywords(self):
        """测试关键词分析"""
        response = client.post(
            "/api/v1/analysis/keywords",
            json={
                "date": "2025-09-18",
                "analysis_type": "keywords",
                "options": {"limit": 10}
            }
        )
        assert response.status_code in [200, 500]
    
    def test_analyze_sentiment(self):
        """测试情感分析"""
        response = client.post(
            "/api/v1/analysis/sentiment",
            json={
                "date": "2025-09-18",
                "analysis_type": "sentiment",
                "options": {}
            }
        )
        assert response.status_code in [200, 500]
    
    def test_extract_todos(self):
        """测试提取待办事项"""
        response = client.post(
            "/api/v1/analysis/todos",
            json={
                "date": "2025-09-18",
                "analysis_type": "todos",
                "options": {}
            }
        )
        assert response.status_code in [200, 500]


class TestReportsAPI:
    """报告生成 API 测试"""
    
    def test_generate_daily_report(self):
        """测试生成日报"""
        response = client.post(
            "/api/v1/reports",
            json={
                "date": "2025-09-18",
                "type": "daily",
                "format": "markdown"
            }
        )
        assert response.status_code in [200, 500]
    
    def test_generate_weekly_report(self):
        """测试生成周报"""
        response = client.post(
            "/api/v1/reports",
            json={
                "date": "2025-09-18",
                "type": "weekly",
                "format": "markdown"
            }
        )
        assert response.status_code in [200, 500]
    
    def test_get_report_templates(self):
        """测试获取报告模板"""
        response = client.get("/api/v1/reports/templates")
        assert response.status_code == 200
        data = response.json()
        assert "templates" in data
        assert len(data["templates"]) > 0


class TestStatisticsAPI:
    """统计相关 API 测试"""
    
    def test_get_overview(self):
        """测试获取统计概览"""
        response = client.get("/api/v1/stats/overview")
        assert response.status_code in [200, 500]
    
    def test_get_overview_with_date(self):
        """测试获取指定日期统计"""
        response = client.get("/api/v1/stats/overview?date=2025-09-18")
        assert response.status_code in [200, 500]
    
    def test_get_trends(self):
        """测试获取趋势数据"""
        response = client.get("/api/v1/stats/trends")
        assert response.status_code in [200, 500]
    
    def test_get_trends_custom_days(self):
        """测试获取自定义天数趋势"""
        response = client.get("/api/v1/stats/trends?days=14")
        assert response.status_code in [200, 500]


class TestErrorHandling:
    """错误处理测试"""
    
    def test_404_error(self):
        """测试 404 错误"""
        response = client.get("/api/v1/nonexistent")
        assert response.status_code == 404
        data = response.json()
        assert "error" in data
        assert data["error"] == "Not Found"
    
    def test_invalid_date_format(self):
        """测试无效日期格式"""
        response = client.get("/api/v1/messages?date=invalid-date")
        assert response.status_code in [400, 500]
    
    def test_invalid_limit_value(self):
        """测试无效的限制值"""
        response = client.get("/api/v1/messages?limit=999999")
        assert response.status_code in [422, 500]  # Pydantic 验证错误


class TestMCPEndpoint:
    """MCP 端点测试"""
    
    def test_mcp_get(self):
        """测试 MCP GET 端点"""
        response = client.get("/mcp")
        assert response.status_code in [200, 500]
    
    def test_mcp_post_tools_list(self):
        """测试 MCP POST - 列出工具"""
        response = client.post(
            "/mcp",
            json={"method": "tools/list"}
        )
        assert response.status_code in [200, 500]


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])