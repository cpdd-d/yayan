"""运行时值类型：有序字典（v0.12，见 docs/20-字典类型规范-v0.12.md）。"""


class YayanDict:
    """雅言字典：仅字符串键、保持插入顺序、可变且引用语义。"""

    __slots__ = ("_data",)

    def __init__(self):
        self._data = {}

    def set(self, key, value):
        self._data[key] = value

    def has(self, key):
        return key in self._data

    def get(self, key):
        return self._data[key]

    def keys(self):
        return list(self._data.keys())

    def items(self):
        return list(self._data.items())

    def values(self):
        return list(self._data.values())

    def __len__(self):
        return len(self._data)
