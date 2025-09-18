# WeChat Daily Insight 项目上下文文档

## 项目背景

### 问题分析
基于深入研究 chatlog 项目和 wechat-insight-engine 项目，发现了两个项目的互补性：

1. **chatlog (sjzar/chatlog)**:
   - Go语言开发，性能优秀 (Windows 20-30ms, macOS 20s解密速度)
   - 原生支持 MCP Streamable HTTP 协议
   - 轻量化设计，单一二进制文件
   - 实时解密能力 (语音转码、图片解密)
   - 但缺少现代化UI和高级分析功能

2. **wechat-insight-engine**:
   - Vue 3 + Electron 现代化UI
   - FastAPI + Python 后端
   - 93%测试覆盖率
   - 丰富的导出格式和可视化
   - 但缺少MCP支持，性能不如Go实现

### 解决方案
设计混合架构，融合两个项目的优势：
- **快速通道**: chatlog → MCP → Claude Code (毫秒级响应)
- **深度通道**: API Gateway → 高级分析 → 可视化报告
- **智能路由**: 自动选择最优数据源

## 技术架构

### 核心架构图
```
┌──────────────────────────────────────────┐
│           用户使用场景                     │
├────────────┬─────────────────────────────┤
│ 快速日报场景 │      深度分析场景           │
└────────────┴─────────────────────────────┘
       ▼                    ▼
┌──────────────┐    ┌──────────────────┐
│  chatlog     │    │ wechat-insight   │
│  (Go/MCP)    │    │   engine         │
│              │    │ (Python+Vue3)    │
└──────┬───────┘    └────────┬─────────┘
       │                     │
       └──────────┬──────────┘
                  ▼
          ┌──────────────┐
          │ Claude Code  │
          │   (AI处理)   │
          └──────────────┘
```

### 技术栈选择
- **数据层**: chatlog (Go) + PyWxDump (Python)
- **API层**: FastAPI + Python
- **协议层**: MCP Streamable HTTP
- **AI层**: Claude Code
- **部署层**: Docker Compose

## 项目结构

```
wechat-daily-insight/
├── README.md                    # 项目说明
├── LICENSE                      # MIT许可证
├── .gitignore                   # Git忽略文件
│
├── api-gateway/                 # API网关 (Python FastAPI)
│   ├── __init__.py             # 包初始化
│   ├── main.py                 # API主入口 (完整的FastAPI应用)
│   ├── mcp_server.py           # MCP协议实现 (Streamable HTTP)
│   ├── hybrid_source.py        # 混合数据源管理器
│   └── requirements.txt        # Python依赖
│
├── docker/                     # Docker配置
│   ├── docker-compose.yml     # 完整的服务编排
│   ├── Dockerfile.chatlog     # chatlog容器
│   ├── Dockerfile.gateway     # API网关容器
│   └── nginx.conf             # Nginx反向代理配置
│
├── scripts/                    # 实用脚本
│   ├── start.sh               # 一键启动脚本 (完整功能)
│   └── stop.sh                # 停止脚本
│
├── prompts/                    # Claude Code提示词模板
│   ├── daily-report.md        # 日报生成模板
│   ├── weekly-summary.md      # 周报生成模板
│   └── custom-analysis.md     # 自定义分析模板
│
├── config/                     # 配置文件
│   └── default.yaml           # 默认配置 (完整的配置选项)
│
├── docs/                       # 文档
│   ├── API.md                 # API文档 (完整的接口说明)
│   └── PROJECT_CONTEXT.md     # 本文档
│
├── examples/                   # 示例
│   └── example_report.md      # 报告样例
│
└── tests/                     # 测试
    └── test_api.py            # API测试用例
```

## 核心功能实现

### 1. MCP 协议支持
- **文件**: `api-gateway/mcp_server.py`
- **功能**: 
  - Streamable HTTP 协议实现
  - 工具调用 (get_chat_messages, analyze_keywords, generate_report等)
  - 资源访问 (messages, contacts, reports)
  - 流式响应处理

### 2. 混合数据源
- **文件**: `api-gateway/hybrid_source.py`
- **功能**:
  - ChatlogSource: 优先使用chatlog (高性能)
  - PyWxDumpSource: 备用数据源
  - 智能切换和缓存机制
  - 统一的数据接口

### 3. 完整的API服务
- **文件**: `api-gateway/main.py`
- **端点**:
  - `/mcp` - MCP协议端点
  - `/api/v1/messages` - 消息查询
  - `/api/v1/analysis/*` - 各种分析功能
  - `/api/v1/reports` - 报告生成
  - `/api/v1/stats/*` - 统计数据

### 4. Docker化部署
- **文件**: `docker/docker-compose.yml`
- **服务**:
  - chatlog: Go语言高性能解密服务
  - api-gateway: Python FastAPI网关
  - redis: 缓存服务
  - nginx: 反向代理 (可选)

## 使用方式

### 1. 快速启动
```bash
cd wechat-daily-insight
./scripts/start.sh
```

### 2. Claude Code集成
```bash
# 添加MCP服务器
claude mcp add --transport http wechat-daily http://localhost:5030/mcp

# 生成日报
claude code --file prompts/daily-report.md
```

### 3. API调用
```bash
# 获取消息
curl http://localhost:8000/api/v1/messages?date=2025-09-18

# 生成报告
curl -X POST http://localhost:8000/api/v1/reports \
  -H "Content-Type: application/json" \
  -d '{"date": "2025-09-18", "type": "daily"}'
```

## 关键特性

### 1. 性能优化
- **解密速度**: Go语言实现，Windows 20-30ms
- **缓存机制**: Redis缓存热点数据，5分钟TTL
- **并行处理**: 异步IO，支持100+并发请求
- **智能路由**: 自动选择最优数据源

### 2. 易用性
- **一键启动**: start.sh脚本自动检查依赖和配置
- **模板丰富**: 日报、周报、自定义分析模板
- **多格式输出**: Markdown、HTML、PDF、Excel
- **实时监控**: 健康检查和服务状态监控

### 3. 扩展性
- **模块化设计**: 各组件独立，易于扩展
- **标准协议**: MCP标准，兼容更多AI工具
- **配置驱动**: YAML配置，支持环境变量覆盖
- **插件架构**: 支持自定义分析算法

## 技术对比

| 维度 | chatlog | wechat-insight | 混合方案 |
|------|---------|----------------|----------|
| 解密速度 | ⚡ 20-30ms | 🚶 1-2s | ⚡ 自动选择 |
| MCP支持 | ✅ 原生 | ❌ 无 | ✅ 统一接口 |
| UI界面 | ❌ 终端 | ✅ Electron | ✅ 可选 |
| 数据分析 | 🔧 基础 | 🎯 高级 | 🎯 完整 |
| 部署复杂度 | 💚 简单 | 🟡 中等 | 💚 自动化 |
| 扩展性 | 🟡 一般 | 💚 优秀 | 💚 灵活 |

## 开发历程

### 研究阶段
1. **深度调研**: 分析chatlog项目的GitHub Issues、社区反馈
2. **技术对比**: 对比4个主要的微信数据处理项目
3. **MCP协议**: 研究最新的Streamable HTTP协议发展

### 设计阶段
1. **架构设计**: 设计双轨并行的混合架构
2. **技术选型**: 确定Go+Python的技术栈组合
3. **接口设计**: 统一的API接口和MCP协议实现

### 实现阶段
1. **核心模块**: 实现MCP服务器和混合数据源
2. **API网关**: 完整的FastAPI应用
3. **部署配置**: Docker Compose和启动脚本
4. **测试验证**: API测试用例和集成测试

## 已验证的成功案例

1. **孟健的微信群聊日报生成器**: 0代码实现，效率提升80%
2. **通义灵码+chatlog方案**: 企业级应用，自动生成会议纪要
3. **小众软件推荐**: 7.1k stars的开源项目验证

## 下一步计划

1. **功能增强**:
   - AI驱动的高级分析
   - 可视化仪表板
   - 实时数据流处理

2. **性能优化**:
   - 增量数据同步
   - 分布式缓存
   - 数据库优化

3. **生态建设**:
   - 插件系统
   - 模板市场
   - 社区工具集成

## 技术决策记录

### 为什么选择混合架构？
- **性能**: chatlog的Go实现提供极致性能
- **功能**: Python生态提供丰富的分析库
- **兼容**: MCP协议确保AI工具集成
- **维护**: 各组件独立，降低维护复杂度

### 为什么选择MCP协议？
- **标准化**: Anthropic推出的开放标准
- **演进性**: 从SSE到Streamable HTTP的技术演进
- **生态**: Claude Code等主流工具的原生支持
- **扩展性**: 支持更多AI工具的集成

### 为什么使用Docker？
- **一致性**: 跨平台的一致运行环境
- **简化**: 一键部署，减少配置复杂度
- **隔离**: 服务隔离，提高稳定性
- **扩展**: 便于水平扩展和负载均衡

## 贡献指南

1. **代码贡献**: 遵循Python PEP8和Go标准
2. **文档更新**: 保持文档与代码同步
3. **测试覆盖**: 新功能需要对应的测试用例
4. **安全审计**: 注意数据隐私和安全问题

---

*文档版本: 1.0*  
*最后更新: 2025-09-18*  
*项目状态: 核心功能完成，可投入使用*