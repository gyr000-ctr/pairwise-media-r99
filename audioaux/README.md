# audioaux

## 题面（可直接粘贴）

辅助发送（推子前后 + 独立返送）。约束：推子前/后发送在推子变化时行为不同（可测）且解析式 ≤1e-9；返送总线求和满足结合律（≤1e-12）；发送量为 0 的分支不贡献（≤1e-12）；返送增益 dB 换算 ≤1e-9；100 万样本不超过 600 ms；非法发送名可区分报错。 工作目录为仓库内的 audioaux/。 验收：cd audioaux && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audioaux && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
