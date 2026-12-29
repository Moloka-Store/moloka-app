# -*- coding: utf-8 -*-
"""SOLO PARA LOS BANCOS (29-dic-2026): lo que comparten los casos de «un corte del proveedor no sale en rojo». No lo importa
ningun programa. Aqui las librerias de red son de mentira (el CI de Python no instala requests ni curl_cffi) con la jerarquia
de las de verdad; que `escaner2_corte` acierte con las DE VERDAD lo prueba test_escaner2_corte.py."""
import contextlib
import os
import sys
import tempfile
import types

REQ = types.ModuleType('requests.exceptions')
CURL = types.ModuleType('curl_cffi.curl')


class _RequestException(OSError):
    pass


class _ConnectionError(_RequestException):
    pass


class _CurlError(Exception):
    def __init__(self, msg, code=0):
        super().__init__(msg)
        self.code = code


REQ.RequestException, REQ.ConnectionError = _RequestException, _ConnectionError
REQ.SSLError = type('SSLError', (_ConnectionError,), {})
REQ.ProxyError = type('ProxyError', (_ConnectionError,), {})
REQ.Timeout = type('Timeout', (_RequestException,), {})
REQ.ReadTimeout = type('ReadTimeout', (REQ.Timeout,), {})
REQ.ChunkedEncodingError = type('ChunkedEncodingError', (_RequestException,), {})
_ConnectionError.__name__ = 'ConnectionError'
_CurlError.__name__ = 'CurlError'
CURL.CurlError = _CurlError
CURL.HTTPError = type('HTTPError', (_CurlError,), {})
CURL.Timeout = type('Timeout', (_CurlError,), {})


@contextlib.contextmanager
def librerias():
    """Las dos librerias, «cargadas»."""
    nuevos = {'requests.exceptions': REQ, 'curl_cffi.curl': CURL}
    antes = {k: sys.modules.get(k) for k in nuevos}
    sys.modules.update(nuevos)
    try:
        yield
    finally:
        for k, v in antes.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def falla(base, tabla, accion, error, si=None):
    """`base`, pero `accion` (insert, update, select…) sobre `tabla` lanza `error`; con `si`, solo si lo cumplen sus datos."""
    de_verdad = base.table

    def table(nombre):
        q = de_verdad(nombre)
        if nombre == tabla:
            hacer = getattr(q, accion)

            def con_fallo(*a, **k):
                if si is None or si(*a):
                    raise error
                return hacer(*a, **k)
            setattr(q, accion, con_fallo)
        return q
    base.table = table
    return base


def no_se_cierra(base):
    """La base no deja cerrar la pasada."""
    return falla(base, 'disp_pasada', 'update', RuntimeError('la base de mentira no cierra'),
                 si=lambda d: d.get('estado') == 'fallida')


def errores_de_la_base():
    """Un 503 y un tiempo agotado de NUESTRA base (y uno con el mismo tipo que los del proveedor): nunca son un corte suyo."""
    import httpx
    from postgrest.exceptions import APIError
    return [('la base responde 503', APIError({'message': 'upstream', 'code': '503', 'hint': None, 'details': None})),
            ('la base agota el tiempo', httpx.ReadTimeout('timed out')),
            ('un tiempo agotado de requests fuera de la llamada al proveedor', REQ.ReadTimeout('timed out'))]


def mutantes(programa, lista, casos, decir):
    """`lista`: (nombre, antes, despues, el caso que tiene que caer). Corre `casos(ruta, decir)` con cada mutante."""
    fuente = open(programa, encoding='utf-8').read()
    with tempfile.TemporaryDirectory() as tmp:
        for i, (nombre, antes, despues, cae) in enumerate(lista):
            assert fuente.count(antes) >= 1, 'el ancla del mutante «%s» no esta' % nombre
            d = os.path.join(tmp, 'c%d' % i)
            os.makedirs(d)
            ruta = os.path.join(d, os.path.basename(programa))
            with open(ruta, 'w', encoding='utf-8', newline='') as f:
                f.write(fuente.replace(antes, despues))
            rotos = []
            casos(ruta, lambda n, o, e: rotos.append(n) if o != e else None)
            decir('(CP) 🔴 con el mutante «%s» cae «%s»' % (nombre, cae), [n for n in rotos if cae in n] != [], True)
