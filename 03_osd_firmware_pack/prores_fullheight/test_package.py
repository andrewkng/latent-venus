"""Exercise the native 1.0.6 directory, apply and restore paths offline."""
import hashlib
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn import arm64_const as arm
import build as c

X0 = arm.UC_ARM64_REG_X0


def normalized(pkg, ops):
    for kind, delta, start, size in ops:
        yield kind, delta, pkg[start:start+size] if kind == 2 else start, size


if not __debug__:
    raise SystemExit('Assertions required')


def verified_build(language):
    original = c.release(language)
    files = c.build(language)
    assert len(files) == 7 and files.keys() == original.keys()
    assert {k for k in files if files[k] != original[k]} == {'S9MOD.PKG', 'S9GYRO.DAT'}
    assert struct.unpack_from('<I', files['S9MOD.CFG'], 8)[0] == 0
    dat = files['S9GYRO.DAT']
    assert len(dat) == len(original['S9GYRO.DAT'])
    assert struct.unpack_from('<I', dat, 8)[0] == c.fnv1a32(dat[16:])
    return files


en, cn = verified_build('EN'), verified_build('CN')
assert en['S9GYRO.DAT'] == cn['S9GYRO.DAT']
stock = c.release('EN')['S9MOD.PKG']
pkg = en['S9MOD.PKG']
assert pkg == cn['S9MOD.PKG']
assert struct.unpack_from('<II', pkg, 8) == (len(pkg), c.fnv1a32(pkg[32:]))
directory = list(c.profiles(pkg))
regular = next(i for i, (_, key, _) in enumerate(directory) if key == 11)
index = regular + 1
pos, key, ops = directory[index]
assert key == c.LT_KEY and c.PROFILE.unpack_from(pkg, pos)[1:3] == (1, b'ProRes LT'.ljust(24, b'\0'))
changes = list(normalized(pkg, ops))
originals = directory[:index] + directory[index+1:]
for (at, key, ops), (src, prev, old) in zip(originals, c.profiles(stock), strict=True):
    assert key == prev and pkg[at:at+28] == stock[src:src+28]
    assert pkg[at+36:at+40] == stock[src+36:src+40]
    before = list(normalized(stock, old))
    after = list(normalized(pkg, ops))
    if key == 11:
        quality = before[0][2]
        assert [op[:3] for op in after[1:]] == [op[:3] for op in before[2:]]
        assert after[0][2][:80] == before[1][2]
        image = changes[0][2] + bytes(72) + changes[1][2] + after[0][2]
    else:
        assert after == before, hex(key)
assert len(image) <= c.IMAGE_SIZE
rows = list(struct.iter_unpack('<III', image[c.OG_LIST:]))
assert [q for q, fmt, area in rows if fmt == 9 and area == 0][:5] == [0x1db,0x1d4,0x1d7,0x1d8,0x1dd]
stock_rows = list(struct.iter_unpack('<III', quality[:186*12]))
blanks = {(0x1e2, 9, 0), (0x1e0, 9, 0), (0x1e5, 9, 0)}
custom = {(p.qid, 9, 0) for p in c.OG_PROFILES}
assert len(rows) == len(stock_rows) - len(blanks)
assert [r for r in rows if r not in custom] == [
    r for r in stock_rows if r not in custom and r not in blanks
]
assert image[-44*12:] == quality[142*12:186*12]


def helpers(cpu, stack):
    def put(addr, value, size=4):
        cpu.mem_write(addr, value.to_bytes(size, 'little'))

    def run(pc, end, *args):
        for i, value in enumerate(args):
            cpu.reg_write(X0+i, value)
        cpu.reg_write(arm.UC_ARM64_REG_SP, stack)
        cpu.emu_start(pc, end, count=400)
        assert cpu.reg_read(arm.UC_ARM64_REG_PC) == end
        assert cpu.reg_read(arm.UC_ARM64_REG_SP) == stack
        return cpu.reg_read(X0)

    return put, run


def preview(cpu, stack):
    # Exercise the installed branches with a synthetic 3:2 getter. Stop
    # on entry to the native monitor and guide calculators.
    buf = stack - 4096
    put, run = helpers(cpu, stack)
    cpu.ctl_flush_tb()
    cases = [(0x1db,9,0,3,2), (0x1d4,9,0,6,5), (0x1d8,9,0,4,3), (0x1d7,9,0,3,2),
             (0x1dd,9,0,3,2), (0x1d4,9,1,3,2), (0x1d8,6,0,3,2)]
    for q, fmt, override, w, h in cases:
        put(0x11652892a, q, 2)
        put(0x116527e42, fmt, 1)
        put(0x11652999a, override, 1)
        for control in (True, False):
            width, height = (3, 2) if control else (w, h)
            aspect = (4, 3) if control else (3, 2)
            for pc in (0x11cb97b00, 0x11cb97c44):
                cpu.mem_write(buf, struct.pack('<II', *aspect))
                run(pc, pc+4, buf)
                assert struct.unpack('<II', cpu.mem_read(buf, 8)) == (aspect if control else (w, h))
            cpu.mem_write(buf+0xa4, struct.pack('<II', *aspect))
            for pc in (0x11ca83b24, 0x11ca7f568, 0x11ca883e4, 0x11ca89428, 0x11ca9730c):
                x, y = (1, 1) if pc == 0x11ca83b24 else (200, 100)
                run(pc, 0x11cc5fb10, 0x116a9ef80 + 8*control, 3*x + (2*y << 32), buf)
                assert cpu.reg_read(X0+1) == width*x + (height*y << 32)
            put(buf, 0)
            cpu.reg_write(X0+26, int(not control))
            cpu.reg_write(X0+23, 0)
            run(0x11e7962a8, 0x11e7962ac if width == 6 else 0x11e783870, 0x200, buf, buf+2)
            assert cpu.reg_read(X0) == (0x100 if width == 4 else 0x200)
            assert int.from_bytes(cpu.mem_read(buf, 4), 'little') == (6 + (5 << 16) if width == 6 else 0)


def formats(cpu, stack):
    """Check the picker, native format dispatch, quality store and summary."""
    freq, fmt, qid = 0x116702eb4, 0x116527e42, 0x11652892a
    base = c.FIXED_BASE + c.OG_FMT
    reg = cpu.reg_read
    put, run = helpers(cpu, stack)

    # Model the active-screen getter with a single pointer into test RAM.
    cpu.mem_map(0x11e763000,4096)
    cpu.mem_write(0x11e763c20,c.assemble("mov x0,x15\nret"))
    cpu.reg_write(X0+15,stack-1024)
    def label(screen,tid,lt):
        put(stack-1016,screen,2)
        cpu.reg_write(arm.UC_ARM64_REG_LR,stack-256)
        end = stack-256 if lt else 0x11e7eb204
        cpu.reg_write(X0,tid)
        cpu.emu_start(0x11e7eb200,end,count=400)
        assert reg(arm.UC_ARM64_REG_PC)==end
        if lt:
            assert bytes(cpu.mem_read(reg(X0),20)).decode('utf-16le')=='ProRes LT\0'
        else:
            assert reg(X0)==tid
        cpu.reg_write(arm.UC_ARM64_REG_SP,stack)

    put(fmt,9,1)
    put(0x11652999a,0,1)
    put(qid,0x1f1,2)
    # With only LT on, the stock table ends after MOV (FW 0210).
    stock_table = stack - 2048
    cpu.mem_write(stock_table, image[c.OG_FMT:c.OG_FMT+48] + struct.pack('<4I', 65535,0,0,0))
    put(freq,0)
    run(0x11c52b8b0,0x11c52a8b0,0x1036,6,stock_table)
    assert reg(X0+2) == stock_table
    for hz in (1,2,0):
        put(freq,hz)
        run(0x11c52b8b0,0x11c52a8b0,0x1036,9,base)
        items = reg(X0+2)
        assert (items == base) == (hz != 0)
    assert [struct.unpack('<H',cpu.mem_read(items+i*16,2))[0]
            for i in range(6)] == [11,5,6,9,10,65535]
    cpu.reg_write(X0+24,0)
    assert reg(X0+1) == 9
    for q in (0x1db,0x1d4,0x1d7,0x1d8,0x1dd,0x1f1):
        put(qid,q,2)
        is_lt = q != 0x1f1
        for entry in (0x11c52b8b0, 0x11c58f678):
            cpu.reg_write(arm.UC_ARM64_REG_LR,stack-256)
            run(entry,0x11c52a8b0,0x1036,9,base)
            assert reg(X0+2) == items and reg(X0+1) == (10 if is_lt else 9)
            assert reg(arm.UC_ARM64_REG_LR) == (entry+4 if entry==0x11c58f678 else stack-256)
        label(0x1036,0x218a,True)
        label(0x1036,0x1cf2,False)
        label(0x1000,0x1cf2,is_lt)
        label(0x1000,0x218a,False)
        assert run(0x11f0ed824,0x11f0ed828) == (128 if q==0x1db else 254)<<20
        cpu.reg_write(X0+23,stack-512)
        for candidate,kind,hz in rows:
            if kind==9 and hz==0:
                show = ((candidate,9,0) in custom) == is_lt
                run(0x11c44ba0c,0x11c44ba10 if show else 0x11c44b8b0,candidate)
        for pick in (9,10):
            run(0x11c5312e4,0x11c5312e8,pick)
            assert reg(arm.UC_ARM64_REG_NZCV) & (1<<30)
            for pc in (0x11c531324,0x11c52a5f8):
                cpu.reg_write(arm.UC_ARM64_REG_LR, stack-256)
                cpu.reg_write(X0, pick if pc==0x11c531324 else 9)
                cpu.emu_start(pc,0x11c8b6470,count=100)
                assert reg(arm.UC_ARM64_REG_PC)==0x11c8b6470 and reg(X0)==9
                assert reg(arm.UC_ARM64_REG_SP)==stack-16
                # Resume after native format restore with q as the saved row.
                resume = reg(arm.UC_ARM64_REG_LR)
                switch = is_lt != (pick==10)
                end = 0x11c8b65b0 if switch else pc+4
                cpu.reg_write(arm.UC_ARM64_REG_LR,resume)
                cpu.emu_start(resume,end,count=400)
                assert reg(arm.UC_ARM64_REG_PC)==end and reg(arm.UC_ARM64_REG_SP)==stack
                if switch:
                    assert reg(X0)==(0x1d4 if pick==10 else 0x1f1)
        for site in (0x11c93efc4,0x11c93f050):
            for hz in (1,2,0):
                put(freq,hz)
                if is_lt and hz==0:
                    assert run(site,site+4,q)==0
                else:
                    assert run(site,0x11c9734e0,q)==q
    assert run(0x11c531324,0x11c8b6470,6)==6


def live_labels(cpu, stack):
    # Replay LT descriptor construction and stop at the UTF-16 painter.
    put, run = helpers(cpu, stack)
    cpu.mem_map(0x11e805000, 4096)
    cpu.mem_write(0x11e8050e0, c.assemble("mov w0,w15\nret"))
    put(stack + 0x82, 40, 2)
    for qid, badge in c.BADGES.items():
        cpu.reg_write(X0 + 22, qid)
        run(0x11e8acb1c, 0x11e8accb0, 64)
        cpu.reg_write(X0 + 24, cpu.reg_read(X0 + 27))
        cpu.reg_write(X0 + 25, cpu.reg_read(arm.UC_ARM64_REG_S8))
        put(stack + 0x80, 100, 2)
        width = 130 if badge in ('C4K', 'UHD') else 100
        cpu.reg_write(X0 + 15, width)
        run(0x11e8acf10, 0x11e805b50)
        assert (cpu.reg_read(X0), cpu.reg_read(X0 + 1), cpu.reg_read(X0 + 3)) == (104, 8, 9)
        label = bytes(cpu.mem_read(cpu.reg_read(X0 + 5), 20)).decode('utf-16le')
        assert label.rstrip('\0') == badge + ' 422LT'
        run(cpu.reg_read(arm.UC_ARM64_REG_LR), 0x11e8acf58)
        assert int.from_bytes(cpu.mem_read(stack + 0x80, 2), 'little') == 104 + width + 12
    cpu.reg_write(X0 + 24, 0x3d3c)
    run(0x11e8acf10, 0x11e8ad03c)


def encoder(cpu, stack):
    # LT matches dimensions. Ordinary ProRes sizes and HQ must pass through.
    arg = stack - 256
    for width, height, lt in [(p.width, p.height, True) for p in c.OG_PROFILES] + [
        (3840, 2160, False), (4096, 2160, False), (1920, 1080, False), (4096, 3200, False)
    ]:
        for quality in (0, 2):
            cpu.reg_write(arm.UC_ARM64_REG_SP, arg)
            cpu.reg_write(X0 + 28, arg)
            cpu.reg_write(X0, quality)
            cpu.mem_write(arg + 12, struct.pack('<II', width, height))
            cpu.mem_write(arg + 48, bytes(4))
            stop = 0x11ee86380 if lt and not quality else (0x11ee86374 if quality else 0x11ee86534)
            cpu.emu_start(0x11ee86370, stop, count=100)
            assert cpu.reg_read(arm.UC_ARM64_REG_PC) == stop
            assert cpu.reg_read(arm.UC_ARM64_REG_SP) == arg
            assert int.from_bytes(cpu.mem_read(arg + 48, 4), 'little') == (2 if lt and not quality else 0)


def replay(core):
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    base = 0x1195bf000
    end = base + 0x60000
    cpu.mem_map(base, 0x61000)
    cpu.mem_write(base, core)
    cpu.mem_write(base + 0x20000, pkg)
    # The native Q toggle checks all QUALITY rows when rebuilding its mask.
    others = [i for i, (_, key, _) in enumerate(directory) if key in (258, 277)]
    assert len(others) == 2
    cpu.mem_map(0x116527000, 0x3000)
    pages = {0x116702000, 0x11cc85000, 0x11cc5f000, 0x11e783000}
    for page in pages:
        cpu.mem_map(page, 4096)
    for i, (pos, _, _) in enumerate(directory):
        if i not in others and pkg[pos+2] != 1:
            continue
        for kind, delta, old, new in directory[i][2]:
            addr = c.BASE + delta
            for page in range(addr & ~4095, addr + (new if kind == 2 else 4), 4096):
                if page not in pages:
                    cpu.mem_map(page, 4096)
                    pages.add(page)
            if kind != 2:
                cpu.mem_write(addr, struct.pack('<I', old))
    cpu.mem_write(0x11cc85d30, bytes.fromhex('c0035fd6'))
    for addr, original, _ in c.mode_records():
        cpu.mem_write(addr, struct.pack(f"<{len(original)}I", *original))

    def call(entry, arg=index):
        for reg, val in [(arm.UC_ARM64_REG_SP,end), (arm.UC_ARM64_REG_LR,end),
                         (X0,arg), (X0+1,len(pkg)),
                         (X0+19,base+0x10000), (X0+21,base),
                         (X0+22,base+0x20000), (X0+28,base+0x18000)]:
            cpu.reg_write(reg, val)
        cpu.emu_start(base+entry, end, count=1000000)
        assert cpu.reg_read(arm.UC_ARM64_REG_PC) == end
        return cpu.reg_read(X0)

    call(0xb10, base+0x20000)
    assert cpu.reg_read(X0+16) == 0
    assert call(0x1094) == 0
    assert struct.unpack("<I", cpu.mem_read(base+0x18324, 4))[0] == 16
    # Exercise the real Q toggle and boot replay. Stub firmware cache flush
    # and suppress card I/O as the core does during startup.
    cpu.mem_map(0x11c339000, 4096)
    cpu.mem_write(0x11c339188, bytes.fromhex('c0035fd6'))
    state = base + 0x18000
    assert struct.unpack('<I', cpu.mem_read(state+0x328, 4))[0] == 7
    assert call(0x5570, c.LT_KEY) == 0  # use package label
    assert struct.unpack('<II', cpu.mem_read(state+0x200+16*4, 8)) == (regular, index)
    for selected, other, mask in [(regular, index, 1), (index, regular, 2)]:
        cpu.mem_write(state+0x410, struct.pack('<I', 1))
        assert call(0x1368, selected) == 0
        call(0x25e0, selected)
        assert cpu.mem_read(state+0x320, 4) == struct.pack('<I', mask)
        call(0x25e0, other)
        assert cpu.mem_read(state+0x320, 4) == struct.pack('<I', 3)
        assert call(0x2f60, selected) == 1
        call(0x25e0, selected)
        assert cpu.mem_read(state+0x320, 4) == struct.pack('<I', 3 ^ mask)
        call(0x25e0, other)
        assert cpu.mem_read(state+0x320, 4) == bytes(4)
        # Include the adjacent noise reduction setting to catch shifted bits.
        saved = mask | 4
        cpu.mem_write(state+0x418, struct.pack('<I', saved))
        assert call(0x3c80) == 0
        assert cpu.mem_read(state+0x320, 4) == struct.pack('<I', saved)
        cpu.mem_write(state+0x410, struct.pack('<I', 1))
        call(0x2780)
        cpu.mem_write(state+0x418, struct.pack('<I', 3))
        assert call(0x3c80) == 0
        assert cpu.mem_read(state+0x320, 4) == struct.pack('<I', 3)
        cpu.mem_write(state+0x410, struct.pack('<I', 1))
        call(0x2780)
        assert cpu.mem_read(state+0x320, 4) == bytes(4)
        assert call(0x1368, selected) == 0
    for other in others:
        assert call(0x1248, other) == 0
        assert call(0x12a0, other) == 0
        assert call(0x1248) == 0x53396f0b, other
        assert call(0x1304, other) == 0
        assert call(0x1368, other) == 0
        assert call(0x1248) == 0
    assert call(0x12a0, regular) == 0
    for entry, active in [(0x1248,False), (0x12a0,True), (0x1248,True),
                          (0x1304,False), (0x1368,False)]:
        assert call(entry) == 0, hex(entry)
        if entry == 0x12a0:
            live_labels(cpu, end - 512)
            encoder(cpu, end)
            preview(cpu, end)
            assert cpu.mem_read(c.FIXED_BASE,len(image)) == image
            formats(cpu, end)
            assert call(0x2f60, regular) == 1
            assert call(0x2f60) == 1, "Q loses LT after opening Rec. File Format"
        if active:
            for other in others:
                assert call(0x1248, other) == 0x53396f0b, other
        for kind, delta, old, new in changes:
            if kind == 2:
                expected = old if active else bytes(new)
            else:
                expected = struct.pack('<I', new if active else old)
            assert cpu.mem_read(c.BASE+delta, len(expected)) == expected, hex(delta)
    # Re-enable with the picker's previous temporary data still present.
    assert call(0x1248) == 0
    assert call(0x12a0) == 0
    assert call(0x2f60) == 1
    assert call(0x1304) == 0
    for other in others:
        assert call(0x1248, other) == 0


for name, files in [('CN', cn), ('EN', en)]:
    replay(files['S9CORE.BIN'])
    print(name, 'package, Q toggle, boot replay, exclusion, 112 preview cases, apply and rollback passed')
print('S9MOD.PKG', hashlib.sha256(pkg).hexdigest())
