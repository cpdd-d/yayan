# -*- coding: utf-8 -*-
"""执行环境样例的辅助程序：输出参数、回报 stdin 是否为 EOF。"""
import sys


def write(stream, text):
    stream.buffer.write(text.encode("utf-8"))
    stream.buffer.flush()


name = sys.argv[1] if len(sys.argv) > 1 else "世界"
stdin_data = sys.stdin.buffer.read()
write(sys.stdout, "你好，" + name)
write(sys.stderr, "stdin=EOF" if stdin_data == b"" else "stdin=有数据")
sys.exit(0)
