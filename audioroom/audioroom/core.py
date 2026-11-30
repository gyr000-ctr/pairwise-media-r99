"""audioroom 核心 API（初始未实现，仅标准库）。"""


class Room:
    def __init__(self, dims, absorption):
        """构造"""
        raise NotImplementedError

    def rt60(self, eyring):
        """混响时间"""
        raise NotImplementedError

    def modes(self, fmax):
        """模态数"""
        raise NotImplementedError
