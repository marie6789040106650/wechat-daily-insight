#!/bin/bash

# WeChat Daily Insight 停止脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 切换到项目根目录
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR/.."

print_info "停止 WeChat Daily Insight 服务..."

# 进入 docker 目录
cd docker

# 判断使用哪个 docker-compose 命令
if command -v docker-compose &> /dev/null; then
    COMPOSE_CMD="docker-compose"
else
    COMPOSE_CMD="docker compose"
fi

# 停止并移除容器
$COMPOSE_CMD down

# 可选：清理数据卷
if [ "$1" == "--clean" ]; then
    print_info "清理数据卷..."
    $COMPOSE_CMD down -v
    
    # 清理数据目录
    cd ..
    rm -rf data/chatlog/*
    rm -rf data/gateway/*
    rm -rf data/redis/*
    rm -rf logs/*
    
    print_success "数据已清理"
fi

print_success "服务已停止"