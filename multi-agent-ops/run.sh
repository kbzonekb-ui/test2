#!/bin/bash
echo "============================================"
echo "  Multi-Agent Ops System v1.0"
echo "  多Agent协同运营自动化系统"
echo "============================================"
echo ""

cd "$(dirname "$0")"

mkdir -p logs data

echo "[*] Installing dependencies..."
pip install -r requirements.txt -q

echo "[*] Starting server..."
echo "[*] Dashboard: http://localhost:8000"
echo ""

python main.py
