import base64
import csv
import json
from pathlib import Path
import numpy as np
from protocol import DATA, Frame, Parser, SIZE, COUNT, RATE


def save_project(path, frame, config):
    obj = {'format':'TangScope','version':1,'frame':base64.b64encode(frame.pack()).decode(),'settings':config}
    Path(path).write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')


def open_capture(path):
    p = Path(path)
    if p.suffix.lower() == '.bin':
        if p.stat().st_size != SIZE:
            raise ValueError('BIN phải có đúng 32.768 byte.')
        return Frame(DATA,payload=p.read_bytes()),{}
    if p.stat().st_size > 2_000_000:
        raise ValueError('Tệp dự án quá lớn.')
    obj = json.loads(p.read_text(encoding='utf8'))
    if not isinstance(obj,dict) or obj.get('format') != 'TangScope' or obj.get('version') != 1:
        raise ValueError('Sai định dạng dự án.')
    raw = base64.b64decode(obj['frame'],validate=True)
    frames = Parser().feed(raw)
    if len(raw) != SIZE+32 or len(frames)!=1 or frames[0].kind != DATA:
        raise ValueError('Bản ghi không hợp lệ.')
    return frames[0],obj['settings']


def export_file(path,frame,fmt):
    words = frame.samples()
    if fmt == 'BIN':
        Path(path).write_bytes(frame.payload)
    elif fmt == 'CSV':
        with open(path,'w',encoding='utf8',newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['sample','time_s',*[f'CH{i}' for i in range(16)]])
            for i,w in enumerate(words.tolist()):
                writer.writerow([i,format(i/RATE,'.12g'),*[(w>>j)&1 for j in range(16)]])
    else:
        with open(path,'w',encoding='ascii') as f:
            f.write('$timescale 1 ps $end\n$scope module TangScope $end\n')
            for j in range(16):
                f.write(f'$var wire 1 {chr(65+j)} CH{j} $end\n')
            f.write('$upscope $end\n$enddefinitions $end\n')
            prev = 0
            for i,w in enumerate(words.tolist()):
                change = prev^w if i else 65535
                if change:
                    f.write(f'#{round(i*1e12/RATE)}\n')
                    while change:
                        b = change & -change
                        f.write(f'{int(bool(w&b))}{chr(64+b.bit_length())}\n')
                        change ^= b
                prev=w
            f.write(f'#{round(COUNT*1e12/RATE)}\n')
