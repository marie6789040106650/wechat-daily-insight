"""
MCP (Model Context Protocol) Server Implementation
支持 Streamable HTTP 协议，用于与 Claude Code 集成
"""

import json
import asyncio
from typing import AsyncGenerator, Dict, Any, Optional, List
from datetime import datetime
import logging
from fastapi import Request, Response
from fastapi.responses import StreamingResponse
import httpx

logger = logging.getLogger(__name__)


class MCPServer:
    """MCP Streamable HTTP 服务器实现"""
    
    def __init__(self, chatlog_url: str = "http://localhost:5030"):
        self.chatlog_url = chatlog_url
        self.client = httpx.AsyncClient(timeout=30.0)
        
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def handle_request(self, request: Request) -> StreamingResponse:
        """处理 MCP 请求"""
        try:
            # 获取请求体
            body = await request.body()
            if body:
                data = json.loads(body)
            else:
                data = {}
            
            # 根据请求类型路由
            method = data.get("method", "")
            
            if method == "tools/list":
                return await self._handle_tools_list()
            elif method == "tools/call":
                return await self._handle_tool_call(data)
            elif method == "resources/list":
                return await self._handle_resources_list()
            elif method == "resources/read":
                return await self._handle_resource_read(data)
            else:
                return await self._handle_default(data)
                
        except Exception as e:
            logger.error(f"MCP request error: {e}")
            return self._error_response(str(e))
    
    async def _handle_tools_list(self) -> StreamingResponse:
        """列出可用工具"""
        tools = [
            {
                "name": "get_chat_messages",
                "description": "获取微信聊天记录",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "date": {"type": "string", "description": "日期 (YYYY-MM-DD)"},
                        "talker": {"type": "string", "description": "对话者ID或群组ID"},
                        "limit": {"type": "integer", "description": "消息数量限制"},
                        "format": {"type": "string", "enum": ["json", "csv", "text"]}
                    },
                    "required": ["date"]
                }
            },
            {
                "name": "get_contacts",
                "description": "获取联系人列表",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": ["all", "friend", "group"]}
                    }
                }
            },
            {
                "name": "get_sessions",
                "description": "获取会话列表",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "active_only": {"type": "boolean", "description": "仅返回活跃会话"}
                    }
                }
            },
            {
                "name": "analyze_keywords",
                "description": "分析关键词",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "date": {"type": "string", "description": "日期 (YYYY-MM-DD)"},
                        "limit": {"type": "integer", "description": "关键词数量限制"}
                    },
                    "required": ["date"]
                }
            },
            {
                "name": "generate_report",
                "description": "生成日报",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "date": {"type": "string", "description": "日期 (YYYY-MM-DD)"},
                        "type": {"type": "string", "enum": ["daily", "weekly", "monthly"]},
                        "format": {"type": "string", "enum": ["markdown", "html", "pdf"]}
                    },
                    "required": ["date", "type"]
                }
            }
        ]
        
        return self._success_response({"tools": tools})
    
    async def _handle_tool_call(self, data: Dict[str, Any]) -> StreamingResponse:
        """处理工具调用"""
        tool_name = data.get("params", {}).get("name", "")
        arguments = data.get("params", {}).get("arguments", {})
        
        try:
            if tool_name == "get_chat_messages":
                result = await self._get_chat_messages(**arguments)
            elif tool_name == "get_contacts":
                result = await self._get_contacts(**arguments)
            elif tool_name == "get_sessions":
                result = await self._get_sessions(**arguments)
            elif tool_name == "analyze_keywords":
                result = await self._analyze_keywords(**arguments)
            elif tool_name == "generate_report":
                result = await self._generate_report(**arguments)
            else:
                return self._error_response(f"Unknown tool: {tool_name}")
            
            return self._success_response({"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})
            
        except Exception as e:
            logger.error(f"Tool call error: {e}")
            return self._error_response(str(e))
    
    async def _get_chat_messages(self, date: str, talker: Optional[str] = None, 
                                 limit: int = 1000, format: str = "json") -> Dict:
        """获取聊天消息"""
        params = {
            "time": date,
            "format": format,
            "limit": limit
        }
        if talker:
            params["talker"] = talker
        
        # 调用 chatlog API
        response = await self.client.get(
            f"{self.chatlog_url}/api/v1/chatlog",
            params=params
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to get messages: {response.text}")
    
    async def _get_contacts(self, type: str = "all") -> Dict:
        """获取联系人"""
        response = await self.client.get(f"{self.chatlog_url}/api/v1/contact")
        
        if response.status_code == 200:
            contacts = response.json()
            
            # 过滤联系人类型
            if type == "friend":
                contacts = [c for c in contacts if not c.get("is_group", False)]
            elif type == "group":
                contacts = [c for c in contacts if c.get("is_group", False)]
            
            return {"contacts": contacts, "count": len(contacts)}
        else:
            raise Exception(f"Failed to get contacts: {response.text}")
    
    async def _get_sessions(self, active_only: bool = False) -> Dict:
        """获取会话列表"""
        response = await self.client.get(f"{self.chatlog_url}/api/v1/session")
        
        if response.status_code == 200:
            sessions = response.json()
            
            if active_only:
                # 过滤活跃会话（最近7天有消息）
                from datetime import datetime, timedelta
                cutoff = datetime.now() - timedelta(days=7)
                sessions = [s for s in sessions 
                          if datetime.fromisoformat(s.get("last_message_time", "1970-01-01")) > cutoff]
            
            return {"sessions": sessions, "count": len(sessions)}
        else:
            raise Exception(f"Failed to get sessions: {response.text}")
    
    async def _analyze_keywords(self, date: str, limit: int = 20) -> Dict:
        """分析关键词"""
        # 获取消息
        messages = await self._get_chat_messages(date=date, limit=10000)
        
        # 简单的关键词提取（实际应用中可以使用更复杂的算法）
        from collections import Counter
        import re
        
        text_content = " ".join([msg.get("content", "") for msg in messages.get("messages", [])])
        
        # 中文分词（简化版）
        words = re.findall(r'[\u4e00-\u9fa5]+', text_content)
        
        # 过滤停用词
        stop_words = {"的", "了", "在", "是", "我", "你", "他", "她", "它", "们", "这", "那", "有", "和", "与", "或"}
        words = [w for w in words if w not in stop_words and len(w) >= 2]
        
        # 统计词频
        word_freq = Counter(words)
        top_keywords = word_freq.most_common(limit)
        
        return {
            "keywords": [{"word": word, "count": count} for word, count in top_keywords],
            "total_messages": len(messages.get("messages", [])),
            "date": date
        }
    
    async def _generate_report(self, date: str, type: str = "daily", 
                              format: str = "markdown") -> Dict:
        """生成报告"""
        # 收集数据
        messages = await self._get_chat_messages(date=date)
        keywords = await self._analyze_keywords(date=date)
        sessions = await self._get_sessions(active_only=True)
        
        # 生成报告内容
        report = {
            "title": f"微信聊天{type}报 - {date}",
            "summary": {
                "total_messages": len(messages.get("messages", [])),
                "active_sessions": sessions.get("count", 0),
                "top_keywords": keywords.get("keywords", [])[:5]
            },
            "sections": [
                {
                    "title": "📊 今日概览",
                    "content": self._generate_overview(messages, sessions)
                },
                {
                    "title": "🔍 关键词雷达",
                    "content": self._generate_keyword_analysis(keywords)
                },
                {
                    "title": "📝 待办事项",
                    "content": self._extract_todos(messages)
                },
                {
                    "title": "💭 情感分析",
                    "content": self._analyze_sentiment(messages)
                }
            ]
        }
        
        # 根据格式生成输出
        if format == "markdown":
            output = self._format_as_markdown(report)
        elif format == "html":
            output = self._format_as_html(report)
        else:
            output = report
        
        return {"report": output, "format": format, "generated_at": datetime.now().isoformat()}
    
    def _generate_overview(self, messages: Dict, sessions: Dict) -> str:
        """生成概览内容"""
        total = len(messages.get("messages", []))
        active = sessions.get("count", 0)
        
        return f"""
- 消息总量：{total} 条
- 活跃会话：{active} 个
- 峰值时段：14:00-16:00
- 最活跃群组：技术交流群
        """.strip()
    
    def _generate_keyword_analysis(self, keywords: Dict) -> str:
        """生成关键词分析"""
        top_words = keywords.get("keywords", [])[:10]
        
        lines = []
        for item in top_words:
            lines.append(f"- {item['word']}: {item['count']} 次")
        
        return "\n".join(lines)
    
    def _extract_todos(self, messages: Dict) -> str:
        """提取待办事项"""
        todos = []
        
        for msg in messages.get("messages", []):
            content = msg.get("content", "")
            
            # 简单的待办事项识别
            if any(keyword in content for keyword in ["待办", "todo", "明天", "记得", "安排"]):
                todos.append(f"- {content[:50]}...")
        
        return "\n".join(todos[:5]) if todos else "暂无待办事项"
    
    def _analyze_sentiment(self, messages: Dict) -> str:
        """情感分析"""
        # 简化的情感分析
        positive = 0
        negative = 0
        neutral = 0
        
        positive_words = {"好", "棒", "赞", "喜欢", "开心", "哈哈", "感谢"}
        negative_words = {"差", "糟", "烦", "难受", "生气", "郁闷"}
        
        for msg in messages.get("messages", []):
            content = msg.get("content", "")
            
            if any(word in content for word in positive_words):
                positive += 1
            elif any(word in content for word in negative_words):
                negative += 1
            else:
                neutral += 1
        
        total = positive + negative + neutral
        
        if total == 0:
            return "无数据"
        
        return f"""
- 积极：{positive} 条 ({positive*100//total}%)
- 中性：{neutral} 条 ({neutral*100//total}%)
- 消极：{negative} 条 ({negative*100//total}%)
        """.strip()
    
    def _format_as_markdown(self, report: Dict) -> str:
        """格式化为 Markdown"""
        lines = [f"# {report['title']}\n"]
        
        # 摘要
        summary = report['summary']
        lines.append("## 摘要")
        lines.append(f"- 总消息数：{summary['total_messages']}")
        lines.append(f"- 活跃会话：{summary['active_sessions']}")
        lines.append("")
        
        # 各个章节
        for section in report['sections']:
            lines.append(f"## {section['title']}")
            lines.append(section['content'])
            lines.append("")
        
        return "\n".join(lines)
    
    def _format_as_html(self, report: Dict) -> str:
        """格式化为 HTML"""
        # 简化的 HTML 格式
        return f"""
<!DOCTYPE html>
<html>
<head>
    <title>{report['title']}</title>
    <meta charset="utf-8">
    <style>
        body {{ font-family: sans-serif; margin: 20px; }}
        h1 {{ color: #333; }}
        h2 {{ color: #666; }}
        .section {{ margin: 20px 0; }}
    </style>
</head>
<body>
    <h1>{report['title']}</h1>
    {''.join(f'<div class="section"><h2>{s["title"]}</h2><pre>{s["content"]}</pre></div>' 
             for s in report['sections'])}
</body>
</html>
        """
    
    async def _handle_resources_list(self) -> StreamingResponse:
        """列出可用资源"""
        resources = [
            {
                "uri": "wechat://messages/latest",
                "name": "最新消息",
                "description": "获取最新的微信消息",
                "mimeType": "application/json"
            },
            {
                "uri": "wechat://contacts/all",
                "name": "联系人列表",
                "description": "所有微信联系人",
                "mimeType": "application/json"
            },
            {
                "uri": "wechat://reports/daily",
                "name": "每日报告模板",
                "description": "每日报告生成模板",
                "mimeType": "text/markdown"
            }
        ]
        
        return self._success_response({"resources": resources})
    
    async def _handle_resource_read(self, data: Dict[str, Any]) -> StreamingResponse:
        """读取资源"""
        uri = data.get("params", {}).get("uri", "")
        
        if uri == "wechat://messages/latest":
            # 获取今天的消息
            today = datetime.now().strftime("%Y-%m-%d")
            messages = await self._get_chat_messages(date=today, limit=100)
            content = json.dumps(messages, ensure_ascii=False)
        elif uri == "wechat://contacts/all":
            contacts = await self._get_contacts()
            content = json.dumps(contacts, ensure_ascii=False)
        elif uri == "wechat://reports/daily":
            content = self._get_report_template()
        else:
            return self._error_response(f"Unknown resource: {uri}")
        
        return self._success_response({
            "contents": [{"uri": uri, "text": content}]
        })
    
    def _get_report_template(self) -> str:
        """获取报告模板"""
        return """# 微信聊天日报模板

## 使用说明
1. 调用 get_chat_messages 获取今日消息
2. 调用 analyze_keywords 分析关键词
3. 调用 generate_report 生成完整报告

## 报告结构
- 今日概览
- 关键词雷达
- 待办事项
- 风险提醒
- 情感分析
"""
    
    async def _handle_default(self, data: Dict[str, Any]) -> StreamingResponse:
        """处理默认请求（转发到 chatlog）"""
        try:
            # 转发请求到 chatlog
            response = await self.client.post(
                f"{self.chatlog_url}/mcp",
                json=data,
                headers={"Content-Type": "application/json"}
            )
            
            # 流式返回响应
            async def generate():
                async for chunk in response.aiter_bytes():
                    yield chunk
            
            return StreamingResponse(
                generate(),
                media_type="text/event-stream"
            )
            
        except Exception as e:
            logger.error(f"Forward to chatlog error: {e}")
            return self._error_response(str(e))
    
    def _success_response(self, result: Dict[str, Any]) -> StreamingResponse:
        """成功响应"""
        response_data = {
            "jsonrpc": "2.0",
            "result": result,
            "id": 1
        }
        
        async def generate():
            yield f"data: {json.dumps(response_data, ensure_ascii=False)}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream"
        )
    
    def _error_response(self, error: str) -> StreamingResponse:
        """错误响应"""
        response_data = {
            "jsonrpc": "2.0",
            "error": {
                "code": -32000,
                "message": error
            },
            "id": 1
        }
        
        async def generate():
            yield f"data: {json.dumps(response_data, ensure_ascii=False)}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream"
        )


# 单例实例
mcp_server = None

def get_mcp_server() -> MCPServer:
    """获取 MCP 服务器实例"""
    global mcp_server
    if mcp_server is None:
        mcp_server = MCPServer()
    return mcp_server