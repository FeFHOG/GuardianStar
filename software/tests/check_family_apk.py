"""Check the native entry points required by the Family Release APK, including both ARM ABIs."""
from pathlib import Path
import argparse
import struct
import zipfile


def exports(data):
    # Read .dynsym and its associated .dynstr, not debug strings or undefined imports.
    if data[:4] != b"\x7fELF" or data[4:6] not in (b"\x01\x01", b"\x02\x01"):
        raise ValueError("Expected a little-endian Android ELF library")
    wide = data[4] == 2
    header = struct.unpack_from("<16sHHIQQQIHHHHHH" if wide else "<16sHHIIIIIHHHHHH", data)
    sections = [struct.unpack_from("<IIQQQQIIQQ" if wide else "<IIIIIIIIII", data, header[6] + i * header[11])
                for i in range(header[12])]
    for section in sections:
        if section[1] != 11:
            continue
        strings = sections[section[6]][4]
        for offset in range(section[4], section[4] + section[5], section[9]):
            entry = struct.unpack_from("<IBBHQQ" if wide else "<IIIBBH", data, offset)
            if entry[3 if wide else 5] == 0:
                continue
            start = strings + entry[0]
            if data.startswith(b"Java_", start):
                yield data[start:data.index(b"\0", start)].decode("ascii")


def check(path):
    with zipfile.ZipFile(path) as apk:
        for abi in ("arm64-v8a", "armeabi-v7a"):
            symbols = set(exports(apk.read(f"lib/{abi}/libxamarin-app.so")))
            required = ("_MainActivity_n_1onCreate__Landroid_os_Bundle_2",
                        "_MainActivity_n_1onActivityResult", "_PairActivity_n_1onCreate__Landroid_os_Bundle_2",
                        "_AlertService_n_1onStartCommand", "_AlertService_n_1onBind")
            missing = [suffix for suffix in required if not any(symbol.endswith(suffix) for symbol in symbols)]
            if missing:
                raise SystemExit(f"{abi}: missing JNI entry points: {missing}. Clean rebuild required.")
            print(f"{abi}: {len(symbols)} JNI exports, startup and alert callbacks present")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    check(parser.parse_args().apk)
