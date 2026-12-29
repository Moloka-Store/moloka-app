# -*- coding: utf-8 -*-
"""Banco de escaner2_corte.py (29-dic-2026): que es un corte del servidor del proveedor, con requests y curl_cffi DE VERDAD contra
un servidor en 127.0.0.1 que se porta mal. SIN RED DE FUERA, SIN SECRETOS Y SIN BASE.

Los bancos de cada proveedor usan librerias de mentira (el CI no instala las dos); este comprueba que las de verdad lanzan lo que
`escaner2_corte` espera: no contesta, cierra sin contestar, corta a medias y no hay nadie escuchando → corte; un certificado que no
valida, una URL mala, demasiadas redirecciones y los errores de la base (httpx, postgrest) → no. Y que la marca solo se pone dentro
de `llamada_al_proveedor`, sin cambiar ni el tipo ni el texto del error."""
import contextlib
import io
import socket
import sys
import threading
import time

import httpx
import requests
from curl_cffi import requests as cr
from curl_cffi.requests import exceptions as cx
from postgrest.exceptions import APIError

import escaner2_corte as corte
import escaner2_corte_banco as cb

fallos = []


def eq(nombre, obtenido, esperado):
    ok = obtenido == esperado
    if not ok:
        fallos.append(nombre)
    print(('OK ' if ok else 'XX ') + nombre + ('' if ok else '   got=%r exp=%r' % (obtenido, esperado)))


# ── El servidor que se porta mal ──────────────────────────────────────────────────────────
def servidor(portarse):
    """La URL de un servidor que con cada conexion hace `portarse(conexion)`."""
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    s.listen(8)

    def atender():
        while True:
            c, _ = s.accept()
            threading.Thread(target=portarse, args=(c,), daemon=True).start()
    threading.Thread(target=atender, daemon=True).start()
    return 'http://127.0.0.1:%d/' % s.getsockname()[1]


def calla(c):
    c.recv(65536)
    time.sleep(5)
    c.close()


def cierra(c):
    c.recv(65536)
    c.close()


def corta_a_medias(c):
    c.recv(65536)
    c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\nsolo un trozo')
    c.close()


def corta_a_trozos(c):
    c.recv(65536)
    c.sendall(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n400\r\nsolo un trozo')
    c.close()


def da_vueltas(c):
    c.recv(65536)
    c.sendall(b'HTTP/1.1 302 Found\r\nLocation: /\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
    c.close()


def nadie():
    """Una direccion donde no escucha nadie."""
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    puerto = s.getsockname()[1]
    s.close()
    return 'http://127.0.0.1:%d/' % puerto


def tls_malo(c):
    """Contesta en claro a quien pide TLS: la conexion segura no se abre."""
    c.recv(65536)
    c.sendall(b'HTTP/1.1 400 Bad Request\r\n\r\n')
    c.close()


def error_de(pedir, url):
    try:
        with corte.llamada_al_proveedor():
            pedir(url)
    except Exception as ex:  # noqa: BLE001
        return ex
    return None


LIBRERIAS = {
    'requests': lambda url: requests.get(url, timeout=0.7),
    'curl_cffi': lambda url: cr.Session(impersonate='chrome120', verify=False).get(url, timeout=0.7),
}
CASOS = [
    ('no contesta', servidor(calla), True),
    ('cierra sin contestar', servidor(cierra), True),
    ('corta a medias (Content-Length)', servidor(corta_a_medias), True),
    ('corta a medias (a trozos)', servidor(corta_a_trozos), True),
    ('no hay nadie escuchando', nadie(), True),
    ('TLS que no se abre', servidor(tls_malo).replace('http:', 'https:'), False),
    ('da vueltas sin fin', servidor(da_vueltas), False),
    ('una URL que no vale', 'noexiste://x/', False),
]
for lib, pedir in LIBRERIAS.items():
    for nombre, url, es in CASOS:
        ex = error_de(pedir, url)
        eq('%s de verdad, %s: %s [%s, código %s]' % (lib, nombre, 'corte' if es else 'NO es corte', type(ex).__name__,
                                                   getattr(ex, 'code', '—')), (ex is not None, corte.es(ex)), (True, es))

# ── Por código, con la clase de verdad que curl_cffi lanza para cada uno ─────────────────────────────────────────────
for codigo, es in ((92, True), (16, True), (18, True), (28, True), (52, True), (55, True), (56, True), (6, True), (7, True),
                   (60, False), (35, False), (3, False), (47, False), (0, False), (23, False), (5, False), (97, False)):
    clase = cx.code2error(codigo, '')
    eq('curl %d (%s): %s' % (codigo, clase.__name__, 'corte' if es else 'no'), corte.de_red(clase('x', codigo)), es)
for clase, es in ((requests.exceptions.ConnectTimeout, True), (requests.exceptions.ReadTimeout, True),
                  (requests.exceptions.ConnectionError, True), (requests.exceptions.ChunkedEncodingError, True),
                  (requests.exceptions.SSLError, False), (requests.exceptions.ProxyError, False),
                  (requests.exceptions.HTTPError, False), (requests.exceptions.ContentDecodingError, False),
                  (requests.exceptions.JSONDecodeError, False)):
    ex = clase('x', '', 0) if clase is requests.exceptions.JSONDecodeError else clase('x')
    eq('requests %s: %s' % (clase.__name__, 'corte' if es else 'no'), corte.de_red(ex), es)

# ── Lo que no es del proveedor ────────────────────────────────────────────────────────────
for ex in (httpx.ReadTimeout('timed out'), httpx.ConnectError('x'), APIError({'message': 'x', 'code': '503'}),
           RuntimeError('curl: (92) INTERNAL_ERROR 502 timeout'), TimeoutError('timed out'), ValueError('x'), KeyError('x')):
    eq('%s no es un corte, ni con las palabras de uno' % type(ex).__name__, corte.de_red(ex), False)
eq('códigos HTTP: solo los 5xx', [c for c in (0, 200, 302, 400, 401, 403, 404, 429, 499, 500, 502, 503, 504, 525, 599, 600, None, True, '502')
                                  if corte.http(c)], [500, 502, 503, 504, 525, 599])

# ── La marca: por donde salta, sin cambiar el error ───────────────────────────────────────
fuera = requests.exceptions.ReadTimeout('Read timed out')
eq('🔴 un tiempo agotado FUERA de la llamada al proveedor no lleva la marca', corte.es(fuera), False)
dentro = requests.exceptions.ReadTimeout('Read timed out')


def lanza(_url):
    raise dentro


ex = error_de(lanza, '')
eq('dentro, la lleva, y es EL MISMO error, con su tipo y su texto', (ex is dentro, corte.es(ex), f'{type(ex).__name__}: {ex}'),
   (True, True, 'ReadTimeout: Read timed out'))
eq('marcar(…, False) no marca', corte.es(corte.marcar(ValueError('x'), False)), False)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    codigo = corte.sin_rojo('HEO', 'P-1')
eq('la línea del registro, de texto fijo, y código 0', (codigo, salida.getvalue()),
   (0, 'CORTE_DEL_PROVEEDOR: el servidor de HEO no ha contestado o ha cortado a medias; pasada P-1 cerrada «fallida», nada '
       'aplicado; sin rojo, lo vigila el centinela.\n'))

# ── Las librerías de mentira de los otros bancos dicen lo mismo que las de verdad ────────────────────────────────────
for nombre in ('ConnectionError', 'SSLError', 'ProxyError', 'Timeout', 'ReadTimeout', 'ChunkedEncodingError'):
    with cb.librerias():
        mentira = corte.de_red(getattr(cb.REQ, nombre)('x'))
    eq('requests de mentira, %s: lo mismo que la de verdad' % nombre, mentira,
       corte.de_red(getattr(requests.exceptions, nombre)('x')))

# ── La mitad roja ─────────────────────────────────────────────────────────────────────────
guardado = corte.CURL
corte.CURL = frozenset()
eq('🔴 sin los códigos de curl, el 92 deja de ser un corte (el banco lo vería)', corte.de_red(cx.HTTPError('x', 92)), False)
corte.CURL = guardado

print()
if fallos:
    print('ROJO: %d comprobación(es) fallida(s):' % len(fallos))
    for f in fallos:
        print('  - ' + f)
    sys.exit(1)
print('VERDE: todas las comprobaciones pasan.')
