"""audiospeaker 核心 API（初始未实现，仅标准库）。"""


class Speaker:
    def __init__(self, units):
        """构造"""
        raise NotImplementedError

    def response(self, f):
        """响应"""
        raise NotImplementedError

    def process(self, samples):
        """处理"""
        raise NotImplementedError
