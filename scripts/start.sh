#!/bin/bash

# WeChat Daily Insight 启动脚本
# 一键启动混合架构的微信日报系统

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Banner
echo -e "${GREEN}"
echo "╔══════════════════════════════════════════════════════════╗"
echo "║                                                          ║"
echo "║        WeChat Daily Insight - 微信聊天日报系统          ║"
echo "║                                                          ║"
echo "║         Powered by chatlog + Claude Code MCP            ║"
echo "║                                                          ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# 检查依赖
check_dependencies() {
    print_info "检查系统依赖..."
    
    local missing_deps=()
    
    # 检查 Docker
    if ! command -v docker &> /dev/null; then
        missing_deps+=("Docker")
    fi
    
    # 检查 Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        # 尝试新版本的 docker compose 命令
        if ! docker compose version &> /dev/null; then
            missing_deps+=("Docker Compose")
        fi
    fi
    
    # 检查 Claude Code（可选）
    if ! command -v claude &> /dev/null; then
        print_warning "Claude Code 未安装，将无法使用 AI 功能"
    fi
    
    # 如果有缺失的依赖，报错退出
    if [ ${#missing_deps[@]} -ne 0 ]; then
        print_error "缺少以下依赖："
        for dep in "${missing_deps[@]}"; do
            echo "  - $dep"
        done
        echo ""
        echo "请安装缺失的依赖后重试"
        exit 1
    fi
    
    print_success "依赖检查通过"
}

# 创建必要的目录
create_directories() {
    print_info "创建必要的目录..."
    
    mkdir -p data/{chatlog,gateway,redis,static}
    mkdir -p logs
    mkdir -p config
    
    print_success "目录创建完成"
}

# 生成默认配置
generate_config() {
    print_info "生成配置文件..."
    
    # 如果配置文件不存在，创建默认配置
    if [ ! -f "config/default.yaml" ]; then
        cat > config/default.yaml <<EOF
# WeChat Daily Insight 配置文件
version: 1.0

# 服务配置
services:
  chatlog:
    host: localhost
    port: 5030
    enable_mcp: true
    log_level: info
    
  api_gateway:
    host: localhost
    port: 8000
    workers: 4
    
  redis:
    host: localhost
    port: 6379
    db: 0

# 微信数据路径（根据系统调整）
wechat:
  # macOS 路径
  macos_path: ~/Library/Containers/com.tencent.xinWeChat
  # Windows 路径
  windows_path: ~/Documents/WeChat Files
  
# 分析配置
analysis:
  keyword_limit: 20
  sentiment_threshold: 0.7
  todo_keywords:
    - 待办
    - todo
    - 明天
    - 记得
    - 安排
    
# 导出配置
export:
  formats:
    - markdown
    - html
    - pdf
  template_dir: ./templates
  output_dir: ./output
  
# 安全配置
security:
  enable_auth: false
  jwt_secret: change_this_secret_key
  
# 日志配置
logging:
  level: INFO
  file: ./logs/app.log
  max_size: 100M
  backup_count: 5
EOF
        print_success "配置文件已生成"
    else
        print_info "配置文件已存在，跳过生成"
    fi
}

# 启动 Docker 服务
start_docker_services() {
    print_info "启动 Docker 服务..."
    
    cd docker
    
    # 判断使用哪个 docker-compose 命令
    if command -v docker-compose &> /dev/null; then
        COMPOSE_CMD="docker-compose"
    else
        COMPOSE_CMD="docker compose"
    fi
    
    # 拉取/构建镜像
    print_info "拉取/构建 Docker 镜像..."
    $COMPOSE_CMD pull 2>/dev/null || true
    $COMPOSE_CMD build
    
    # 启动服务
    print_info "启动容器服务..."
    $COMPOSE_CMD up -d
    
    cd ..
    
    # 等待服务启动
    print_info "等待服务启动..."
    sleep 5
    
    # 检查服务状态
    check_service_status
}

# 检查服务状态
check_service_status() {
    print_info "检查服务状态..."
    
    local all_healthy=true
    
    # 检查 chatlog
    if curl -f http://localhost:5030/health &> /dev/null; then
        print_success "chatlog 服务正常"
    else
        print_error "chatlog 服务异常"
        all_healthy=false
    fi
    
    # 检查 API Gateway
    if curl -f http://localhost:8000/health &> /dev/null; then
        print_success "API Gateway 服务正常"
    else
        print_warning "API Gateway 服务未启动（可选）"
    fi
    
    # 检查 Redis
    if docker exec wechat-redis redis-cli ping &> /dev/null; then
        print_success "Redis 服务正常"
    else
        print_warning "Redis 服务未启动（可选）"
    fi
    
    if [ "$all_healthy" = false ]; then
        print_error "部分服务启动失败，请检查日志"
        exit 1
    fi
}

# 配置 Claude Code MCP
configure_mcp() {
    print_info "配置 Claude Code MCP..."
    
    if command -v claude &> /dev/null; then
        # 添加 MCP 服务器
        claude mcp add --transport http wechat-daily http://localhost:5030/mcp 2>/dev/null || true
        print_success "MCP 配置完成"
        
        # 显示使用提示
        echo ""
        echo -e "${GREEN}Claude Code MCP 已配置完成！${NC}"
        echo "您现在可以使用以下命令生成日报："
        echo ""
        echo -e "  ${BLUE}claude code \"请使用 wechat-daily MCP 生成今天的微信聊天日报\"${NC}"
        echo ""
    else
        print_warning "Claude Code 未安装，跳过 MCP 配置"
        echo "您可以通过 API 接口使用服务："
        echo "  - MCP 端点: http://localhost:5030/mcp"
        echo "  - API 网关: http://localhost:8000/api"
    fi
}

# 显示服务信息
show_service_info() {
    echo ""
    echo -e "${GREEN}═══════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}     WeChat Daily Insight 启动成功！${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════════════════${NC}"
    echo ""
    echo "🌐 服务地址："
    echo "  • chatlog MCP:  http://localhost:5030/mcp"
    echo "  • API Gateway:   http://localhost:8000"
    echo "  • Health Check:  http://localhost:5030/health"
    echo ""
    echo "📚 快速使用："
    echo "  1. 生成日报: ./scripts/generate-report.sh"
    echo "  2. 查看日志: docker logs -f wechat-chatlog"
    echo "  3. 停止服务: ./scripts/stop.sh"
    echo ""
    echo "📖 文档："
    echo "  • API 文档: http://localhost:8000/docs"
    echo "  • 项目文档: ./docs/README.md"
    echo ""
}

# 错误处理
error_handler() {
    print_error "发生错误，清理并退出..."
    
    # 停止 Docker 服务
    cd docker
    docker-compose down 2>/dev/null || true
    cd ..
    
    exit 1
}

# 设置错误处理
trap error_handler ERR

# 主函数
main() {
    # 切换到项目根目录
    SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
    cd "$SCRIPT_DIR/.."
    
    # 执行启动流程
    check_dependencies
    create_directories
    generate_config
    start_docker_services
    configure_mcp
    show_service_info
}

# 执行主函数
main "$@"