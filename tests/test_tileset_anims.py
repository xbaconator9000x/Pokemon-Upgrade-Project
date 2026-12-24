import struct

from upc import tileset_anims as ta


def run(code, r0=0, r1=0):
    return ta.Cpu(struct.pack(f"<{len(code)}H", *code) + bytes(64)).call(0x08000000, r0, r1)


def test_small_processor():
    assert run([0x1840, 0x4770], 5, 7) == 12                       # adds r0, r0, r1 ; bx lr
    assert run([0x3801, 0xD1FD, 0x4770], 9) == 0                    # subs r0, #1 ; bne -1 ; bx lr
    assert run([0xB510, 0x0004, 0x1C60, 0xBC10, 0xBC02, 0x4708], 41) == 42   # push {r4, lr} ... pop {r4} ; pop {r1} ; bx r1
    assert run([0xDF06, 0x1840, 0x4770], 17, 5) == 3 + 2             # Div: quotient + remainder


def test_shortest_pattern():
    by = {f: [(508, 128, f % 16)] for f in range(8, 641, 8)}
    assert ta._repeats(by, 640, 640) == 16
    assert ta._cut(by, 16) == (16, [(0, 0, 508, 128, 0), (8, 0, 508, 128, 8)])
    assert ta._repeats({5: [(1, 32, 0)]}, 12, 12) is None or ta._repeats({5: [(1, 32, 0)]}, 12, 12) == 12
