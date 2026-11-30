"""audiotap 核心 API（初始未实现，仅标准库）。"""


class Tap:
    def __init__(self, taps):
        """构造"""
        raise NotImplementedError

    def gains(self):
        """增益"""
        raise NotImplementedError

    def process(self, samples):
        """处理"""
        raise NotImplementedError
