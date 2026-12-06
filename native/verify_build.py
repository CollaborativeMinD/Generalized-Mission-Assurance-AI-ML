"""Reproduce the measured v1 PE image after normalizing MSVC link metadata."""
import argparse
import hashlib
from pathlib import Path
import struct

STAMP = 1796533793
CODEVIEW_GUID = bytes.fromhex("2c163b8b1af04d4184ffc84bd52ba77a")
EXPECTED = "59330296d07a0e902b806755328382614478b7fc680c731461e751c299a2ccfa"


def normalize(image):
    def u32(offset):
        return struct.unpack_from("<I", image, offset)[0]
    def u16(offset):
        return struct.unpack_from("<H", image, offset)[0]
    pe = u32(0x3c)
    if image[pe:pe+4] != b"PE\0\0" or u16(pe+4) != 0x8664 or u16(pe+24) != 0x20b:
        raise ValueError("Expected an x64 PE32+ image")
    struct.pack_into("<I", image, pe+8, STAMP)
    optional = pe+24
    debug_rva, size = struct.unpack_from("<II", image, optional+112+6*8)
    sections = optional+u16(pe+20)
    for i in range(u16(pe+6)):
        section = sections+40*i
        rva, raw_size, raw_offset = struct.unpack_from("<III", image, section+12)
        if rva <= debug_rva and debug_rva+size <= rva+raw_size:
            table = raw_offset+debug_rva-rva
            break
    else:
        raise ValueError("Missing debug directory")
    if not size or size%28:
        raise ValueError("Invalid debug directory length")
    for entry in range(table, table+size, 28):
        struct.pack_into("<I", image, entry+4, STAMP)
        if u32(entry+12) == 2:
            data = u32(entry+24)
            if image[data:data+4] != b"RSDS":
                raise ValueError("Unexpected CodeView format")
            image[data+4:data+20] = CODEVIEW_GUID
    if hashlib.sha256(image).hexdigest() != EXPECTED:
        raise ValueError("Build differs outside normalized linker metadata")
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    verified = normalize(bytearray(args.dll.read_bytes()))
    if args.output:
        args.output.write_bytes(verified)
    print("Verified full image SHA-256", EXPECTED)
