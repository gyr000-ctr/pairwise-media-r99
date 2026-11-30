# audiotap

## 题面（可直接粘贴）

延迟线抽头（多抽头 + 交叉混合）。约束：每抽头延迟与增益解析 ≤1e-9；抽头数量可配且总增益和为 1（≤1e-12）；同一抽头多次采样一致；抽头延迟可跨缓冲（≥1 采样）；100 万样本不超过 700 ms；非法抽头数可区分报错。 工作目录为仓库内的 audiotap/。 验收：cd audiotap && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiotap && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
