"""Digital measurements and protocol decoders. Event positions are sample indices."""
import numpy as np
from protocol import RATE, COUNT


def channel(words, ch):
    return ((words >> ch) & 1).astype(np.int8)


def edges(bits):
    diff = np.diff(bits.astype(np.int8))
    return np.flatnonzero(diff == 1)+1, np.flatnonzero(diff == -1)+1


def cycles(bits):
    rise, fall = edges(bits)
    if len(rise) < 2:
        return np.array([]), np.array([]), rise
    middle = fall[np.searchsorted(fall, rise[:-1])]
    return np.diff(rise), middle-rise[:-1], rise


def measure(words, ch, ref, threshold):
    bits = channel(words, ch)
    period, high, rise = cycles(bits)
    reference, _ = edges(channel(words, ref))
    _, fall = edges(bits)
    transitions = np.sort(np.r_[rise, fall])
    widths = np.diff(transitions)
    result = {'Cạnh lên / xuống': f'{len(rise)} / {len(fall)}',
              'Glitch (xung ngắn hơn ngưỡng)': str(np.count_nonzero(widths < threshold)),
              'Rộng xung min / max': '—'}
    ns = 1e9 / RATE
    if len(widths):
        result['Rộng xung min / max'] = f'{min(widths)*ns:.2f} / {max(widths)*ns:.2f} ns'
    for key in ('Chu kỳ trung bình','Tần số','Rộng cao / thấp','Duty cycle','Trễ / pha so với kênh chuẩn'):
        result[key] = '—'
    if len(period):
        p = period.mean()
        result.update({'Chu kỳ trung bình':f'{p*ns:.2f} ns','Tần số':f'{RATE/p:,.2f} Hz',
                       'Rộng cao / thấp':f'{high.mean()*ns:.2f} / {(period-high).mean()*ns:.2f} ns',
                       'Duty cycle':f'{100*high.sum()/period.sum():.2f} %'})
    if len(reference) and len(rise):
        index = np.searchsorted(rise, reference[0])
        if index < len(rise):
            delay = rise[index]-reference[0]
            phase = f'{360*delay/period.mean():.2f}°' if len(period) else '—'
            result['Trễ / pha so với kênh chuẩn'] = f'{delay*ns:.2f} ns / {phase}'
    return result


def uart(bits, baud, parity, stops):
    bit = RATE / baud
    if bit < 3:
        raise ValueError('UART cần ít nhất 3 mẫu/bit.')
    _, starts = edges(bits)
    end = 0
    width = 9 + int(parity != 'None') + stops
    for s in starts:
        if s < end or bits[min(len(bits)-1, int(s+.5*bit))]:
            continue
        positions = [int(s+(i+.5)*bit) for i in range(width)]
        if positions[-1] >= len(bits):
            yield s, len(bits)-1, 'Khung thiếu'
            break
        vals = bits[positions]
        value = sum(int(v)<<i for i,v in enumerate(vals[1:9]))
        errors = []
        if parity != 'None' and vals[9] != ((value.bit_count() + (parity=='Odd')) % 2):
            errors.append('parity')
        if not all(vals[-stops:]):
            errors.append('stop')
        end = positions[-1]+1
        yield s, min(len(bits)-1,round(s+width*bit)-1), f'0x{value:02X} ' + ', '.join(errors)


def spi(clk, mosi, miso, cs, mode):
    rise, fall = edges(clk)
    clocks = fall if mode in (1,2) else rise
    selected = clocks[cs[clocks] == 0]
    boundaries = np.searchsorted(edges(cs)[0], selected)
    start = 0
    while start < len(selected):
        stop = int(np.searchsorted(boundaries, boundaries[start], side='right'))
        for i in range(start,stop,8):
            ticks = selected[i:min(i+8,stop)]
            if len(ticks) < 8:
                label = f'Từ thiếu ({len(ticks)}/8 bit)'
            else:
                a,b = [int(np.packbits(line[ticks])[0]) for line in (mosi,miso)]
                label = f'MOSI 0x{a:02X} · MISO 0x{b:02X}'
            yield ticks[0],ticks[-1],label
        start = stop


def i2c(sda,scl):
    clock, _ = edges(scl)
    up, down = edges(sda)
    events = [(i,0) for i in down if scl[i] and scl[i-1]]
    events += [(i,1) for i in up if scl[i] and scl[i-1]]
    events += [(i,2) for i in clock]
    active = False
    group = []
    first = True
    for i,kind in sorted(events):
        if kind < 2:
            label = ('RESTART' if active else 'START') if kind == 0 else 'STOP'
            if kind == 0 or active:
                yield i,i,label
            active, first, group = kind == 0, True, []
        elif active:
            group.append(i)
            if len(group) == 9:
                val = int(np.packbits(sda[group[:8]])[0])
                label = (f'Địa chỉ 0x{val>>1:02X} '+ ('R' if val&1 else 'W')) if first else f'0x{val:02X}'
                yield group[0],i,label + (' · NACK' if sda[i] else ' · ACK')
                group,first = [],False


def pwm(bits):
    period, high, rise = cycles(bits)
    for s,p,h in zip(rise,period,high):
        yield s,s+p,f'{RATE/p:,.1f} Hz · {100*h/p:.2f} %'


def demo_words():
    idx = np.arange(COUNT)
    lines = np.zeros((16,COUNT), dtype=np.uint16)
    lines[0] = idx % 270 < 90
    lines[1] = (idx-27) % 270 < 90
    lines[2] = 1
    for j,byte in enumerate(b'TANG'):
        s = 350+j*2800
        for k,v in enumerate([0]+[(byte>>i)&1 for i in range(8)]+[1]):
            lines[2, s+round(k*RATE/115200):s+round((k+1)*RATE/115200)] = v
    lines[6] = 1
    for j,(a,b) in enumerate([(0x9f,0x42),(0xa5,0x3c)]):
        s = 1400+j*2600
        lines[6,s-20:s+8*120+10] = 0
        for i in range(8):
            t = s+i*120
            lines[3,t+60:t+120] = 1
            lines[4,t:t+120] = (a>>(7-i))&1
            lines[5,t:t+120] = (b>>(7-i))&1
    lines[7:9] = 1
    t = 2100
    lines[7,t:t+60] = 0
    t += 60
    for byte in (0xa0,0x34):
        for level in [(byte>>i)&1 for i in range(7,-1,-1)]+[0]:
            lines[8,t:t+135] = 0
            lines[7,t:t+270] = level
            t += 270
    lines[8,t:t+135] = 0
    lines[7,t:t+220] = 0
    for i in range(9,16):
        lines[i] = (idx >> (i-5)) & 1
    return np.bitwise_or.reduce(lines << np.arange(16,dtype=np.uint16)[:,None], axis=0)
