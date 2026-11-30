# audioroom

## 题面（可直接粘贴）

房间声学（模态密度 + 两种混响式 + 耦合）。约束：模态频率与解析式 ≤1e-9，模态数随频率单调增且与统计密度公式差 ≤2%；RT60 按 Sabine 与 Eyring 两式给出，两式差随吸声系数增大而单调扩大（可测）；房间体积或表面积任一为 0 可区分报错；耦合两室时总吸声量与各自之和守恒（≤1e-12）；10 万次求值不超过 300 ms；非法尺寸与非法吸声系数可区分报错。 工作目录为仓库内的 audioroom/。 验收：cd audioroom && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audioroom && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
