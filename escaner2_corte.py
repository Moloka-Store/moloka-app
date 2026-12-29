# -*- coding: utf-8 -*-
"""ESCANER 2 · QUE ES UN CORTE DEL SERVIDOR DEL PROVEEDOR (29-dic-2026).

POR QUE. GitHub manda un correo por cada run en rojo, y las lecturas horarias salian en rojo tambien cuando el servidor
del proveedor se cortaba un momento y a la hora siguiente iba bien (HEO: 25 lecturas de 311 en 30 dias). Fernando, 29-dic-2026:
un corte del proveedor avisa solo al segundo fallo seguido, y un fallo nuestro, siempre al primero. Lo primero ya lo hace
el vigilante (centinela_escaner.py, por Telegram): cuenta en la base las lecturas previstas perdidas. Asi que en un
corte la pasada se cierra 'fallida' con su motivo, como siempre, y lo unico que cambia es que el run sale en VERDE (y en TCG,
que ademas mandaba un Telegram propio a la primera, que ese ya no sale).

QUE ES UN CORTE: el proveedor no contesta o corta a medias. Tiempo agotado, conexion que no se abre o se cae (tambien el
error 92 de curl, un flujo HTTP/2 mal cerrado) y HTTP 5xx.
QUE NO LO ES, y sigue en ROJO: todo lo demas. Ante la duda, rojo: un certificado que no valida, un 4xx, una respuesta que no
se entiende y cualquier error que no este aqui por su tipo o su codigo.

🔑 SE DECIDE POR EL TIPO O EL CODIGO DEL ERROR Y POR DONDE SALTA, nunca por su texto. La marca se pone SOLO en la llamada al
   proveedor (`llamada_al_proveedor`, o `marcar` donde se mira su codigo HTTP): un 5xx o un tiempo agotado de NUESTRA base
   no pasa por ahi y sigue en rojo.
🔒 La marca no cambia el tipo ni el texto del error: `disp_pasada.motivo` es el de siempre.
🔒 El Escaneo PRO (las pasadas con `guarda`) no la mira: quien lo lanza se entera del fallo como siempre.
🔴 REPO PUBLICO: este modulo solo imprime una linea de texto fijo.
"""
import contextlib
import sys

# Los codigos de curl que son «no contesta» o «corta a medias». Fuera, a proposito, los de TLS (35, 60…), los de URL y los
# de proxy: esos no se arreglan solos.
CURL = frozenset({
    6,   # no resuelve el nombre
    7,   # no conecta
    16,  # error de la capa HTTP/2
    18,  # llego menos de lo anunciado
    28,  # tiempo agotado
    52,  # no contesto nada
    55,  # fallo al enviar
    56,  # fallo al recibir (conexion cortada)
    92,  # flujo HTTP/2 mal cerrado (INTERNAL_ERROR)
})
_MARCA = 'corte_del_proveedor'


def _clases(modulo, *nombres):
    """Las clases de una libreria SOLO si ya esta cargada: un error suyo no puede existir sin ella (y no todos los
    workflows instalan las dos)."""
    m = sys.modules.get(modulo)
    return tuple(c for c in (getattr(m, n, None) for n in nombres) if isinstance(c, type))


def http(codigo):
    """True si el codigo HTTP es un fallo del servidor (5xx)."""
    return isinstance(codigo, int) and not isinstance(codigo, bool) and 500 <= codigo <= 599


def de_red(ex):
    """True si `ex` es de requests o de curl_cffi y dice que el servidor no contesta o corta a medias."""
    if isinstance(ex, _clases('curl_cffi.curl', 'CurlError')):
        return getattr(ex, 'code', None) in CURL
    # En requests, un certificado malo y un proxy tambien son ConnectionError: fuera.
    if isinstance(ex, _clases('requests.exceptions', 'SSLError', 'ProxyError')):
        return False
    return isinstance(ex, _clases('requests.exceptions', 'Timeout', 'ConnectionError', 'ChunkedEncodingError'))


def marcar(ex, si=True):
    """`ex`, marcado como corte del proveedor si `si`. Para usar en el propio `raise`."""
    if si:
        setattr(ex, _MARCA, True)
    return ex


def es(ex):
    """True si el error se marco como corte del proveedor."""
    return getattr(ex, _MARCA, False) is True


@contextlib.contextmanager
def llamada_al_proveedor():
    """Alrededor de lo que habla con el proveedor, y de nada mas: un fallo de red de ahi dentro queda marcado."""
    try:
        yield
    except Exception as ex:
        marcar(ex, de_red(ex))
        raise


def sin_rojo(proveedor, pasada):
    """La linea que se busca en el registro, y el codigo de salida: 0. 🔒 Se llama con la pasada YA cerrada en la base."""
    print(f"CORTE_DEL_PROVEEDOR: el servidor de {proveedor} no ha contestado o ha cortado a medias; pasada {pasada} "
          f"cerrada «fallida», nada aplicado; sin rojo, lo vigila el centinela.", flush=True)
    return 0
