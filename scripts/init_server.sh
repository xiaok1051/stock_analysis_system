#!/bin/bash
# 服务器初始化脚本
# 适用于: Ubuntu 22.04 / 24.04 LTS

set -e

echo "========== 股票分析系统 - 服务器初始化 =========="

# 1. 更新系统
echo "[1/6] 更新系统..."
apt update && apt upgrade -y

# 2. 安装Python和依赖
echo "[2/6] 安装Python环境..."
apt install -y python3 python3-pip python3-venv git curl

# 3. 创建项目用户（可选）
# echo "[3/6] 创建服务用户..."
# useradd -m -s /bin/bash stock

# 4. 克隆或上传代码
echo "[4/6] 请将代码上传到 /opt/stock-analysis-system"
echo "或者执行: git clone <your-repo> /opt/stock-analysis-system"

# 5. 创建虚拟环境并安装依赖
echo "[5/6] 安装Python依赖..."
cd /opt/stock-analysis-system
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 6. 配置systemd服务
echo "[6/6] 配置系统服务..."
cat > /etc/systemd/system/stock-analysis.service <<EOF
[Unit]
Description=Stock Analysis System
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/stock-analysis-system
ExecStart=/opt/stock-analysis-system/venv/bin/python3 src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 重新加载systemd
systemctl daemon-reload

echo ""
echo "========== 初始化完成 =========="
echo ""
echo "下一步操作:"
echo "1. 复制并编辑配置文件:"
echo "   cp /opt/stock-analysis-system/config/config.example.yaml \\"
echo "      /opt/stock-analysis-system/config/config.yaml"
echo "   nano /opt/stock-analysis-system/config/config.yaml"
echo ""
echo "2. 启动服务:"
echo "   systemctl enable stock-analysis  # 开机自启"
echo "   systemctl start stock-analysis  # 启动服务"
echo ""
echo "3. 查看状态:"
echo "   systemctl status stock-analysis"
echo "   tail -f /opt/stock-analysis-system/logs/*.log"
