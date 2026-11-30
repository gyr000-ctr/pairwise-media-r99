"""audiosnap 核心 API（初始未实现，仅标准库）。"""


class Snap:
    def __init__(self, hop, grid):
        """构造"""
        raise NotImplementedError

    def onsets(self, samples):
        """瞬态"""
        raise NotImplementedError

    def snap(self, pos):
        """吸附"""
        raise NotImplementedError
