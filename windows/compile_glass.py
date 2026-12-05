"""Compile the small WPF caption shader with the Windows system compiler."""

import ctypes
import os
import sys
from pathlib import Path


def compile_shader(source, target):
    compiler = ctypes.WinDLL("d3dcompiler_47.dll", winmode=0x800)
    compile_hlsl = compiler.D3DCompile
    pointer = ctypes.c_void_p
    compile_hlsl.argtypes = [pointer, ctypes.c_size_t, ctypes.c_char_p, pointer, pointer, ctypes.c_char_p,
                             ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint,
                             ctypes.POINTER(pointer), ctypes.POINTER(pointer)]
    data = source.read_bytes()
    shader, errors = pointer(), pointer()
    status = compile_hlsl(data, len(data), os.fsencode(source.name), None, None, b"main", b"ps_2_0",
                          0, 0, ctypes.byref(shader), ctypes.byref(errors))

    def method(blob, index, result):
        table = ctypes.cast(blob, ctypes.POINTER(ctypes.POINTER(pointer)))[0]
        return ctypes.WINFUNCTYPE(result, pointer)(table[index])(blob)

    def contents(blob):
        return ctypes.string_at(method(blob, 3, pointer), method(blob, 4, ctypes.c_size_t))

    try:
        if status != 0:
            message = contents(errors).rstrip(b"\0").decode("utf-8", errors="replace") if errors else hex(status)
            raise RuntimeError(message)
        target.write_bytes(contents(shader))
    finally:
        for blob in (errors, shader):
            if blob:
                method(blob, 2, ctypes.c_ulong)


if __name__ == "__main__":
    compile_shader(Path(sys.argv[1]), Path(sys.argv[2]))
