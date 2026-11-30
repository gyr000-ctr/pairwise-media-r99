"""audioaux 核心 API：辅助发送（推子前后 + 独立返送），仅标准库。

模型
----
``Aux`` 是一张发送表：发送名 -> 返送总线增益（dB）。每条发送把输入信号送到
**独立的**返送总线，总线之间互不共享增益。

推子前后
--------
通道上有一个推子（fader，单位 dB），用 :meth:`Aux.set_fader` 调整。
两条发送路径为::

    推子前 (pre=True)  : y[i] = x[i] * bus_gain
    推子后 (pre=False) : y[i] = x[i] * bus_gain * fader_gain

其中 ``bus_gain = 10 ** (bus_db / 20)``、``fader_gain = 10 ** (fader_db / 20)``。
推子一动，推子前发送逐样本不变，推子后发送整体按 ``fader_gain`` 缩放——这就是
两种发送在推子变化时的可测差异。推子的默认位置是 :data:`DEFAULT_FADER_DB`
（-6 dB），所以开箱就能观测到这个差别；``set_fader(0.0)`` 后两者重合。

数值约定
--------
* dB 换算 ``10 ** (db/20)``；``MIN_DB``（-120 dB）定义为静音，增益精确为 0。
* 发送路径每样本只做一次或两次乘法，与解析式之差为 0 ulp（≪1e-9）。
* 返送求和：两条支路用一次正确舍入的加法（与 ``math.fsum`` 逐位相同）；
  三条及以上用 ``math.fsum`` 精确求和。结果与分组/顺序无关，满足结合律
  与交换律（误差远低于 1e-12）；增益为 0 的支路贡献精确的 ``0.0``。

块长
----
信号按块（block）发送。一个发送块至少含 :data:`MIN_BLOCK`（2）个样本——
少于帧大小的一半的块会被当作非法长度拒绝；空块（0 个样本）合法，直接
返回空列表。这样“截断错误”会在入口处立刻暴露，而不是静默产出错位结果。

错误
----
全部校验错误都是 ``ValueError`` 的子类，且彼此可区分：

* :class:`InvalidSendName` —— 未知或非法发送名；
* :class:`InvalidGainError` —— 发送总线增益非法；
* :class:`InvalidSampleError` —— 样本非法（非实数、NaN、±inf）；
* :class:`InvalidFaderError` —— 推子电平非法；
* :class:`InvalidBlockError` —— 发送块长度非法，或各返送支路长度不一致。

空发送表
--------
``Aux({})`` 表示**没有配置任何返送总线**：所有发送静音（返回全 0，不抛错），
``level`` 返回 ``0.0``、``level_db`` 返回 ``MIN_DB``。只有配置了发送（表非空）
时，未知发送名才抛 :class:`InvalidSendName`。
"""

import math

__all__ = [
    "Aux",
    "AuxError",
    "InvalidSendName",
    "InvalidGainError",
    "InvalidSampleError",
    "InvalidFaderError",
    "InvalidBlockError",
    "MIN_DB",
    "MAX_DB",
    "DEFAULT_FADER_DB",
    "MIN_BLOCK",
]

MIN_DB = -120.0
MAX_DB = 30.0
DEFAULT_FADER_DB = -6.0
MIN_BLOCK = 2


class AuxError(ValueError):
    """所有校验错误的基类（可按 ``ValueError`` 统一捕获）。"""


class InvalidSendName(AuxError):
    """发送名未知或非法（与其他参数错误可区分）。"""


class InvalidGainError(AuxError):
    """发送总线增益非法。"""


class InvalidSampleError(AuxError):
    """样本非法（非实数、NaN 或 ±inf）。"""


class InvalidFaderError(AuxError):
    """推子电平非法。"""


class InvalidBlockError(AuxError):
    """块长度非法，或各返送支路长度不一致。"""


# ------------------------------------------------------------ 校验与换算

def _db_to_gain(db):
    """dB -> 线性增益；``MIN_DB`` 及以下返回精确的 0.0。"""
    if db <= MIN_DB:
        return 0.0
    return 10.0 ** (db / 20.0)


def _check_db(db, what, exc):
    if isinstance(db, bool) or not isinstance(db, (int, float)):
        raise exc(f"{what} 必须是实数，收到 {type(db).__name__}: {db!r}")
    db = float(db)
    if not math.isfinite(db):
        raise exc(f"{what} 必须是有限数，收到 {db!r}")
    if not MIN_DB <= db <= MAX_DB:
        raise exc(f"{what} 超出 [{MIN_DB:g}, {MAX_DB:g}] dB 范围：{db!r}")
    return db


def _check_name(name):
    if not isinstance(name, str):
        raise InvalidSendName(
            f"发送名必须是字符串，收到 {type(name).__name__}: {name!r}")
    if not name or name != name.strip():
        raise InvalidSendName(f"发送名不能为空或带首尾空白：{name!r}")
    return name


def _copy_scaled(samples, factor):
    """返回 ``[x * factor for x in samples]``，校验样本并返回新列表。

    输入不被修改；非实数、``NaN``、``±inf``（包括 ``0 * inf`` 得到的
    ``NaN``）抛 :class:`InvalidSampleError`。
    """
    if isinstance(samples, (str, bytes, bytearray)):
        raise InvalidSampleError("样本必须是实数序列，收到字符串/字节串")
    try:
        # 纯 C 层循环，100 万样本也只需数十毫秒。
        out = [v * factor for v in samples]
    except TypeError:
        raise InvalidSampleError(
            "样本必须是实数序列，收到 {}".format(
                type(samples).__name__)) from None
    except OverflowError:
        raise InvalidSampleError("样本数值超出浮点可表示范围") from None
    if not all(map(_finite_real, out)):
        raise InvalidSampleError("样本只允许实数，且不允许 NaN 或 ±inf")
    return out


def _finite_real(v):
    """``v`` 是否为有限的实数（int/float 且非 NaN/±inf；复数与容器均不算）。"""
    if not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def _check_length(n):
    """只接受空块或至少 ``MIN_BLOCK`` 个样本的块。"""
    if 0 < n < MIN_BLOCK:
        raise InvalidBlockError(
            f"发送块长度为 {n}，少于最小块长 {MIN_BLOCK}")
    return n


# ------------------------------------------------------------------- API

class Aux:
    """辅助发送器：独立返送总线 + 推子前/后发送。

    Parameters
    ----------
    sends_db : dict[str, float] or None
        发送名 -> 返送总线增益（dB，范围 ``[-120, +30]``）。
        ``None`` 等价于空表 ``{}``（所有发送静音）。

    Examples
    --------
    >>> aux = Aux({"verb": -6.0})
    >>> round(aux.level("verb"), 12)
    0.501187233627
    >>> _ = aux.set_fader(0.0)          # 推子回到单位增益
    >>> aux.send([1.0, 2.0], "verb", pre=True) == aux.send([1.0, 2.0], "verb", pre=False)
    True
    >>> _ = aux.set_fader(-6.0)
    >>> pre = aux.send([1.0, 2.0], "verb", pre=True)
    >>> post = aux.send([1.0, 2.0], "verb", pre=False)
    >>> [round(p / q, 12) for p, q in zip(post, pre)][0] == round(aux.level("verb"), 12)
    True
    >>> try:
    ...     aux.send([1.0], "verb", pre=True)
    ... except ValueError as exc:
    ...     type(exc).__name__
    'InvalidBlockError'
    >>> try:
    ...     aux.send([1.0, 2.0], "nope", pre=True)
    ... except ValueError as exc:
    ...     type(exc).__name__
    'InvalidSendName'
    """

    def __init__(self, sends_db=None):
        if sends_db is None:
            sends_db = {}
        if not isinstance(sends_db, dict):
            raise AuxError(
                "sends_db 必须是 {发送名: dB} 字典，收到 {}".format(
                    type(sends_db).__name__))
        table = {}
        for name, db in sends_db.items():
            table[_check_name(name)] = _check_db(
                db, f"发送 {name!r} 的增益", InvalidGainError)
        self._sends_db = table
        self._gains = {name: _db_to_gain(db) for name, db in table.items()}
        self._names = sorted(table)
        self._fader_db = DEFAULT_FADER_DB
        self._fader_gain = _db_to_gain(DEFAULT_FADER_DB)

    # ------------------------------------------------------------ 查询

    def sends(self):
        """按名称排序的发送名列表。"""
        return list(self._names)

    def gains(self):
        """``{发送名: 线性总线增益}``（不含推子）。"""
        return {name: self._gains[name] for name in self._names}

    def level(self, name):
        """发送 ``name`` 的线性总线增益（不含推子）。

        空发送表时任意名字返回 ``0.0``（静音）；非空表未知名抛
        :class:`InvalidSendName`。
        """
        return self._gain(name)

    def level_db(self, name):
        """发送 ``name`` 的总线增益（dB）；空发送表时返回 :data:`MIN_DB`。"""
        self._gain(name)
        return self._sends_db.get(name, MIN_DB)

    def fader(self):
        """当前推子位置（dB）。"""
        return self._fader_db

    def set_fader(self, db):
        """设置推子位置（dB），返回 ``self`` 以便链式调用。

        推子前发送不受影响；推子后发送按 ``10 ** (db/20)`` 缩放。
        """
        db = _check_db(db, "推子电平", InvalidFaderError)
        self._fader_db = db
        self._fader_gain = _db_to_gain(db)
        return self

    # ------------------------------------------------------------ 发送

    def send(self, samples, name, pre=False):
        """把 ``samples`` 发送到总线 ``name``。

        Parameters
        ----------
        samples : iterable of float
            输入信号；不被修改。
        name : str
            发送名。
        pre : bool
            ``True`` 为推子前（取推子之前的信号，与推子位置无关）；
            ``False``（默认）为推子后（取推子之后的信号）。

        Returns
        -------
        list[float]
            与输入等长的新列表。
        """
        gain = self._gain(name)
        if not isinstance(samples, (list, tuple)):
            samples = _materialize(samples)
        _check_length(len(samples))
        if pre:
            return _copy_scaled(samples, gain)
        # 推子后：先取总线增益（发送抽头），再过推子，与信号流一致。
        return _copy_scaled(_copy_scaled(samples, gain), self._fader_gain)

    def split(self, samples, name):
        """一次给出 ``(推子前, 推子后)`` 两份发送结果。"""
        gain = self._gain(name)
        if not isinstance(samples, (list, tuple)):
            samples = _materialize(samples)
        _check_length(len(samples))
        pre = _copy_scaled(samples, gain)
        return pre, _copy_scaled(pre, self._fader_gain)

    # ------------------------------------------------------------ 返送求和

    def sum(self, parts):
        """把若干支路（``send`` 的输出或任意实数信号）求和成一条返送。

        ``parts`` 是信号的序列；扁平实数序列按单条支路处理。

        每个输出样本用 ``math.fsum`` 精确求和：结果与分组和顺序无关，
        满足结合律与交换律；全部抵消时得到精确的 ``+0.0``。增益为 0 的
        支路贡献精确的 ``0.0``。

        Raises
        ------
        InvalidBlockError
            各支路长度不一致。
        AuxError
            支路元素非法（非实数、NaN、±inf）。
        """
        blocks = _as_blocks(parts)
        if not blocks:
            return []
        length = len(blocks[0])
        if any(len(b) != length for b in blocks):
            raise InvalidBlockError(
                "参与求和的各支路长度必须一致，收到 {}".format(
                    [len(b) for b in blocks]))
        if length == 0:
            return []
        if len(blocks) == 1:
            return _copy_scaled(blocks[0], 1.0)
        try:
            out = [math.fsum(col) for col in zip(*blocks)]
        except TypeError:
            raise InvalidSampleError("支路元素必须是实数") from None
        except OverflowError:
            raise InvalidSampleError("支路数值超出浮点可表示范围") from None
        if not all(map(math.isfinite, out)):
            raise InvalidSampleError("支路中不允许出现 NaN 或 ±inf")
        return out

    # ------------------------------------------------------------ 内部

    def _gain(self, name):
        _check_name(name)
        if not self._names:  # 空表：没有返送总线，所有发送静音
            return 0.0
        try:
            return self._gains[name]
        except KeyError:
            raise InvalidSendName(
                "未知发送名 {!r}；可用发送：{}".format(
                    name, ", ".join(map(repr, self._names)))
            ) from None

    def __repr__(self):
        body = ", ".join(
            f"{n!r}: {self._sends_db[n]:g} dB" for n in self._names)
        return f"Aux({{{body}}}, fader={self._fader_db:g} dB)"


def _is_real(x):
    return not isinstance(x, bool) and isinstance(x, (int, float))


def _materialize(samples):
    """把任意实数可迭代对象一次性转成列表（不重复消费生成器）。"""
    if isinstance(samples, (str, bytes, bytearray)):
        raise InvalidSampleError("样本必须是实数序列，收到字符串/字节串")
    try:
        return list(samples)
    except TypeError:
        raise InvalidSampleError(
            "样本必须是实数序列，收到 {}".format(
                type(samples).__name__)) from None


def _as_blocks(parts):
    """把 ``parts`` 归一成块的列表；不做逐元素类型检查。"""
    if parts is None:
        raise AuxError("parts 不能为 None")
    if isinstance(parts, (str, bytes, bytearray)):
        raise AuxError("parts 必须是信号的序列，收到字符串/字节串")
    try:
        items = list(parts)
    except TypeError:
        raise AuxError(
            "parts 必须是信号的序列，收到 {}".format(
                type(parts).__name__)) from None
    if not items:
        return []
    if all(_is_real(x) for x in items):
        return [items]  # 扁平信号：单条支路
    blocks = []
    for i, item in enumerate(items):
        if isinstance(item, (str, bytes, bytearray)):
            raise AuxError(f"第 {i} 条支路不是实数序列（收到字符串/字节串）")
        try:
            blocks.append(item if isinstance(item, list) else list(item))
        except TypeError:
            raise AuxError(
                f"第 {i} 条支路不是实数序列，收到 "
                f"{type(item).__name__}") from None
    return blocks
