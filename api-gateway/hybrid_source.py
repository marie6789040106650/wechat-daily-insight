"""
混合数据源管理器
智能选择和切换 chatlog 和 PyWxDump 数据源
"""

import logging
from typing import Dict, Any, List, Optional, Union, Tuple
from datetime import datetime, timedelta
import httpx
import asyncio
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class DataSource(ABC):
    """数据源抽象基类"""
    
    @abstractmethod
    async def is_available(self) -> bool:
        """检查数据源是否可用"""
        pass
    
    @abstractmethod
    async def get_messages(self, **kwargs) -> Dict:
        """获取消息"""
        pass
    
    @abstractmethod
    async def get_contacts(self, **kwargs) -> Dict:
        """获取联系人"""
        pass
    
    @abstractmethod
    async def get_sessions(self, **kwargs) -> Dict:
        """获取会话"""
        pass


class ChatlogSource(DataSource):
    """Chatlog 数据源"""
    
    def __init__(self, base_url: str = "http://localhost:5030"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)
        self._available = None
        self._last_check = None
        
    async def is_available(self) -> bool:
        """检查 chatlog 服务是否可用"""
        # 缓存可用性检查结果（5分钟）
        if self._last_check and (datetime.now() - self._last_check).seconds < 300:
            return self._available
        
        try:
            response = await self.client.get(f"{self.base_url}/health", timeout=5)
            self._available = response.status_code == 200
        except:
            self._available = False
        
        self._last_check = datetime.now()
        return self._available
    
    async def get_messages(self, date: Union[str, Tuple[str, str]], 
                          talker: Optional[str] = None,
                          limit: int = 1000, 
                          offset: int = 0,
                          format: str = "json") -> Dict:
        """从 chatlog 获取消息"""
        params = {
            "format": format,
            "limit": limit
        }
        
        # 处理日期参数
        if isinstance(date, tuple):
            params["time"] = f"{date[0]}~{date[1]}"
        else:
            params["time"] = date
            
        if talker:
            params["talker"] = talker
            
        response = await self.client.get(
            f"{self.base_url}/api/v1/chatlog",
            params=params
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to get messages from chatlog: {response.text}")
    
    async def get_contacts(self, type: str = "all") -> Dict:
        """从 chatlog 获取联系人"""
        response = await self.client.get(f"{self.base_url}/api/v1/contact")
        
        if response.status_code == 200:
            contacts = response.json()
            
            # 过滤类型
            if type == "friend":
                contacts = [c for c in contacts if not c.get("is_group", False)]
            elif type == "group":
                contacts = [c for c in contacts if c.get("is_group", False)]
                
            return {"contacts": contacts, "count": len(contacts)}
        else:
            raise Exception(f"Failed to get contacts from chatlog: {response.text}")
    
    async def get_sessions(self, active_only: bool = False) -> Dict:
        """从 chatlog 获取会话"""
        response = await self.client.get(f"{self.base_url}/api/v1/session")
        
        if response.status_code == 200:
            sessions = response.json()
            
            if active_only:
                # 过滤活跃会话
                cutoff = datetime.now() - timedelta(days=7)
                sessions = [s for s in sessions 
                          if datetime.fromisoformat(s.get("last_message_time", "1970-01-01")) > cutoff]
            
            return {"sessions": sessions, "count": len(sessions)}
        else:
            raise Exception(f"Failed to get sessions from chatlog: {response.text}")


class PyWxDumpSource(DataSource):
    """PyWxDump 数据源（备用）"""
    
    def __init__(self):
        self._available = False
        
    async def is_available(self) -> bool:
        """检查 PyWxDump 是否可用"""
        try:
            # 尝试导入 PyWxDump
            import sys
            import os
            
            # 添加 wechat-insight-engine 到路径
            wechat_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "wechat-insight-engine", "backend"
            )
            
            if wechat_path not in sys.path:
                sys.path.append(wechat_path)
            
            from wxdump_wrapper import WxDumpCore
            self.core = WxDumpCore(use_mock=True)  # 使用 mock 模式
            self._available = True
            
        except ImportError:
            logger.warning("PyWxDump not available")
            self._available = False
            
        return self._available
    
    async def get_messages(self, **kwargs) -> Dict:
        """从 PyWxDump 获取消息"""
        if not self._available:
            raise Exception("PyWxDump is not available")
            
        # 调用 PyWxDump 获取消息
        messages = await asyncio.to_thread(
            self.core.get_messages,
            limit=kwargs.get("limit", 1000)
        )
        
        return {"messages": messages, "count": len(messages)}
    
    async def get_contacts(self, **kwargs) -> Dict:
        """从 PyWxDump 获取联系人"""
        if not self._available:
            raise Exception("PyWxDump is not available")
            
        contacts = await asyncio.to_thread(self.core.get_contacts)
        
        # 过滤类型
        type_filter = kwargs.get("type", "all")
        if type_filter == "friend":
            contacts = [c for c in contacts if not c.get("is_group", False)]
        elif type_filter == "group":
            contacts = [c for c in contacts if c.get("is_group", False)]
            
        return {"contacts": contacts, "count": len(contacts)}
    
    async def get_sessions(self, **kwargs) -> Dict:
        """从 PyWxDump 获取会话"""
        if not self._available:
            raise Exception("PyWxDump is not available")
            
        sessions = await asyncio.to_thread(self.core.get_sessions)
        
        if kwargs.get("active_only"):
            # 过滤活跃会话
            cutoff = datetime.now() - timedelta(days=7)
            sessions = [s for s in sessions 
                      if datetime.fromisoformat(s.get("last_message_time", "1970-01-01")) > cutoff]
        
        return {"sessions": sessions, "count": len(sessions)}


class HybridDataSource:
    """混合数据源管理器"""
    
    def __init__(self):
        self.chatlog = ChatlogSource()
        self.pywxdump = PyWxDumpSource()
        self.cache = {}
        self.cache_ttl = 300  # 5分钟缓存
        
    async def _get_cache_key(self, method: str, **kwargs) -> str:
        """生成缓存键"""
        import hashlib
        import json
        
        key_data = {"method": method, **kwargs}
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    async def _get_from_cache(self, key: str) -> Optional[Dict]:
        """从缓存获取数据"""
        if key in self.cache:
            entry = self.cache[key]
            if (datetime.now() - entry["time"]).seconds < self.cache_ttl:
                logger.debug(f"Cache hit for key: {key}")
                return entry["data"]
            else:
                # 缓存过期，删除
                del self.cache[key]
        return None
    
    async def _set_cache(self, key: str, data: Dict):
        """设置缓存"""
        self.cache[key] = {
            "time": datetime.now(),
            "data": data
        }
        
        # 限制缓存大小
        if len(self.cache) > 100:
            # 删除最旧的缓存
            oldest_key = min(self.cache.keys(), 
                           key=lambda k: self.cache[k]["time"])
            del self.cache[oldest_key]
    
    async def _select_source(self) -> DataSource:
        """智能选择数据源"""
        # 优先使用 chatlog（性能更好）
        if await self.chatlog.is_available():
            logger.debug("Using chatlog as data source")
            return self.chatlog
        
        # 降级到 PyWxDump
        if await self.pywxdump.is_available():
            logger.warning("Falling back to PyWxDump")
            return self.pywxdump
        
        raise Exception("No available data source")
    
    async def get_messages(self, **kwargs) -> Dict:
        """获取消息（带缓存）"""
        # 检查缓存
        cache_key = await self._get_cache_key("get_messages", **kwargs)
        cached_data = await self._get_from_cache(cache_key)
        if cached_data:
            return cached_data
        
        # 选择数据源并获取数据
        source = await self._select_source()
        data = await source.get_messages(**kwargs)
        
        # 设置缓存
        await self._set_cache(cache_key, data)
        
        return data
    
    async def get_contacts(self, **kwargs) -> Dict:
        """获取联系人（带缓存）"""
        cache_key = await self._get_cache_key("get_contacts", **kwargs)
        cached_data = await self._get_from_cache(cache_key)
        if cached_data:
            return cached_data
        
        source = await self._select_source()
        data = await source.get_contacts(**kwargs)
        
        await self._set_cache(cache_key, data)
        
        return data
    
    async def get_sessions(self, **kwargs) -> Dict:
        """获取会话（带缓存）"""
        cache_key = await self._get_cache_key("get_sessions", **kwargs)
        cached_data = await self._get_from_cache(cache_key)
        if cached_data:
            return cached_data
        
        source = await self._select_source()
        data = await source.get_sessions(**kwargs)
        
        await self._set_cache(cache_key, data)
        
        return data
    
    async def analyze_keywords(self, date: str, limit: int = 20) -> Dict:
        """关键词分析"""
        # 获取消息
        messages = await self.get_messages(date=date, limit=10000)
        
        # 简单的关键词提取
        from collections import Counter
        import re
        
        text_content = " ".join([
            msg.get("content", "") 
            for msg in messages.get("messages", [])
        ])
        
        # 中文分词（简化版）
        words = re.findall(r'[\u4e00-\u9fa5]+', text_content)
        
        # 过滤停用词
        stop_words = {"的", "了", "在", "是", "我", "你", "他", "她", "它", 
                     "们", "这", "那", "有", "和", "与", "或"}
        words = [w for w in words if w not in stop_words and len(w) >= 2]
        
        # 统计词频
        word_freq = Counter(words)
        top_keywords = word_freq.most_common(limit)
        
        return {
            "keywords": [{"word": word, "count": count} 
                        for word, count in top_keywords],
            "total_messages": len(messages.get("messages", [])),
            "date": date
        }
    
    async def analyze_sentiment(self, date: str) -> Dict:
        """情感分析"""
        messages = await self.get_messages(date=date, limit=10000)
        
        # 简化的情感分析
        positive_words = {"好", "棒", "赞", "喜欢", "开心", "哈哈", "感谢", "不错", "优秀"}
        negative_words = {"差", "糟", "烦", "难受", "生气", "郁闷", "失望", "糟糕"}
        
        positive = 0
        negative = 0
        neutral = 0
        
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
            return {"error": "No messages to analyze"}
        
        return {
            "sentiment": {
                "positive": positive,
                "negative": negative,
                "neutral": neutral,
                "positive_ratio": positive / total,
                "negative_ratio": negative / total,
                "neutral_ratio": neutral / total
            },
            "date": date,
            "total_messages": total
        }
    
    async def extract_todos(self, date: str) -> Dict:
        """提取待办事项"""
        messages = await self.get_messages(date=date, limit=10000)
        
        todos = []
        todo_keywords = ["待办", "todo", "TODO", "明天", "记得", 
                        "提醒", "安排", "截止", "deadline"]
        
        for msg in messages.get("messages", []):
            content = msg.get("content", "")
            
            if any(keyword in content for keyword in todo_keywords):
                todos.append({
                    "content": content[:100],  # 截取前100字符
                    "sender": msg.get("sender", "Unknown"),
                    "time": msg.get("time", ""),
                    "priority": self._estimate_priority(content)
                })
        
        # 按优先级排序
        todos.sort(key=lambda x: x["priority"], reverse=True)
        
        return {
            "todos": todos[:20],  # 最多返回20个
            "count": len(todos),
            "date": date
        }
    
    def _estimate_priority(self, content: str) -> int:
        """估计待办事项优先级"""
        high_priority_words = ["紧急", "重要", "立即", "马上", "今天"]
        medium_priority_words = ["明天", "尽快", "本周"]
        
        if any(word in content for word in high_priority_words):
            return 3
        elif any(word in content for word in medium_priority_words):
            return 2
        else:
            return 1
    
    async def generate_report(self, date: str, report_type: str = "daily",
                             output_format: str = "markdown", **kwargs) -> Dict:
        """生成报告"""
        # 收集所有需要的数据
        messages = await self.get_messages(date=date)
        keywords = await self.analyze_keywords(date=date)
        sentiment = await self.analyze_sentiment(date=date)
        todos = await self.extract_todos(date=date)
        sessions = await self.get_sessions(active_only=True)
        
        # 构建报告数据
        report_data = {
            "title": f"微信聊天{report_type}报 - {date}",
            "date": date,
            "type": report_type,
            "statistics": {
                "total_messages": len(messages.get("messages", [])),
                "active_sessions": sessions.get("count", 0),
                "todos_count": todos.get("count", 0)
            },
            "keywords": keywords.get("keywords", [])[:10],
            "sentiment": sentiment.get("sentiment", {}),
            "todos": todos.get("todos", [])[:10]
        }
        
        # 根据格式生成输出
        if output_format == "markdown":
            content = self._format_markdown_report(report_data)
        elif output_format == "html":
            content = self._format_html_report(report_data)
        else:
            content = report_data
        
        return {
            "report": content,
            "format": output_format,
            "generated_at": datetime.now().isoformat()
        }
    
    def _format_markdown_report(self, data: Dict) -> str:
        """格式化为 Markdown 报告"""
        lines = [
            f"# {data['title']}",
            "",
            "## 📊 统计概览",
            f"- 消息总量：{data['statistics']['total_messages']} 条",
            f"- 活跃会话：{data['statistics']['active_sessions']} 个",
            f"- 待办事项：{data['statistics']['todos_count']} 个",
            "",
            "## 🔍 关键词 TOP 10",
        ]
        
        for i, kw in enumerate(data['keywords'], 1):
            lines.append(f"{i}. {kw['word']} ({kw['count']}次)")
        
        lines.extend([
            "",
            "## 💭 情感分析",
            f"- 积极：{data['sentiment'].get('positive', 0)} 条",
            f"- 中性：{data['sentiment'].get('neutral', 0)} 条",
            f"- 消极：{data['sentiment'].get('negative', 0)} 条",
            "",
            "## 📝 待办事项",
        ])
        
        for todo in data['todos'][:5]:
            lines.append(f"- [ ] {todo['content']}")
        
        lines.extend([
            "",
            "---",
            f"*生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*"
        ])
        
        return "\n".join(lines)
    
    def _format_html_report(self, data: Dict) -> str:
        """格式化为 HTML 报告"""
        # 简化的 HTML 模板
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{data['title']}</title>
    <style>
        body {{ font-family: sans-serif; margin: 40px; }}
        h1 {{ color: #333; }}
        h2 {{ color: #666; margin-top: 30px; }}
        .stat {{ display: inline-block; margin: 10px 20px; }}
        .keyword {{ display: inline-block; margin: 5px; padding: 5px 10px; 
                    background: #f0f0f0; border-radius: 15px; }}
    </style>
</head>
<body>
    <h1>{data['title']}</h1>
    
    <h2>📊 统计概览</h2>
    <div>
        <span class="stat">消息总量：{data['statistics']['total_messages']}</span>
        <span class="stat">活跃会话：{data['statistics']['active_sessions']}</span>
        <span class="stat">待办事项：{data['statistics']['todos_count']}</span>
    </div>
    
    <h2>🔍 关键词</h2>
    <div>
        {''.join(f'<span class="keyword">{kw["word"]} ({kw["count"]})</span>' 
                for kw in data['keywords'])}
    </div>
    
    <h2>💭 情感分析</h2>
    <ul>
        <li>积极：{data['sentiment'].get('positive', 0)} 条</li>
        <li>中性：{data['sentiment'].get('neutral', 0)} 条</li>
        <li>消极：{data['sentiment'].get('negative', 0)} 条</li>
    </ul>
    
    <hr>
    <p><small>生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</small></p>
</body>
</html>
        """
        
        return html
    
    async def get_statistics(self, date: str) -> Dict:
        """获取统计数据"""
        messages = await self.get_messages(date=date)
        sessions = await self.get_sessions(active_only=True)
        
        # 计算统计数据
        total_messages = len(messages.get("messages", []))
        
        # 消息时间分布
        hour_distribution = {}
        for msg in messages.get("messages", []):
            try:
                msg_time = datetime.fromisoformat(msg.get("time", ""))
                hour = msg_time.hour
                hour_distribution[hour] = hour_distribution.get(hour, 0) + 1
            except:
                pass
        
        # 找出峰值时段
        if hour_distribution:
            peak_hour = max(hour_distribution.keys(), key=lambda k: hour_distribution[k])
            peak_count = hour_distribution[peak_hour]
        else:
            peak_hour = 0
            peak_count = 0
        
        return {
            "date": date,
            "total_messages": total_messages,
            "active_sessions": sessions.get("count", 0),
            "hour_distribution": hour_distribution,
            "peak_hour": peak_hour,
            "peak_count": peak_count
        }
    
    async def get_trends(self, start_date: str, end_date: str) -> Dict:
        """获取趋势数据"""
        # 计算日期范围
        from datetime import datetime
        
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        
        trends = []
        current = start
        
        while current <= end:
            date_str = current.strftime("%Y-%m-%d")
            
            # 获取当日统计
            stats = await self.get_statistics(date=date_str)
            
            trends.append({
                "date": date_str,
                "messages": stats["total_messages"],
                "sessions": stats["active_sessions"]
            })
            
            current += timedelta(days=1)
        
        return {
            "start_date": start_date,
            "end_date": end_date,
            "trends": trends
        }