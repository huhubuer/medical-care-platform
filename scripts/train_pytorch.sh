#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# PyTorch 慢病预测模型训练脚本
# 用途：训练 ElderlyRiskNet MLP 模型，输出训练曲线图
# 运行：bash scripts/train_pytorch.sh
# ═══════════════════════════════════════════════════════════════

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[$(date +%H:%M:%S)]${NC} $1"; }
warn() { echo -e "${YELLOW}[$(date +%H:%M:%S)]${NC} $1"; }

MODEL_DIR="ml_models/saved_models"
mkdir -p "$MODEL_DIR"

log "检查 PyTorch 环境..."
if ! python -c "import torch" 2>/dev/null; then
    warn "PyTorch 未安装，将使用 NumPy 备用实现"
    log "运行 ml_models/pytorch_predictor.py --mode train --backend numpy"
    python ml_models/pytorch_predictor.py --mode train --backend numpy
else
    log "PyTorch 已安装，使用 GPU（如可用）"
    python ml_models/pytorch_predictor.py --mode train
fi

log "训练完成，模型已保存到 $MODEL_DIR/"
ls -lh "$MODEL_DIR/" 2>/dev/null

log "训练曲线图: $MODEL_DIR/training_curve.png"
