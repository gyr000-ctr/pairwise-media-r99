# audiospeaker

## 题面（可直接粘贴）

扬声器建模（多单元 + 分频）。约束：每单元频段响应与解析式 ≤1e-9 且相邻单元交叉点增益和为 1（≤1e-12）；单单元时全频段恒等（≤1e-9）；单元相位对齐（互相关峰 ≤1 采样）；输入 0 输出 0（≤1e-12）；100 万样本不超过 700 ms；非法交叉频率可区分报错。 工作目录为仓库内的 audiospeaker/。 验收：cd audiospeaker && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiospeaker && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
