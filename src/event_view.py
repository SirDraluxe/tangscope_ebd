"""Represent decoded bytes alongside protocol-specific context."""
import re

CONTROL='NUL SOH STX ETX EOT ENQ ACK BEL BS HT LF VT FF CR SO SI DLE DC1 DC2 DC3 DC4 NAK SYN ETB CAN EM SUB ESC FS GS RS US'.split()


def ascii_byte(value):
    if value<32: return '<'+CONTROL[value]+'>'
    if value==32: return '<SP>'
    if value==127: return '<DEL>'
    return chr(value) if value<127 else '—'


def columns(protocol,event):
    if protocol=='PWM': return '—','OK'
    if 'thiếu' in event: return '—','INCOMPLETE'
    values=[int(s,16) for s in re.findall(r'0x([0-9A-Fa-f]{2})',event)]
    if protocol=='SPI':
        return ' · '.join(k+' '+ascii_byte(v) for k,v in zip(('MOSI','MISO'),values)), 'OK'
    if protocol=='I²C':
        ascii_text=ascii_byte(values[0]) if values and not event.startswith('Địa chỉ') else '—'
        return ascii_text, 'NACK' if 'NACK' in event else 'ACK' if 'ACK' in event else 'INFO'
    errors=[name for name in ('parity','stop') if name in event]
    return (ascii_byte(values[0]) if values else '—'), ('ERROR · '+', '.join(errors) if errors else 'OK')
