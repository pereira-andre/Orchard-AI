"""Ditado português. PCM mono 16 kHz, apenas em memória durante o pedido."""
import base64
import ctypes as c
import json
import os
from pathlib import Path
import sys
import threading

_lock = threading.Lock()


def decode(raw):
    home = Path(sys._MEIPASS) / 'speech' if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1] / 'build/desktop/speech'
    with _lock:
        if os.name == 'nt':
            with os.add_dll_directory(str(home)):
                v = c.CDLL(str(home / 'libvosk.dll'))
        else:
            v = c.CDLL(str(home / 'libvosk.so'))
        p = c.c_void_p
        for name, result, args in (
            ('set_log_level',None,[c.c_int]),
            ('model_new',p,[c.c_char_p]),('model_free',None,[p]),
            ('recognizer_new',p,[p,c.c_float]),('recognizer_free',None,[p]),
            ('recognizer_accept_waveform',c.c_int,[p,c.c_char_p,c.c_int]),
            ('recognizer_result',c.c_char_p,[p]),('recognizer_final_result',c.c_char_p,[p])):
            fn = getattr(v,'vosk_'+name)
            fn.argtypes, fn.restype = args,result
        v.vosk_set_log_level(-1)
        model = v.vosk_model_new(str(home / 'pt').encode('utf-8'))
        if not model:
            raise ValueError('Não foi possível carregar o modelo de ditado.')
        try:
            rec = v.vosk_recognizer_new(model,16000)
            if not rec:
                raise ValueError('Não foi possível iniciar o ditado.')
            try:
                parts = []
                for i in range(0,len(raw),8000):
                    packet = raw[i:i+8000]
                    status = v.vosk_recognizer_accept_waveform(rec,packet,len(packet))
                    if status<0:
                        raise ValueError('A gravação não pôde ser lida.')
                    if status:
                        parts.append(json.loads(v.vosk_recognizer_result(rec))['text'])
                parts.append(json.loads(v.vosk_recognizer_final_result(rec))['text'])
                return ' '.join(filter(None,parts)).strip()
            finally:
                v.vosk_recognizer_free(rec)
        finally:
            v.vosk_model_free(model)


def transcribe(data):
    if not isinstance(data,str) or len(data)>1300000:
        raise ValueError('A gravação ultrapassa o limite do ditado.')
    raw = base64.b64decode(data,validate=True)
    if not raw or len(raw)%2:
        raise ValueError('Gravação incompleta.')
    text = decode(raw)
    if not text:
        raise ValueError('Não consegui perceber o ditado. Tenta novamente.')
    return text
