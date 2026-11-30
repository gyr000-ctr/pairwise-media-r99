"""audioaux 核心 API（初始未实现，仅标准库）。"""


class Aux:
    def __init__(self, sends_db):
        """构造"""
        raise NotImplementedError

    def send(self, samples, name, pre):
        """发送"""
        raise NotImplementedError

    def sum(self, parts):
        """返送求和"""
        raise NotImplementedError
