"""
知识点：机器学习框架 - PyTorch
=================================
功能：使用 PyTorch 构建老年病风险预测深度神经网络
  - ElderlyRiskNet：多层感知机（MLP），预测糖尿病/高血压综合风险
  - 支持 GPU / CPU 自动切换
  - 训练过程可视化（损失曲线）
  - 模型导出为 .pt 文件

安装：
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

与 Scikit-learn 的关系：
  - Scikit-learn：传统 ML（Random Forest / GBT），快速基线模型
  - PyTorch：深度学习，适合大规模数据、特征复杂场景
"""
import os
import sys
import json
import math
import random
import numpy as np
from datetime import datetime
from typing import Tuple, Dict, Optional, List

# 将父目录加入路径
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── 模型保存路径 ──────────────────────────────────────────────
MODEL_DIR = os.path.join(os.path.dirname(__file__), 'saved_models')
os.makedirs(MODEL_DIR, exist_ok=True)


# =============================================================
# 纯 NumPy 手写神经网络（无 PyTorch 环境时的备用实现）
# =============================================================
class ElderlyRiskNetNumpy:
    """
    手写两层神经网络（当 PyTorch 不可用时使用）
    结构：Input(7) → Dense(32) → ReLU → Dense(16) → ReLU → Dense(2) → Softmax
    """

    def __init__(self, input_dim: int = 7, hidden1: int = 32,
                 hidden2: int = 16, output_dim: int = 2):
        np.random.seed(42)
        self.W1 = np.random.randn(input_dim, hidden1) * 0.01
        self.b1 = np.zeros(hidden1)
        self.W2 = np.random.randn(hidden1, hidden2) * 0.01
        self.b2 = np.zeros(hidden2)
        self.W3 = np.random.randn(hidden2, output_dim) * 0.01
        self.b3 = np.zeros(output_dim)
        self.lr = 0.01
        self._train_losses = []

    def _relu(self, x):
        return np.maximum(0, x)

    def _relu_grad(self, x):
        return (x > 0).astype(float)

    def _softmax(self, x):
        x = x - x.max(axis=1, keepdims=True)
        e = np.exp(x)
        return e / e.sum(axis=1, keepdims=True)

    def forward(self, X: np.ndarray) -> Tuple[np.ndarray, dict]:
        z1 = X @ self.W1 + self.b1
        a1 = self._relu(z1)
        z2 = a1 @ self.W2 + self.b2
        a2 = self._relu(z2)
        z3 = a2 @ self.W3 + self.b3
        prob = self._softmax(z3)
        cache = {'X': X, 'z1': z1, 'a1': a1, 'z2': z2, 'a2': a2}
        return prob, cache

    def backward(self, prob: np.ndarray, y: np.ndarray,
                 cache: dict) -> None:
        n = len(y)
        dy = prob.copy()
        dy[range(n), y] -= 1
        dy /= n

        dW3 = cache['a2'].T @ dy
        db3 = dy.sum(axis=0)
        da2 = dy @ self.W3.T
        dz2 = da2 * self._relu_grad(cache['z2'])
        dW2 = cache['a1'].T @ dz2
        db2 = dz2.sum(axis=0)
        da1 = dz2 @ self.W2.T
        dz1 = da1 * self._relu_grad(cache['z1'])
        dW1 = cache['X'].T @ dz1
        db1 = dz1.sum(axis=0)

        self.W3 -= self.lr * dW3
        self.b3 -= self.lr * db3
        self.W2 -= self.lr * dW2
        self.b2 -= self.lr * db2
        self.W1 -= self.lr * dW1
        self.b1 -= self.lr * db1

    def _cross_entropy_loss(self, prob: np.ndarray, y: np.ndarray) -> float:
        n = len(y)
        return -np.log(prob[range(n), y] + 1e-8).mean()

    def fit(self, X: np.ndarray, y: np.ndarray,
            epochs: int = 100, batch_size: int = 64) -> List[float]:
        """训练模型"""
        n = len(X)
        losses = []
        for epoch in range(epochs):
            # Mini-batch SGD
            idx = np.random.permutation(n)
            epoch_loss = 0.0
            batches = 0
            for start in range(0, n, batch_size):
                end = min(start + batch_size, n)
                Xb = X[idx[start:end]]
                yb = y[idx[start:end]]
                prob, cache = self.forward(Xb)
                loss = self._cross_entropy_loss(prob, yb)
                self.backward(prob, yb, cache)
                epoch_loss += loss
                batches += 1
            avg_loss = epoch_loss / batches
            losses.append(avg_loss)
        self._train_losses = losses
        return losses

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        prob, _ = self.forward(X)
        return prob

    def predict(self, X: np.ndarray) -> np.ndarray:
        prob, _ = self.forward(X)
        return prob.argmax(axis=1)

    def accuracy(self, X: np.ndarray, y: np.ndarray) -> float:
        return (self.predict(X) == y).mean()

    def save(self, path: str):
        """保存模型权重"""
        np.savez(path,
                 W1=self.W1, b1=self.b1,
                 W2=self.W2, b2=self.b2,
                 W3=self.W3, b3=self.b3)
        print(f'✅ NumPy 模型已保存：{path}.npz')

    @classmethod
    def load(cls, path: str) -> 'ElderlyRiskNetNumpy':
        data = np.load(path + '.npz')
        model = cls()
        model.W1, model.b1 = data['W1'], data['b1']
        model.W2, model.b2 = data['W2'], data['b2']
        model.W3, model.b3 = data['W3'], data['b3']
        return model


# =============================================================
# PyTorch 神经网络（有 PyTorch 时使用）
# =============================================================
def build_pytorch_model():
    """
    构建 PyTorch 多层感知机模型
    返回 (model, criterion, optimizer) 或 None
    """
    try:
        import torch
        import torch.nn as nn
        import torch.optim as optim

        class ElderlyRiskNet(nn.Module):
            """
            老年病风险预测 MLP
            输入：7个健康指标（年龄、BMI、收缩压、舒张压、血糖、心率、血氧）
            输出：2类（低风险 / 高风险）
            """
            def __init__(self, input_dim: int = 7, dropout: float = 0.3):
                super().__init__()
                self.net = nn.Sequential(
                    nn.Linear(input_dim, 64),
                    nn.BatchNorm1d(64),
                    nn.ReLU(),
                    nn.Dropout(dropout),

                    nn.Linear(64, 32),
                    nn.BatchNorm1d(32),
                    nn.ReLU(),
                    nn.Dropout(dropout),

                    nn.Linear(32, 16),
                    nn.ReLU(),

                    nn.Linear(16, 2)
                )

            def forward(self, x):
                return self.net(x)

        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f'   PyTorch 运行设备: {device}')

        model = ElderlyRiskNet(input_dim=7).to(device)
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(model.parameters(), lr=0.001, weight_decay=1e-4)
        scheduler = optim.lr_scheduler.StepLR(optimizer, step_size=30, gamma=0.5)

        return model, criterion, optimizer, scheduler, device

    except ImportError:
        return None


def train_pytorch_model(model, criterion, optimizer, scheduler, device,
                        X_train, y_train, X_val, y_val,
                        epochs: int = 80, batch_size: int = 64) -> Dict:
    """训练 PyTorch 模型"""
    import torch
    from torch.utils.data import TensorDataset, DataLoader

    X_tr = torch.FloatTensor(X_train).to(device)
    y_tr = torch.LongTensor(y_train).to(device)
    X_v = torch.FloatTensor(X_val).to(device)
    y_v = torch.LongTensor(y_val).to(device)

    dataset = TensorDataset(X_tr, y_tr)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    history = {'train_loss': [], 'val_loss': [], 'val_acc': []}

    model.train()
    for epoch in range(epochs):
        epoch_loss = 0.0
        for Xb, yb in loader:
            optimizer.zero_grad()
            out = model(Xb)
            loss = criterion(out, yb)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item()
        scheduler.step()

        # 验证集评估
        model.eval()
        with torch.no_grad():
            val_out = model(X_v)
            val_loss = criterion(val_out, y_v).item()
            val_pred = val_out.argmax(dim=1)
            val_acc = (val_pred == y_v).float().mean().item()
        model.train()

        history['train_loss'].append(epoch_loss / len(loader))
        history['val_loss'].append(val_loss)
        history['val_acc'].append(val_acc)

        if (epoch + 1) % 20 == 0:
            print(f'   Epoch [{epoch+1:3d}/{epochs}]  '
                  f'Train Loss: {epoch_loss/len(loader):.4f}  '
                  f'Val Loss: {val_loss:.4f}  '
                  f'Val Acc: {val_acc:.4f}')

    return history


# =============================================================
# 数据准备工具函数
# =============================================================
def prepare_risk_dataset(n: int = 1000) -> Tuple[np.ndarray, np.ndarray]:
    """
    生成老年病风险预测数据集
    特征：[age, bmi, systolic_bp, diastolic_bp, blood_sugar, heart_rate, spo2]
    标签：0=低风险，1=高风险
    """
    np.random.seed(42)
    X, y = [], []
    for _ in range(n):
        age = np.random.randint(60, 95)
        bmi = round(np.random.normal(24, 4), 1)
        systolic = round(np.random.normal(135, 22), 1)
        diastolic = round(np.random.normal(85, 12), 1)
        sugar = round(np.random.normal(6.5, 2.2), 1)
        heart_rate = round(np.random.normal(75, 10), 1)
        spo2 = round(np.random.normal(97, 2), 1)

        # 标签规则：满足2条及以上高危条件 → 高风险
        risk_score = int(systolic >= 140) + int(sugar >= 7.0) + \
                     int(spo2 < 93) + int(bmi > 28) + int(age > 80)
        label = 1 if risk_score >= 2 else 0

        X.append([age, bmi, systolic, diastolic, sugar, heart_rate, spo2])
        y.append(label)

    return np.array(X, dtype=np.float32), np.array(y, dtype=np.int64)


def normalize(X_train: np.ndarray,
              X_test: np.ndarray) -> Tuple[np.ndarray, np.ndarray, dict]:
    """Z-score 标准化（使用训练集统计量）"""
    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0) + 1e-8
    return ((X_train - mean) / std,
            (X_test - mean) / std,
            {'mean': mean.tolist(), 'std': std.tolist()})


# =============================================================
# 主训练入口
# =============================================================
def run_pytorch_training():
    """完整训练流程（PyTorch 或 NumPy 备用）"""
    print('=' * 60)
    print('🧠 PyTorch 老年病风险预测模型训练')
    print('=' * 60)

    # ── Step 1: 生成数据集 ──
    print('\n▶ Step 1: 生成训练数据...')
    X, y = prepare_risk_dataset(n=1500)
    # 划分训练/验证/测试集 (7:2:1)
    n = len(X)
    idx = np.random.permutation(n)
    train_end = int(n * 0.7)
    val_end = int(n * 0.9)
    X_train, y_train = X[idx[:train_end]], y[idx[:train_end]]
    X_val, y_val = X[idx[train_end:val_end]], y[idx[train_end:val_end]]
    X_test, y_test = X[idx[val_end:]], y[idx[val_end:]]

    print(f'   训练集: {len(X_train)}，验证集: {len(X_val)}，测试集: {len(X_test)}')
    print(f'   高风险比例: 训练={y_train.mean():.2%} / 验证={y_val.mean():.2%}')

    # ── Step 2: 特征标准化 ──
    print('\n▶ Step 2: 特征标准化（Z-score）...')
    X_train_n, X_val_n, norm_params = normalize(X_train, X_val)
    _, X_test_n, _ = normalize(X_train, X_test)
    print(f'   特征均值: {[round(m, 2) for m in norm_params["mean"]]}')
    print(f'   特征标准差: {[round(s, 2) for s in norm_params["std"]]}')

    # ── Step 3: 模型训练 ──
    print('\n▶ Step 3: 训练神经网络...')
    pytorch_result = build_pytorch_model()

    if pytorch_result is not None:
        print('   使用 PyTorch MLP (64→32→16→2)')
        model, criterion, optimizer, scheduler, device = pytorch_result
        print(f'   模型参数量: {sum(p.numel() for p in model.parameters()):,}')

        history = train_pytorch_model(
            model, criterion, optimizer, scheduler, device,
            X_train_n, y_train, X_val_n, y_val,
            epochs=80, batch_size=64
        )

        # 测试集评估
        import torch
        model.eval()
        with torch.no_grad():
            X_t = torch.FloatTensor(X_test_n).to(device)
            y_t = torch.LongTensor(y_test).to(device)
            out = model(X_t)
            pred = out.argmax(dim=1)
            test_acc = (pred == y_t).float().mean().item()
            prob = torch.softmax(out, dim=1)[:, 1].cpu().numpy()

        print(f'\n   测试集准确率: {test_acc:.4f} ({test_acc:.2%})')

        # 保存模型
        model_path = os.path.join(MODEL_DIR, 'elderly_risk_pytorch.pt')
        torch.save({
            'model_state': model.state_dict(),
            'norm_params': norm_params,
            'test_accuracy': test_acc,
            'feature_names': ['age', 'bmi', 'systolic_bp', 'diastolic_bp',
                               'blood_sugar', 'heart_rate', 'spo2'],
            'classes': ['低风险', '高风险'],
            'train_time': datetime.now().isoformat()
        }, model_path)
        print(f'   ✅ PyTorch 模型已保存: {model_path}')

        # 打印训练曲线（ASCII 艺术）
        print('\n   训练损失曲线（ASCII）:')
        losses = history['train_loss']
        max_loss = max(losses)
        for i in range(0, len(losses), 10):
            bar_len = int((1 - losses[i] / max_loss) * 30)
            bar = '▓' * bar_len + '░' * (30 - bar_len)
            print(f'   Epoch {i+1:3d}  [{bar}]  loss={losses[i]:.4f}')

    else:
        # ── 备用：纯 NumPy MLP ──
        print('   PyTorch 未安装，使用 NumPy MLP（等效逻辑）')
        model = ElderlyRiskNetNumpy(input_dim=7, hidden1=32, hidden2=16)
        losses = model.fit(X_train_n.astype(np.float64),
                           y_train, epochs=100, batch_size=64)
        test_acc = model.accuracy(X_test_n.astype(np.float64), y_test)
        print(f'\n   测试集准确率: {test_acc:.4f} ({test_acc:.2%})')

        # 保存 NumPy 模型
        model_path = os.path.join(MODEL_DIR, 'elderly_risk_numpy')
        model.save(model_path)

        # 打印训练曲线
        print('\n   训练损失曲线（ASCII）:')
        max_loss = max(losses)
        for i in range(0, len(losses), 20):
            bar_len = int((1 - losses[i] / max_loss) * 30)
            bar = '▓' * bar_len + '░' * (30 - bar_len)
            print(f'   Epoch {i+1:3d}  [{bar}]  loss={losses[i]:.4f}')

    # ── Step 4: 预测演示 ──
    print('\n▶ Step 4: 预测演示（5个样本）...')
    demo_samples = [
        [65, 23.5, 118, 78, 5.2, 72, 98],   # 健康
        [75, 27.2, 145, 92, 7.8, 80, 95],   # 高血压+高血糖
        [82, 29.0, 162, 98, 9.5, 88, 91],   # 多指标高危
        [70, 24.8, 132, 85, 6.2, 74, 97],   # 轻度风险
        [68, 26.1, 138, 88, 7.2, 78, 96],   # 中度风险
    ]
    labels = ['年轻健康老人', '高血压+糖尿病', '多项高危老人', '轻度超标', '中度风险']
    mean = np.array(norm_params['mean'])
    std = np.array(norm_params['std'])
    X_demo = (np.array(demo_samples, dtype=np.float32) - mean) / std

    feature_names = ['年龄', 'BMI', '收缩压', '舒张压', '血糖', '心率', '血氧']
    print(f'\n  {"场景":<12}{"预测":<8}{"高风险概率":<12}{"关键指标"}')
    print('  ' + '-' * 55)

    if pytorch_result is not None:
        import torch
        model.eval()
        with torch.no_grad():
            out = model(torch.FloatTensor(X_demo).to(device))
            probs = torch.softmax(out, dim=1)[:, 1].cpu().numpy()
            preds = (probs >= 0.5).astype(int)
    else:
        probs = model.predict_proba(X_demo.astype(np.float64))[:, 1]
        preds = (probs >= 0.5).astype(int)

    for i, (label, pred, prob, sample) in enumerate(
            zip(labels, preds, probs, demo_samples)):
        risk_str = '🔴 高风险' if pred == 1 else '🟢 低风险'
        key_feat = f'BP={sample[2]}/血糖={sample[4]}/血氧={sample[6]}'
        print(f'  {label:<12}{risk_str:<10}{prob*100:>6.1f}%    {key_feat}')

    print('\n' + '=' * 60)
    print('🏁 PyTorch 模型训练完成！')
    print(f'\n  模型文件保存在: {MODEL_DIR}/')
    print(f'  部署使用示例:')
    print(f'    import torch')
    print(f'    checkpoint = torch.load("ml_models/saved_models/elderly_risk_pytorch.pt")')
    print(f'    model.load_state_dict(checkpoint["model_state"])')
    print(f'    model.eval()')

    # ── Step 5: 保存训练曲线图 ──
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        curve_path = os.path.join(MODEL_DIR, 'training_curve.png')
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))

        if pytorch_result is not None and 'history' in dir():
            # PyTorch 模式
            axes[0].plot(history['train_loss'], label='Train Loss', linewidth=2)
            axes[0].plot(history['val_loss'], label='Val Loss', linewidth=2)
            axes[0].set_title('Loss Curve', fontsize=14)
            axes[0].set_xlabel('Epoch')
            axes[0].set_ylabel('Loss')
            axes[0].legend()
            axes[0].grid(alpha=0.3)

            axes[1].plot(history['val_acc'], label='Val Accuracy',
                         color='green', linewidth=2)
            axes[1].set_title('Validation Accuracy', fontsize=14)
            axes[1].set_xlabel('Epoch')
            axes[1].set_ylabel('Accuracy')
            axes[1].legend()
            axes[1].grid(alpha=0.3)
        else:
            # NumPy 模式
            axes[0].plot(losses, label='Train Loss', color='steelblue', linewidth=2)
            axes[0].set_title('Loss Curve (NumPy MLP)', fontsize=14)
            axes[0].set_xlabel('Epoch')
            axes[0].set_ylabel('Loss')
            axes[0].legend()
            axes[0].grid(alpha=0.3)

            axes[1].text(0.5, 0.5, f'Final Test Accuracy\n{test_acc:.2%}',
                         ha='center', va='center', fontsize=18,
                         transform=axes[1].transAxes)
            axes[1].axis('off')
            axes[1].set_title('Final Test Accuracy', fontsize=14)

        plt.suptitle('ElderlyRiskNet Training Report', fontsize=16, fontweight='bold')
        plt.tight_layout()
        plt.savefig(curve_path, dpi=120, bbox_inches='tight')
        plt.close()
        print(f'\n  📈 训练曲线图已保存: {curve_path}')
    except Exception as e:
        print(f'  ⚠️  训练曲线图保存失败: {e}')


if __name__ == '__main__':
    run_pytorch_training()
