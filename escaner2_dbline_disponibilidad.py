#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ESCANER 2 · LA PASADA DE DISPONIBILIDAD DE DBLINE (encargo DB2-A, 09-oct-2026).

La lanza escaner2-dbline-disponibilidad.yml, HOY SOLO A MANO. El esqueleto es el de escaner2_ociostock_disponibilidad.py,
con la descarga de DBLine y las reglas de escaner2_dbline.py.

🔴 DEPENDE DE LA MIGRACION 20261009190000_disp_dbline_en_sombra.sql DE LA V2 (encargo DB2-B; se aplica antes de
   fusionar esto): `fin_oferta` en `disp_lectura` y `disp_estado`, `huella_contenido` en `disp_pasada` y la fila DBLINE
   de `disp_parametros`. Sin ella, sale en ROJO al leer los parametros (no hay minimo) o al subir las filas, y la
   pasada queda 'fallida'.

QUE HACE, EN ORDEN:
  1. abre una pasada en `disp_pasada` (proveedor DBLINE, 'leyendo', con el id del run) y lee los minimos de
     filas y de disponibles (`disp_parametros.crudo_minimo` y `disponibles_minimo`; si falta uno, 'fallida' sin bajar
     nada) y la huella de contenido de la ultima pasada APLICADA;
  2. baja el catalogo con `descargar_dbline.descargar_catalogo_dbline(verificar=CADENA_DBLINE)` (el mismo que usa el
     director viejo, pero VALIDANDO el certificado contra la cadena GoDaddy de certificados/dbline_cadena.pem; el
     viejo sigue sin validar), con su salida TRAGADA: desde DB2-B ese modulo solo imprime codigos y bytes, pero al
     registro de la pasada no llega nada suyo igualmente;
  3. lee con escaner2_dbline.convertir (la fecha de «hoy», la de Madrid): si no se entiende → 'fallida' con recuentos;
     filas por debajo del minimo o disponibles por debajo del suyo, los de la base → 'rechazada_vaciado';
  4. «AL DIA» POR CONTENIDO: si la huella de contenido es la de la ultima pasada aplicada → 'rechazada' «al día» y
     VERDE (DBLINE_AL_DIA). El md5 del fichero cambia en cada descarga (la hora va pegada a las fechas) y no sirve;
  5. sube las filas a `disp_lectura` en lotes de 500, deja los recuentos y llama a `disp_aplicar_pasada`; lo que vale
     es lo que relee de la base;
  6. SEMANA DE MEDICION (encargo DB2-B): aplicada la pasada, lee sus filas de `disp_cambio` (tipo y marca, de 1.000 en
     1.000) e imprime para Funko, Pyramid y el total cuantas entran, vuelven, salen, pasan a disponible, pasan a agotado
     y cambian de precio EN ESA PASADA. El total tiene que cuadrar con los n_* de `disp_pasada`; si no cuadra o no se
     puede leer, ROJO (la pasada queda aplicada).
  7. 🆕 (encargo DB6, 10-oct-2026) LAS NOVEDADES DE FUNKO Y PYRAMID: con la pasada APLICADA (no «al día», no rechazada),
     como paso aparte, `escaner2_novedades.novedades_tras_la_pasada(proveedor='DBLINE')`, como OcioStock: la seleccion
     en la base (nov_seleccionar_pasada, con nov_parametros.marcas de DBLINE) y su valoracion (Keepa con KEEPA_API_KEY;
     el Excel, si hay un COMPRAR, y el Telegram con TELEGRAM_TOKEN/TELEGRAM_CHAT_ID). Corre aunque la medicion del
     paso 6 salga en rojo (la pasada ya esta aplicada). Si falla, la pasada sigue aplicada y el run sale en ROJO al
     final; el vigia de las marcas (algo que se parece a Funko o a Pyramid sin serlo), tambien ROJO. Con el interruptor
     apagado (nov_parametros.valorar de DBLINE), cero llamadas a Keepa.

🆕 UN CORTE DEL SERVIDOR DE DBLINE NO SALE EN ROJO (29-dic-2026; que cuenta como corte, en escaner2_corte.py): si la
   descarga agota el tiempo, se corta (tambien el error 92 de curl) o responde 5xx, la pasada queda 'fallida' con su motivo,
   como siempre, y el run sale en VERDE (CORTE_DEL_PROVEEDOR); si se repite, avisa el vigilante (centinela_escaner.py). Todo
   lo demas (login rechazado, certificado, fichero que no se entiende, la base…), en ROJO a la primera, y con la `guarda` del
   Escaneo PRO nada cambia.

🔴 REPO PUBLICO: SOLO estados y recuentos. NUNCA la respuesta de DBLine, una URL, cabeceras, precios, nombres,
   codigos o EAN, ni el texto de un error (al registro, solo su tipo; el detalle, limpio, a `disp_pasada.motivo`). Lo
   comprueba test_escaner2_dbline_disponibilidad.py ejecutando el programa con una descarga y una base de mentira.
   Si la fila 1 o la cabecera no se entienden (encargo DB2-B): al registro, su FORMA (letras → a, cifras → 9); a
   `disp_pasada.motivo` (privada), además su texto real recortado a 80 caracteres. Nunca la fila 2.
🔑 EL INTERRUPTOR (`disp_fuente`, que decide si Reponer y el Trackeador leen DBLine de esta foto o de la memoria del
   director viejo) no lo lee ni lo toca este programa: lo pulsa Fernando en la base (encargo DB6).
🔒 SOLO TOCA `disp_pasada`, `disp_lectura`, la funcion `disp_aplicar_pasada`, y LEE `disp_parametros` y `disp_cambio`.
   (Encargo DB6) Las novedades van por escaner2_novedades.py (nov_*, Keepa, el Excel y el Telegram), con su registro
   DISCRETO (`imprimir_discreto`: ni EAN, ni ASIN, ni el texto de un error, que queda en nov_pasada.valoracion_motivo).
🔒 SIN LOS SECRETOS (DBLINE_USER/DBLINE_PASS y la base), NO SE CORRE: aborta antes de abrir ninguna pasada.

Uso:  python escaner2_dbline_disponibilidad.py            (la pasada)
      python escaner2_dbline_disponibilidad.py --rescate  (ultimo paso del workflow si el run fallo)
"""
import contextlib
import io
import os
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import escaner2_corte as corte

PROVEEDOR = 'DBLINE'
LOTE = 500
PAGINA = 1000  # PostgREST devuelve como mucho 1.000 filas por consulta
_RE_HEX = re.compile(r'[0-9a-fA-F]{24,}')
_RE_URL = re.compile(r'https?://\S+')


def abortar(motivo):
    """Un run que no hace su trabajo sale en ROJO. `motivo` es SIEMPRE un texto escrito por este programa."""
    print(f"DBLINE_NO_EJECUTADA: {motivo}")
    sys.exit(1)


class Rechazo(Exception):
    """La pasada no se aplica: `estado` y un `motivo` escrito por este programa (estados y recuentos), que va al
    registro. `motivo_base`, si lo hay, es el que se guarda en disp_pasada.motivo (puede llevar el texto real de la
    fila que falla: la base es privada)."""

    def __init__(self, estado, motivo, motivo_base=None):
        super().__init__(motivo)
        self.estado, self.motivo = estado, motivo
        self.motivo_base = motivo_base or motivo


class AlDia(Rechazo):
    def __init__(self, pasada_aplicada):
        super().__init__('rechazada', f'al día: el contenido es el mismo que el de la pasada aplicada {pasada_aplicada}; '
                                      f'nada nuevo')
        self.pasada_aplicada = pasada_aplicada


def _ahora():
    return datetime.now(timezone.utc).isoformat()


def hoy_madrid():
    return datetime.now(ZoneInfo('Europe/Madrid')).date()


def limpio(texto, secretos=()):
    """El texto de un error sin URLs, sin los secretos y sin cadenas hexadecimales largas."""
    t = str(texto)
    for s in secretos:
        if s:
            t = t.replace(s, '<secreto>')
    return _RE_HEX.sub('<hex>', _RE_URL.sub('<url>', t))


def bajar():
    """Los bytes del catalogo, con descargar_dbline VALIDANDO el certificado (su cadena GoDaddy) y su salida tragada."""
    import descargar_dbline
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return descargar_dbline.descargar_catalogo_dbline(verificar=descargar_dbline.CADENA_DBLINE)


def corte_por_codigos(ex):
    """True si lo bajado no era un .xlsx porque el servidor de DBLine respondio 5xx: en el login, o en la ultima respuesta (la
    que tenia que traer el fichero) con un login sin señal de rechazo. Con un 4xx por medio, no: puede ser la clave.
    `ex.codigos` lo pone descargar_dbline.py; un error sin el, no es un corte."""
    c = getattr(ex, 'codigos', None)
    if not c or any(400 <= x < 500 for x in (c['home'], c['login'], c['fichero'])):
        return False
    return corte.http(c['login']) or (not c['login_ko'] and corte.http(c['fichero']))


def cambios_de_la_pasada(sb, pid):
    """Las filas (tipo, marca) de disp_cambio de ESTA pasada, de PAGINA en PAGINA y en orden fijo."""
    filas, desde = [], 0
    while True:
        lote = (sb.table('disp_cambio').select('tipo, marca').eq('pasada_id', pid).order('id')
                  .range(desde, desde + PAGINA - 1).execute().data or [])
        filas.extend(lote)
        if len(lote) < PAGINA:
            return filas
        desde += PAGINA


def medir(sb, pid, fila):
    """La semana de medicion: los cambios de ESTA pasada por marca, al registro (solo recuentos). True si cuadran con
    los n_* de disp_pasada."""
    import escaner2_dbline as db
    r = db.recuentos_cambios(cambios_de_la_pasada(sb, pid))
    for clave, nombre in (('funko', 'Funko'), ('pyramid', 'Pyramid'), ('total', 'Total')):
        x = r[clave]
        print(f">>> MEDICIÓN {nombre}: entran {x['entran']} · vuelven {x['vuelven']} · salen {x['salen']} · a disponible "
              f"{x['a_disponible']} · a agotado {x['a_agotado']} · cambian de precio {x['cambio_precio']}", flush=True)
    columnas = (('entran', 'n_entran'), ('vuelven', 'n_vuelven'), ('salen', 'n_salen'),
                ('a_disponible', 'n_a_disponible'), ('a_agotado', 'n_a_agotado'), ('cambio_precio', 'n_cambio_precio'))
    descuadre = [f"{k} {r['total'][k]} ≠ {col} {fila.get(col)}" for k, col in columnas
                 if r['total'][k] != (fila.get(col) or 0)]
    if descuadre:
        print(f"DBLINE_SIN_RECUENTOS: la pasada {pid} está APLICADA, pero los cambios leídos no cuadran con "
              f"disp_pasada: {' · '.join(descuadre)}", flush=True)
        return False
    if fila.get('primera'):
        print(">>> MEDICIÓN: primera pasada, la foto nace y no cuenta cambios.", flush=True)
    return True


def _cerrar(sb, pasada, estado, motivo, extra=None):
    sb.table('disp_lectura').delete().eq('pasada_id', pasada).execute()
    datos = dict(extra or {}, estado=estado, motivo=motivo[:1000], terminada_en=_ahora())
    sb.table('disp_pasada').update(datos).eq('id', pasada).eq('estado', 'leyendo').execute()


def _minimo(par, col):
    v = par.get(col)
    if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
        raise Rechazo('fallida', f'sin mínimo: disp_parametros no da un {col} válido para DBLINE; no se baja nada')
    return v


def pasada(sb, run_id, hoy):
    """La pasada entera. Devuelve el codigo de salida del programa."""
    codigo, pid, fila = aplicar(sb, run_id, hoy)
    if fila is None or fila.get('estado') != 'aplicada':
        return codigo
    return tras_aplicar(sb, pid, fila, run_id)


def aplicar(sb, run_id, hoy, guarda=None):
    """(Encargo PD, 27-nov-2026: lo que era la primera parte de `pasada`, sin cambiar nada) Abre la pasada, baja, lee,
    aplica y relee. Devuelve (codigo, pid, fila): `fila`, la de disp_pasada tras aplicar (None si no ha llegado a
    llamar a la funcion). `guarda`: la del Escaneo PRO (escaner2_pro_en_directo.GuardaPro), o None en la horaria."""
    import escaner2_dbline as db

    abrir = {'proveedor': PROVEEDOR, 'estado': 'leyendo', 'run_id': int(run_id) if run_id.isdigit() else None}
    pid = sb.table('disp_pasada').insert(abrir).execute().data[0]['id']
    print(f">>> Pasada de disponibilidad de DBLine {pid} abierta (leyendo).", flush=True)
    rec = None
    try:
        par = (sb.table('disp_parametros').select('crudo_minimo, disponibles_minimo').eq('proveedor', PROVEEDOR)
                 .execute().data or [{}])[0]
        minimo, minimo_disp = _minimo(par, 'crudo_minimo'), _minimo(par, 'disponibles_minimo')
        ult = (sb.table('disp_pasada').select('id, huella_contenido').eq('proveedor', PROVEEDOR).eq('estado', 'aplicada')
                 .order('creada_en', desc=True).limit(1).execute().data or [{}])

        try:
            with corte.llamada_al_proveedor():
                contenido = bajar()
        except RuntimeError as ex:
            raise corte.marcar(ex, corte_por_codigos(ex))
        md5, n_bytes = db.huella_fichero(contenido)
        sb.table('disp_pasada').update({'fichero_md5': md5, 'fichero_bytes': n_bytes}).eq('id', pid).execute()
        print(f">>> Fichero bajado: {n_bytes} bytes.", flush=True)

        try:
            lectura, c = db.convertir(contenido, hoy, min_filas=0, min_disponibles=0)
        except db.LecturaInvalida as ex:
            raise Rechazo('fallida', str(ex), ex.para_la_base()) from None
        n = c['n_crudo']
        rec = {'n_declarado': n, 'n_crudo': n, 'n_declarado_precios': n, 'n_precios': n,
               'n_declarado_disponibilidades': n, 'n_disponibilidades': n, 'n_sin_gtin': 0,
               'n_duplicados': 0, 'n_duplicados_precios': 0, 'n_duplicados_disponibilidades': 0,
               'huella_contenido': c['huella_contenido']}
        pm = c['por_marca']
        print(f">>> Leídas {c['n_leidas']} (disponibles {c['n_disponibles']}, agotados {c['n_agotados']}) · cabecera "
              f"{c['idioma_cabecera']} · catálogo del {c['fecha_catalogo']} · sin dato de stock "
              f"{c['n_sin_dato_disponibilidad']}, de precio {c['n_sin_dato_precio']} · preventa {c['n_preventa']} (con "
              f"stock {c['n_preventa_con_stock']}) · en oferta {c['n_en_oferta']}, promo caducada {c['n_promo_caducada']}, "
              f"promo más cara que el precio {c['n_promo_mas_cara']} · chase sueltos {c['n_chase_suelto']} · EAN de forma rara {c['n_ean_forma_rara']} (de 11 cifras a UPC "
              f"{c['n_ean_11_upc']}) · Funko {pm['funko']['filas']} (disponibles {pm['funko']['disponibles']}) · "
              f"Pyramid {pm['pyramid']['filas']} (disponibles {pm['pyramid']['disponibles']})", flush=True)
        if n < minimo:
            raise Rechazo('rechazada_vaciado', f'vaciado: {n} filas en el fichero, por debajo del mínimo {minimo}')
        if c['n_disponibles'] < minimo_disp:
            raise Rechazo('rechazada_vaciado', f"vaciado: {c['n_disponibles']} disponibles, por debajo del mínimo "
                                               f"{minimo_disp}")
        if ult[0].get('huella_contenido') == c['huella_contenido']:
            raise AlDia(ult[0].get('id'))
        print(">>> Contenido nuevo (la huella no es la de la última pasada aplicada): se sube.", flush=True)

        sb.table('disp_pasada').update(rec).eq('id', pid).execute()
        # `fecha_salida` no tiene columna en disp_lectura (no la pide nadie): fuera antes de subir.
        filas = [{k: v for k, v in f.items() if k != 'fecha_salida'} for f in lectura]
        for i in range(0, len(filas), LOTE):
            sb.table('disp_lectura').insert([dict(f, pasada_id=pid) for f in filas[i:i + LOTE]]).execute()
        sb.table('disp_pasada').update({
            'n_leidas': c['n_leidas'], 'n_disponibles': c['n_disponibles'], 'n_agotados': c['n_agotados'],
            'n_sin_dato_disponibilidad': c['n_sin_dato_disponibilidad'], 'n_sin_dato_precio': c['n_sin_dato_precio'],
        }).eq('id', pid).execute()
        sb.rpc('disp_aplicar_pasada', {'p_pasada': pid}).execute()
    except Rechazo as ex:
        if guarda:
            ex.estado, ex.motivo_base = guarda.sin_freno(ex.estado, ex.motivo_base)
        _cerrar(sb, pid, ex.estado, ex.motivo_base, rec)
        if isinstance(ex, AlDia):
            print(f"DBLINE_AL_DIA: el contenido es el de la pasada aplicada {ex.pasada_aplicada}; nada nuevo.", flush=True)
            print(">>> MEDICIÓN: al día, ningún cambio en esta pasada (Funko, Pyramid y total, 0).", flush=True)
            return 0, pid, None
        print(f"DBLINE_NO_APLICADA: pasada {pid} {ex.estado}: {ex.motivo}", flush=True)
        return 1, pid, None
    except Exception as ex:
        # 🔴 REPO PÚBLICO: el texto de un error puede llevar una URL, la respuesta de DBLine o una fila de la base.
        motivo_log = f'error inesperado ({type(ex).__name__}); el detalle queda en disp_pasada.motivo'
        cerrada = False
        try:
            _cerrar(sb, pid, 'fallida', limpio(f'{type(ex).__name__}: {ex}',
                                               (os.environ.get('DBLINE_USER'), os.environ.get('DBLINE_PASS'))), rec)
            cerrada = True
        except Exception as ex2:
            motivo_log += f'; tampoco se ha podido cerrar la pasada ({type(ex2).__name__})'
        print(f"DBLINE_NO_APLICADA: pasada {pid} fallida: {motivo_log}", flush=True)
        if cerrada and corte.es(ex) and not guarda:
            return corte.sin_rojo('DBLine', pid), pid, None
        return 1, pid, None

    fila = sb.table('disp_pasada').select('*').eq('id', pid).execute().data[0]
    if guarda:
        fila = guarda.tras_aplicar(pid, fila)
    print(">>> EN LA BASE: " + ' · '.join(f'{k} {fila.get(k)}' for k in (
        'estado', 'primera', 'caida_aceptada', 'n_crudo', 'n_leidas', 'n_disponibles', 'n_agotados',
        'n_sin_dato_precio', 'n_entran', 'n_vuelven', 'n_salen', 'n_a_disponible', 'n_a_agotado', 'n_cambio_precio',
        'n_ausentes', 'n_en_catalogo', 'n_disponibles_estado')), flush=True)
    if fila.get('estado') != 'aplicada':
        print(f"DBLINE_NO_APLICADA: pasada {pid} {fila.get('estado')}: {fila.get('motivo')}", flush=True)
        return 1, pid, fila
    print(f">>> PASADA APLICADA: {fila.get('n_en_catalogo')} productos de DBLine en el catálogo, "
          f"{fila.get('n_disponibles_estado')} disponibles.", flush=True)
    return 0, pid, fila


def tras_aplicar(sb, pid, fila, run_id):
    """Lo de despues de una pasada APLICADA (la segunda parte de `pasada`, sin cambiar nada): la medicion, el aviso de
    la caida aceptada y las novedades. Devuelve el codigo de salida."""
    codigo = 0
    try:
        if not medir(sb, pid, fila):
            codigo = 1
    except Exception as ex:  # noqa: BLE001 — 🔴 solo el tipo: el texto puede llevar una fila de la base
        print(f"DBLINE_SIN_RECUENTOS: la pasada {pid} está APLICADA, pero no se han podido leer sus cambios "
              f"({type(ex).__name__}).", flush=True)
        codigo = 1
    if fila.get('caida_aceptada'):
        print(f"CAIDA_ACEPTADA: la pasada {pid} se ha aplicado como NUEVA REFERENCIA tras varios rechazos estables por "
              f"el freno del 90 %: hay que mirar si DBLine ha caído de verdad.", flush=True)
        codigo = 1
    # 7 · LAS NOVEDADES DE FUNKO Y PYRAMID (encargo DB6): paso aparte con la pasada ya aplicada; no lanza nunca. Si
    #     falla, ROJO al final.
    if not novedades(sb, pid, run_id):
        codigo = 1
    return codigo


def novedades(sb, pid, run_id):
    """Las novedades de Funko y Pyramid de la pasada aplicada `pid` (encargo DB6, como OcioStock). NUNCA LANZA.
    Devuelve True si todo fue bien (sin el vigia de las marcas). 🔴 Repo publico: el registro, discreto (solo estados
    y recuentos)."""
    try:
        import escaner2_novedades as nv
        ok, seleccion = nv.novedades_tras_la_pasada(sb, pid, PROVEEDOR, keepa_llave=os.environ.get('KEEPA_API_KEY'),
                                                    imprimir=nv.imprimir_discreto, run_id=run_id or None)
    except Exception as ex:
        print(f"DBLINE_NOVEDADES_NO_HECHAS: la pasada {pid} sigue aplicada; las novedades han fallado antes de poder "
              f"apuntarse ({type(ex).__name__})", flush=True)
        return False
    marca_parecida = (seleccion or {}).get('marca_parecida') or 0
    if marca_parecida:
        print(f"MARCA_PARECIDA: {marca_parecida} producto(s) de DBLine tienen una marca que se parece a Funko o a Pyramid "
              f"y no es ninguna de las dos: si DBLine cambia la grafía, sus novedades se quedarían a cero en silencio "
              f"(nov_pasada.n_marca_parecida de la pasada {pid}).", flush=True)
    if not ok:
        print(f"DBLINE_NOVEDADES_EN_ROJO: la pasada {pid} sigue aplicada; las novedades no han salido bien (el detalle, "
              f"en nov_pasada de esa pasada).", flush=True)
    return ok and not marca_parecida


def rescatar(sb, run_id):
    """Si el run muere a medias, SOLO la pasada de ESTE run, de DBLine, y solo si sigue leyendo, queda 'fallida'."""
    if not run_id.isdigit():
        abortar('sin GITHUB_RUN_ID: no se sabe qué pasada es de este run')
    res = (sb.table('disp_pasada').select('id').eq('run_id', int(run_id)).eq('proveedor', PROVEEDOR)
             .eq('estado', 'leyendo').execute())
    for f in res.data or []:
        _cerrar(sb, f['id'], 'fallida', f'el run {run_id} terminó sin cerrar la pasada (tope de tiempo, cancelación o '
                                         f'caída); mira su log en Actions')
    print(f">>> RESCATE disp_pasada: {len(res.data or [])} pasada(s) de DBLine de este run pasan de 'leyendo' a 'fallida'.")


def principal(argv):
    rescate = argv == ['--rescate']
    if argv not in ([], ['--rescate']):
        abortar('uso: escaner2_dbline_disponibilidad.py [--rescate]')
    if not rescate and not (os.environ.get('DBLINE_USER') and os.environ.get('DBLINE_PASS')):
        abortar('faltan DBLINE_USER/DBLINE_PASS (secretos del repo); no se abre ninguna pasada')
    if not (os.environ.get('SUPABASE_URL') and os.environ.get('SUPABASE_SERVICE_KEY')):
        abortar('faltan SUPABASE_URL/SUPABASE_SERVICE_KEY; no se abre ninguna pasada')
    run_id = os.environ.get('GITHUB_RUN_ID') or ''
    from escaner2_base import cliente
    sb = cliente(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SERVICE_KEY'])
    if rescate:
        try:
            rescatar(sb, run_id)
        except Exception as ex:
            abortar(f'el rescate ha fallado ({type(ex).__name__})')
        return 0
    return pasada(sb, run_id, hoy_madrid())


if __name__ == '__main__':
    try:
        codigo = principal(sys.argv[1:])
    except SystemExit:
        raise
    except BaseException as ex:  # noqa: BLE001 — 🔴 nada de trazas: pueden llevar la respuesta de DBLine
        print(f"DBLINE_NO_EJECUTADA: error inesperado ({type(ex).__name__})")
        sys.exit(1)
    sys.exit(codigo)
