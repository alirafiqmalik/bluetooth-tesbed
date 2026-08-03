import base64, zlib, struct, re, sys

with open("logs/phone_bugreport/dumpstate-2026-05-13-22-56-30.txt", "r", errors="replace") as f:
    content = f.read()

match = re.search(
    r'--- BEGIN:BTSNOOP_LOG_SUMMARY.*?---\n(.+?)\n--- END:BTSNOOP_LOG_SUMMARY',
    content, re.DOTALL
)
if not match:
    print("Block not found"); sys.exit(1)

snooz = base64.b64decode(match.group(1).replace('\n', '').strip())

# 9-byte header: 1 byte version + 8 byte last_timestamp_ms (uncompressed)
version, last_ts = struct.unpack_from('=bQ', snooz)
print(f"btsnooz version: {version}, last_timestamp_ms: {last_ts}")

# Everything after byte 9 is zlib-compressed records
decompressed = zlib.decompress(snooz[9:])

# Write btsnoop file header
BTSNOOP_MAGIC = b'btsnoop\x00\x00\x00\x00\x01\x00\x00\x03\xea'

def type_to_dir(t):  return 1 if t in (0x10,0x11,0x12,0x17) else 0
def type_to_hci(t):
    return {0x20:b'\x01',0x11:b'\x02',0x21:b'\x02',0x12:b'\x03',
            0x22:b'\x03',0x10:b'\x04',0x17:b'\x05',0x2d:b'\x05'}.get(t, b'\x02')

with open("logs/phone_bt.log", "wb") as out:
    out.write(BTSNOOP_MAGIC)

    # Reconstruct absolute timestamps (two-pass for v1, one-pass for v2)
    first_ts = last_ts + 0x00dcddb30f2f8000
    offset = 0

    if version == 1:
        # Pass 1: find first timestamp
        o = 0
        while o < len(decompressed):
            length, delta, typ = struct.unpack_from('=HIb', decompressed, o)
            first_ts -= delta
            o += 7 + length - 1
        # Pass 2: write records
        ts = first_ts
        while offset < len(decompressed):
            length, delta, typ = struct.unpack_from('=HIb', decompressed, offset)
            ts += delta
            offset += 7
            out.write(struct.pack('>II', length, length))
            out.write(struct.pack('>II', type_to_dir(typ), 0))
            out.write(struct.pack('>II', ts >> 32, ts & 0xFFFFFFFF))
            out.write(type_to_hci(typ))
            out.write(decompressed[offset:offset + length - 1])
            offset += length - 1

    elif version == 2:
        # Pass 1
        o = 0
        while o < len(decompressed):
            length, pkt_len, delta, typ = struct.unpack_from('=HHIb', decompressed, o)
            first_ts -= delta
            o += 9 + length - 1
        # Pass 2
        ts = first_ts
        while offset < len(decompressed):
            length, pkt_len, delta, typ = struct.unpack_from('=HHIb', decompressed, offset)
            ts += delta
            offset += 9
            out.write(struct.pack('>II', pkt_len, length))
            out.write(struct.pack('>II', type_to_dir(typ), 0))
            out.write(struct.pack('>II', ts >> 32, ts & 0xFFFFFFFF))
            out.write(type_to_hci(typ))
            out.write(decompressed[offset:offset + length - 1])
            offset += length - 1

print(f"Success — wrote logs/phone_bt.log ({len(decompressed):,} decompressed bytes)")
