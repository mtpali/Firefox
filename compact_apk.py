"""Re-deflate compressed APK entries losslessly before zipalign and signing.

Requires Python 3.12 and libdeflate. The output is unsigned and must be aligned
and signed with the same certificate. Never change entry contents or storage method.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import copy
import ctypes as c
import ctypes.util
from pathlib import Path
import struct
import sys
import zipfile


def compressor():
    lib = c.CDLL(ctypes.util.find_library("deflate") or "libdeflate.so.0")
    lib.libdeflate_alloc_compressor.argtypes = [c.c_int]
    lib.libdeflate_alloc_compressor.restype = c.c_void_p
    lib.libdeflate_deflate_compress.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t]
    lib.libdeflate_deflate_compress.restype = c.c_size_t
    lib.libdeflate_free_compressor.argtypes = [c.c_void_p]
    lib.libdeflate_free_compressor.restype = None
    return lib


def compact(src, dest):
    lib = compressor()
    with zipfile.ZipFile(src) as original:
        items = original.infolist()
        if len(set(original.namelist())) != len(items):
            raise ValueError("Duplicate APK paths")
        if any(i.filename.upper().startswith("META-INF/") and
               i.filename.upper().endswith((".RSA", ".DSA", ".EC", ".SF")) for i in items):
            raise ValueError("Use an unsigned or v2-only input without JAR signatures")

        def pack(i):
            if i.flag_bits & 1 or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(i.filename)
            if i.compress_type == zipfile.ZIP_DEFLATED and i.file_size >= 2048:
                data = original.read(i)
                level = 12  # Release packaging favors size. Reuse the input if smaller.
                ctx = lib.libdeflate_alloc_compressor(level)
                if not ctx:
                    raise MemoryError()
                try:
                    buf = c.create_string_buffer(i.compress_size)
                    size = lib.libdeflate_deflate_compress(ctx, data, len(data), buf, len(buf))
                    if 0 < size < i.compress_size:
                        return buf[:size]
                finally:
                    lib.libdeflate_free_compressor(ctx)
            with open(src, "rb") as raw:
                raw.seek(i.header_offset + 26)
                name, extra = struct.unpack("<HH", raw.read(4))
                raw.seek(name + extra, 1)
                return raw.read(i.compress_size)

        with zipfile.ZipFile(dest, "x", allowZip64=False) as out, ThreadPoolExecutor(max_workers=3) as pool:
            # ZipFile has no public interface for writing pre-compressed DEFLATE streams.
            for old, payload in zip(items, pool.map(pack, items)):
                info = copy(old)
                info.flag_bits &= ~8
                info.extra = b""
                info.compress_size = len(payload)
                info.header_offset = out.fp.tell()
                out.fp.write(info.FileHeader(False))
                out.fp.write(payload)
                out.filelist.append(info)
                out.NameToInfo[info.filename] = info
                out.start_dir = out.fp.tell()
        compare(src, dest)


def compare(src, dest):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dest) as b:
        if a.namelist() != b.namelist():
            raise ValueError("Entry order or file list changed")
        for item in a.infolist():
            current = b.getinfo(item.filename)
            if current.compress_type != item.compress_type or a.read(item) != b.read(current):
                raise ValueError(item.filename)
        print(f"Verified {len(a.infolist())} identical payloads and storage methods")
        print(f"Original {src.stat().st_size}, new {dest.stat().st_size} bytes")


if __name__ == "__main__":
    action = compare if sys.argv[1] == "--compare" else compact
    action(*map(Path, sys.argv[-2:]))
