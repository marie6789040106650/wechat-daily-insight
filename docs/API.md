# API 文档

## 基础信息

- **基础URL**: `http://localhost:8000`
- **API版本**: v1
- **认证方式**: 暂无（可选配置JWT）

## 端点列表

### 通用端点

#### 健康检查
```http
GET /health
```

**响应示例**：
```json
{
  "status": "healthy",
  "timestamp": "2025-09-18T10:00:00Z",
  "services": {
    "chatlog": "healthy",
    "redis": "healthy"
  },
  "version": "1.0.0"
}
```

### MCP 协议端点

#### MCP Streamable HTTP
```http
GET /mcp
POST /mcp
```

用于与 Claude Code 集成的 MCP 协议端点。

### 消息相关 API

#### 获取聊天消息
```http
GET /api/v1/messages
```

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| date | string | 否 | 日期 (YYYY-MM-DD) |
| start_date | string | 否 | 开始日期 |
| end_date | string | 否 | 结束日期 |
| talker | string | 否 | 对话者ID |
| group | string | 否 | 群组ID |
| limit | integer | 否 | 返回数量限制 (1-10000) |
| offset | integer | 否 | 偏移量 |
| format | string | 否 | 输出格式 (json/csv/text) |

**响应示例**：
```json
{
  "messages": [
    {
      "id": "msg_123",
      "time": "2025-09-18T10:00:00Z",
      "talker": "wxid_xxx",
      "content": "消息内容",
      "type": "text"
    }
  ],
  "count": 100
}
```

#### 获取联系人
```http
GET /api/v1/contacts
```

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| type | string | 否 | 类型 (all/friend/group) |

#### 获取会话列表
```http
GET /api/v1/sessions
```

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| active_only | boolean | 否 | 仅返回活跃会话 |

### 分析相关 API

#### 关键词分析
```http
POST /api/v1/analysis/keywords
```

**请求体**：
```json
{
  "date": "2025-09-18",
  "analysis_type": "keywords",
  "options": {
    "limit": 20,
    "min_length": 2
  }
}
```

#### 情感分析
```http
POST /api/v1/analysis/sentiment
```

**请求体**：
```json
{
  "date": "2025-09-18",
  "analysis_type": "sentiment",
  "options": {}
}
```

#### 提取待办事项
```http
POST /api/v1/analysis/todos
```

### 报告生成 API

#### 生成报告
```http
POST /api/v1/reports
```

**请求体**：
```json
{
  "date": "2025-09-18",
  "type": "daily",
  "format": "markdown",
  "include_charts": true,
  "custom_template": null
}
```

**参数说明**：
- `type`: 报告类型 (daily/weekly/monthly)
- `format`: 输出格式 (markdown/html/pdf/excel)

#### 获取报告模板
```http
GET /api/v1/reports/templates
```

### 统计相关 API

#### 获取统计概览
```http
GET /api/v1/stats/overview
```

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| date | string | 否 | 日期 (默认今天) |

#### 获取趋势数据
```http
GET /api/v1/stats/trends
```

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| days | integer | 否 | 天数范围 (1-30，默认7) |

## 错误响应

所有 API 错误响应格式：
```json
{
  "error": "Error Type",
  "message": "详细错误信息",
  "path": "/api/v1/endpoint"
}
```

常见错误码：
- `400` - 请求参数错误
- `404` - 资源不存在
- `500` - 服务器内部错误
- `503` - 服务不可用

## 使用示例

### Python
```python
import requests

# 获取今日消息
response = requests.get(
    "http://localhost:8000/api/v1/messages",
    params={"date": "2025-09-18", "limit": 100}
)
messages = response.json()

# 生成日报
response = requests.post(
    "http://localhost:8000/api/v1/reports",
    json={
        "date": "2025-09-18",
        "type": "daily",
        "format": "markdown"
    }
)
report = response.json()
```

### cURL
```bash
# 获取联系人
curl http://localhost:8000/api/v1/contacts?type=group

# 生成报告
curl -X POST http://localhost:8000/api/v1/reports \
  -H "Content-Type: application/json" \
  -d '{"date": "2025-09-18", "type": "daily"}'
```

### JavaScript
```javascript
// 获取消息
fetch('http://localhost:8000/api/v1/messages?date=2025-09-18')
  .then(response => response.json())
  .then(data => console.log(data));

// 关键词分析
fetch('http://localhost:8000/api/v1/analysis/keywords', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    date: '2025-09-18',
    analysis_type: 'keywords'
  })
})
.then(response => response.json())
.then(data => console.log(data));
```