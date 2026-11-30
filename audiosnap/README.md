# audiosnap

## 题面（可直接粘贴）

时间对齐（瞬态检测 + 网格吸附）。约束：瞬态位置由能量导数峰值给出且与解析式 ≤1e-9；吸附到最近网格点且偏移不超过半格（≤1e-12）；无瞬态时不改动；网格间距可配且吸附后单调不交叉（可测）；100 万样本不超过 700 ms；非法网格可区分报错。 工作目录为仓库内的 audiosnap/。 验收：cd audiosnap && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiosnap && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
