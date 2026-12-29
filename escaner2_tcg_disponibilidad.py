#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ESCANER 2 · LA PASADA DE DISPONIBILIDAD DE TCG, EN SOMBRA, Y SU LECTOR DE TRAMOS (encargo T2, 13-oct-2026, piezas
(a) y (b) del plano del parte T1).

La lanza escaner2-tcg-disponibilidad.yml. El esqueleto es el de escaner2_dbline_disponibilidad.py (pasada → lectura →
disp_aplicar_pasada), con la web de TCG (escaner2_tcg_web.py), las reglas de escaner2_tcg.py y las del lector de
escaner2_tcg_tramos.py.

🔴 DEPENDE DE LA MIGRACION 20261013190000_disp_tcg_en_sombra.sql DE LA V2 (la fila TCG de disp_parametros y la tabla
   disp_tramo). Sin ella sale en ROJO al leer los parametros (no hay minimo) y la pasada queda 'fallida'.
🔴 (Encargo T4) Y DE 20261014150000_nov_novedades_tcg.sql (la fila TCG de nov_parametros y la carpeta tcg/novedades/ de
   nov_excel): sin ella, la seleccion de novedades falla (SIN_PARAMETROS_NOV) y el run sale en ROJO al final, con la
   pasada aplicada. Se aplica ANTES de fusionar esto.

QUE HACE, EN ORDEN:
  1. abre una pasada en `disp_pasada` (proveedor TCG, 'leyendo', con el id del run) y lee el minimo de filas y de
     disponibles (`disp_parametros`) y la huella de contenido de la ultima pasada APLICADA;
  2. entra en la web de TCG con TCG_USER/TCG_PASS y baja el Excel (lo mismo que el director viejo);
  3. lee los cocientes guardados (`disp_tramo`) y convierte el Excel con escaner2_tcg.convertir: si no se entiende →
     'fallida' con recuentos; filas (sin repetidas) por debajo del minimo, o disponibles por debajo del suyo →
     'rechazada_vaciado';
  3 bis. 🆕 (encargo T4, 14-oct-2026) LA WEB DE FUNKO, ANTES DE LA FOTO, CADA HORA (`funko_antes_de_la_foto`), con la
     misma sesion: el listado filtrado a la marca Funko y Disponible/Oferta/Saldo (8 paginas, ~40 s: sonda T4) y las
     fichas de Funko que tocan YA (las nunca leidas, las que el listado da por desajustadas y las que tienen otro Precio
     en el Excel que al leerlas: escaner2_tcg_tramos.pendientes_antes_de_la_foto, hasta FICHAS_FUNKO_MAX). Despues el
     Excel se vuelve a convertir con los cocientes recien leidos y con la web ENCIMA en lo disponible de Funko
     (escaner2_tcg, regla 9): lo que la web da disponible lo es; lo que el Excel da disponible y la web no (con el
     listado entero), no. Asi una novedad la detecta lo primero que la vea, la web o el Excel, y sale una sola vez y ya
     con el precio de su tramo. 🔴 Al primer bloqueo, captcha, HTML o listado que no se entienda (o un listado con menos
     de la mitad de lo que el Excel da disponible): para, lo leido queda guardado, la pasada 'fallida' (la foto se queda
     como estaba: ni Excel solo, que desharia lo que vio la web), Telegram y ROJO;
  4. «AL DIA» POR CONTENIDO: si la huella de lo que se subiria es la de la ultima pasada aplicada → 'rechazada' «al
     día» y VERDE (TCG_AL_DIA);
  5. sube las filas a `disp_lectura` en lotes de 500, deja los recuentos y llama a `disp_aplicar_pasada`; lo que vale es
     lo que relee de la base;
  5 bis. 🆕 (encargo T4) LAS NOVEDADES DE FUNKO, con la pasada APLICADA (no «al día»), como paso aparte y ANTES del lector
     de tramos (para no esperar a sus fichas): `escaner2_novedades.novedades_tras_la_pasada(proveedor='TCG')`, como
     DBLine y OcioStock: la seleccion en la base (nov_seleccionar_pasada con nov_parametros de TCG: marca Funko, el precio
     de compra de la foto —el del tramo mas barato— contra el que se vio la ultima vez, sin preventas) y su valoracion
     (Keepa con KEEPA_API_KEY; el Excel «TCG · Funko» si hay un COMPRAR y el Telegram «Novedades TCG Funko»). Con el
     interruptor apagado (nov_parametros.valorar de TCG: asi nace), cero llamadas a Keepa. Si falla, o el vigia de la
     marca salta, la pasada sigue aplicada y el run sale en ROJO al final;
  6. EL LECTOR DE TRAMOS, con la misma sesion (solo si la pasada se ha aplicado o esta «al día»: con un Excel que no
     se entiende, no se sabe que hay disponible):
       a) el LISTADO FILTRADO (16 paginas): de lunes a viernes en la pasada de las 09 (Madrid), o si se pide
          (LISTADO=si). Las tarjetas cuyo «desde» o suelto ya no cuadran con lo guardado quedan marcadas
          (`disp_tramo.pide_relectura`);
       b) las FICHAS que tocan (escaner2_tcg_tramos.pendientes): las disponibles nunca leidas, las marcadas y las
          leidas hace mas de 7 dias, hasta FICHAS_MAX por corrida (150 por defecto; la primera lectura, a mano, con
          mas). Cada ficha leida se guarda al momento en `disp_tramo` (suelto, tramos, el mas barato exacto, sus uds, el
          Precio del Excel de ese momento, el cociente y la fecha).
     El cociente nuevo lo usa la PASADA SIGUIENTE (la foto va primero: si la web se pone dificil, la foto ya esta).
  🔴 AL PRIMER BLOQUEO (403/429/503, captcha, fallo de red) O HTML QUE NO SE ENTIENDA: para de pedir, lo leido ya esta
     guardado, ni un cociente inventado, aviso por Telegram (TELEGRAM_TOKEN/TELEGRAM_CHAT_ID, como el resto del escaner)
     y ROJO al final. Si para en el login o en el Excel, la pasada queda 'fallida' y el mismo aviso.
  🆕 (29-dic-2026) MENOS SI ES UN CORTE DEL SERVIDOR DE TCG (que cuenta como corte, en escaner2_corte.py): si antes de la foto la
     web agota el tiempo, se cae o responde 5xx (el 503 no: es una señal de bloqueo), la pasada queda 'fallida' con su motivo,
     como siempre, pero SIN Telegram y con el run en VERDE (CORTE_DEL_PROVEEDOR); si se repite, avisa el vigilante
     (centinela_escaner.py). Los bloqueos y todo lo demas, en ROJO y con su Telegram a la primera; tambien una parada del lector
     de tramos (paso 6), que va con la pasada ya aplicada y el vigilante no la ve; y con la `guarda` del Escaneo PRO nada cambia.
  🆕 (Encargo DI, 2-nov-2026) UNA FICHA CON UN NUMERO IMPOSIBLE en su tabla de tramos (escaner2_tcg_tramos.
     FichaDatoImposible: la forma es la medida, pero un descuento del 100 % o mas, un precio base 0, 0 uds) NO para: se
     apunta 'no_entendida' (ningun cociente nuevo; se reintenta a las HORAS_REINTENTO, como hoy), se cuenta («dato imposible N»
     en el registro, solo el numero, con las leidas) y se sigue. (Encargo DT, 2-nov-2026) Para, como arriba, solo si en la
     misma corrida pasan A LA VEZ de DATO_IMPOSIBLE_MIN y de DATO_IMPOSIBLE_PROPORCION de las fichas leidas hasta ese momento
     (leidas: las que han devuelto tabla, buena o con dato imposible; no cuentan «sin ficha» ni «otro_ean»).

🔴 REPO PUBLICO: SOLO estados y recuentos al registro. NUNCA la respuesta de la web, una URL, el usuario, la clave,
   precios, nombres, EAN ni el texto de un error (al registro, su tipo; el detalle, limpio, a `disp_pasada.motivo`). Lo
   comprueba test_escaner2_tcg_disponibilidad.py ejecutando el programa con una web y una base de mentira.
🔑 EN SOMBRA: TCG NO tiene fila en `disp_fuente` y este programa no la lee ni la toca: Reponer, el Trackeador y la lista
   de precios siguen con la memoria del escaner viejo (director-tcg.yml, que sigue igual). El interruptor es otro
   encargo, con Fernando delante.
🔒 SOLO TOCA `disp_pasada`, `disp_lectura`, la funcion `disp_aplicar_pasada` y `disp_tramo`; LEE `disp_parametros`. Ni
   escaner_memoria, ni reglas_director, ni sondeo_keepa (Fernando, 13-oct: TCG no alimenta «Amazon sin ficha»). (Encargo
   T4) Las novedades van por escaner2_novedades.py (nov_*, Keepa, el Excel y el Telegram), con su registro DISCRETO
   (`imprimir_discreto`: ni EAN, ni ASIN, ni el texto de un error, que queda en nov_pasada.valoracion_motivo).
🔒 SIN LOS SECRETOS (TCG_USER/TCG_PASS y la base), NO SE CORRE: aborta antes de abrir ninguna pasada.

Uso:  python escaner2_tcg_disponibilidad.py            (la pasada; FICHAS_MAX y LISTADO por el entorno)
      python escaner2_tcg_disponibilidad.py --rescate  (ultimo paso del workflow si el run fallo)
      MAQUINA=oficina python escaner2_tcg_disponibilidad.py   (encargo TO: la lectura desde el ordenador de la oficina,
                                                               con GITHUB_TOKEN; ver MAQUINA_OFICINA)
"""
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import escaner2_corte as corte

PROVEEDOR = 'TCG'
LOTE = 500
PAGINA = 1000  # PostgREST devuelve como mucho 1.000 filas por consulta
FICHAS_MAX = 150
# (19-nov-2026, Fernando: «Monta el reintento») Cuantas veces se intenta una pasada que choca en el login con la pagina
# anti-robots que la web ensena a ALGUNAS maquinas (escaner2_tcg_web.Pared): la 1.ª la lanza cron-job.org y cada
# siguiente la lanza el workflow en una ejecucion nueva, o sea en OTRA maquina de GitHub. Rojo y Telegram, solo en la
# ultima. Solo para la Pared: cualquier otro bloqueo para a la primera, como siempre.
INTENTOS = 3
# (Encargo T4) La marca de las novedades (Fernando, 13-oct: «el escnear automatico solo de Funko»), la categoria de la web
# donde vive (sonda T4: las 2.122 de la marca Funko de la web estan en «merchandising», como las 2.122 de la foto), cuantas
# fichas suyas se leen como mucho antes de la foto, y el listado mas corto que se cree (frente a lo que el Excel da disponible).
MARCA_NOVEDADES = 'Funko'
CATEGORIA_FUNKO = 'distribucion-merchandising'
FICHAS_FUNKO_MAX = 300
# (Encargo PD, 27-nov-2026) El Escaneo PRO lee al proveedor en directo (escaner2_pro_en_directo.py) y tiene que quedar en
# pocos minutos: como mucho estas fichas de Funko antes de la foto (medido en 30 dias de disp_tramo: mediana 5,4 s por
# ficha, p90 9,6 s → ~3 min, ~5 min). Las que no se leen entran con su tramo guardado o, sin el, con su suelto y el aviso
# «sin tramo leído»; las lee la siguiente pasada horaria. Y el lector de tramos de despues, nunca en el PRO.
FICHAS_FUNKO_PRO = 30
WEB_MINIMO = 0.5
SIN_FICHA_SEGUIDAS = 5  # tantas fichas seguidas sin producto (404 o a otra pagina) ya no son casualidad: se para
# (Encargo DI, 2-nov-2026) Una ficha con un numero imposible en su tabla de tramos (una errata de TCG) se apunta y se sigue.
# (Encargo DT, 2-nov-2026: Fernando, «veo excesivo perder todo un escaneo por esto») Se para solo si en la misma corrida (las
# de Funko antes de la foto y las del lector, juntas) pasan A LA VEZ de DATO_IMPOSIBLE_MIN fichas y de DATO_IMPOSIBLE_PROPORCION
# de las leidas hasta ese momento: una errata de TCG en unas cuantas familias no para; un cambio que estropea los numeros de
# todo el catalogo, si.
DATO_IMPOSIBLE_MIN = 20
DATO_IMPOSIBLE_PROPORCION = 0.20
HORA_LISTADO = 9  # Madrid, de lunes a viernes: la pasada de las 09:00
# 🆕 (Encargo TO, 27-nov-2026; Fernando: la lectura de TCG sale del ordenador de la oficina) LA MAQUINA DE LA OFICINA. La
# web de TCG enseña su pagina anti-robots a las maquinas de GitHub (11 de 13 lecturas del 27-nov) y no al ordenador de la
# oficina, asi que la lectura horaria de laborables corre alli: una maquina propia del repo PRIVADO de la v2
# (escaner2-tcg-oficina.yml) que baja ESTE codigo y lo corre con MAQUINA=oficina. Lo que cambia con MAQUINA=oficina:
#   · una corrida vieja (el equipo estaba apagado y GitHub la tenia en cola) sale sin leer (EDAD_MAXIMA_MIN);
#   · con otra lectura de TCG en marcha (una 'leyendo' de menos de 1 h), espera a que acabe (ESPERA_TURNO_S); si no acaba,
#     no lee (los grupos de `concurrency` son por repo: el de la v1 no ve el job de la v2). Esto lo hace TAMBIEN la horaria
#     de GitHub, sin MAQUINA: una lanzada a mano no se cruza con la de la oficina;
#   · la pagina anti-robots NO se reintenta en otra maquina (no hay otra): ROJO, como cualquier bloqueo;
#   · si la lectura ya lleva mas de APLICAR_MAX_MIN cuando va a aplicar (o a dar la foto por «al día»), NO aplica: el equipo
#     se ha suspendido a medias y lo leido es de antes;
#   · las novedades: la SELECCION en el acto (nov_seleccionar_pasada solo vale para la ULTIMA pasada aplicada de TCG, que
#     va por precio_pa). La VALORACION (Keepa, Excel, Telegram) la hace la v1 con sus llaves (escaner2-tcg-valorar.yml, que
#     lanza un reloj de cron-job.org, y la red de escaner2-tcg-novedades-cuentas.yml a y 45): busca en nov_pasada las
#     pasadas con la seleccion hecha y la valoracion sin cerrar. La maquina de la oficina NO lanza nada en GitHub ni tiene
#     llaves de Keepa ni de Telegram (quien dirige, 27-nov-2026): el aviso de una parada lo da el vigilante del escaner
#     (las lecturas perdidas), y el Telegram de la pasada dice «NO enviado (sin claves)» en el registro.
#   · una pasada que se queda «leyendo» porque el equipo se apaga a media lectura (el rescate es un paso del mismo job y no
#     llega a correr) la cierra la base: disp_aplicar_pasada pasa a 'fallida' toda 'leyendo' de TCG de mas de 1 h al aplicar
#     la siguiente (leido el 27-nov-2026), y nadie toma por viva una 'leyendo' de mas de 1 h (esperar_turno, el PRO).
MAQUINA_OFICINA = 'oficina'
# 🔑 La version del modo «oficina» que entiende este programa. El workflow de la v2 la comprueba antes de leer y, si la
#    v1 que baja no la tiene (el PR de la v2 fusionado antes que el de la v1, o una vuelta atras), sale sin leer.
OFICINA_VERSION = 2
# 30 min = disp_parametros.horario_margen_min de TCG: la base da cada lectura prevista por vencida 30 min despues de su hora
# (disp_frescura_en). Una corrida que arranca mas tarde ya no es la de su hora, y la siguiente prevista esta a menos de 30 min
# (son cada hora a las y 20): leer ahora solo sumaria otra entrada en la web. Saltarla no hace saltar el aviso, que pide DOS
# previstas vencidas sin ninguna pasada aplicada desde entonces. Asi, al encender el equipo con corridas en cola de la tarde
# anterior, no se lee nada atrasado. La edad se cuenta desde que se pidio la corrida, cola incluida: medido el 27-nov-2026 en
# una corrida que espero 450 s en cola, run_started_at = created_at (en un relanzamiento, run_started_at es el del relanzamiento).
EDAD_MAXIMA_MIN = 30
# 5 min: lo que se le consiente al reloj del ordenador de la oficina frente a la hora de GitHub. Con mas, las horas que la pasada
# deja en la base serian falsas (y una lectura reciente pareceria vieja o al reves): ROJO sin leer, y se dice cuanto.
DESFASE_MAX_MIN = 5
# 10 min: la pasada de TCG (de abrirse a quedar terminada) tarda 92 s de mediana y 513 s el p90 (aplicadas y «al día» de los
# ultimos 30 dias, medido el 27-nov-2026). Se mira la base cada 15 s.
ESPERA_TURNO_S = 600
ESPERA_TURNO_CADA_S = 15
TURNO = timedelta(hours=1)   # una 'leyendo' de menos de 1 h es una lectura viva (disp_aplicar_pasada da por muerta la de mas)
# 60 min = TURNO: una pasada que lleva mas de 1 h abierta la base ya la da por muerta (la cierra la siguiente que se aplique),
# y una lectura normal de la oficina llega a aplicar en minutos (la mas larga medida en GitHub, con 300 fichas de Funko antes
# de la foto, ~35 min de job entero). Si al ir a aplicar ya ha pasado mas, el equipo se suspendio a media lectura (se apaga a
# las 18:00): lo leido es de antes y no se aplica.
APLICAR_MAX_MIN = 60
WORKFLOW_VALORAR = 'escaner2-tcg-valorar.yml'
_RE_HEX = re.compile(r'[0-9a-fA-F]{24,}')
_RE_URL = re.compile(r'https?://\S+')


def abortar(motivo):
    """Un run que no hace su trabajo sale en ROJO. `motivo` es SIEMPRE un texto escrito por este programa."""
    print(f"TCG_NO_EJECUTADA: {motivo}")
    sys.exit(1)


class Rechazo(Exception):
    """La pasada no se aplica: `estado` y un `motivo` escrito por este programa (estados y recuentos)."""

    def __init__(self, estado, motivo, bloqueo=False, pared=False):
        super().__init__(motivo)
        self.estado, self.motivo, self.bloqueo, self.pared = estado, motivo, bloqueo, pared


class AlDia(Rechazo):
    def __init__(self, pasada_aplicada):
        super().__init__('rechazada', f'al día: el contenido es el mismo que el de la pasada aplicada {pasada_aplicada}; '
                                      f'nada nuevo')
        self.pasada_aplicada = pasada_aplicada


def _ahora():
    return datetime.now(timezone.utc)


def limpio(texto, secretos=()):
    """El texto de un error sin URLs, sin los secretos y sin cadenas hexadecimales largas."""
    t = str(texto)
    for s in secretos:
        if s:
            t = t.replace(s, '<secreto>')
    return _RE_HEX.sub('<hex>', _RE_URL.sub('<url>', t))


def _num(d):
    """Un Decimal para la base (texto: sin perder decimales); None tal cual."""
    return None if d is None else format(d, 'f')


def _cerrar(sb, pasada, estado, motivo, extra=None):
    sb.table('disp_lectura').delete().eq('pasada_id', pasada).execute()
    datos = dict(extra or {}, estado=estado, motivo=motivo[:1000], terminada_en=_ahora().isoformat())
    sb.table('disp_pasada').update(datos).eq('id', pasada).eq('estado', 'leyendo').execute()


def leer_tramos(sb):
    """{producto_prov: fila} de disp_tramo de TCG, de PAGINA en PAGINA y en orden fijo."""
    filas, desde = [], 0
    while True:
        lote = (sb.table('disp_tramo').select('*').eq('proveedor', PROVEEDOR).order('producto_prov')
                  .range(desde, desde + PAGINA - 1).execute().data or [])
        filas.extend(lote)
        if len(lote) < PAGINA:
            return {f['producto_prov']: f for f in filas}
        desde += PAGINA


def cocientes(guardados):
    """Lo que la foto necesita de cada tramo leido: {producto_prov: {'cociente', 'uds', 'leido_en'}}."""
    return {k: {'cociente': Decimal(str(g['cociente'])), 'uds': g.get('uds_mas_barato'), 'leido_en': g.get('leido_en')}
            for k, g in guardados.items() if g.get('cociente') is not None and g.get('leido_en')}


def avisar(texto, env=None, post=None):
    """El Telegram de una parada, como el del resto del escaner (escaner2_novedades.enviar_telegram). NUNCA LANZA y no
    imprime nada suyo: el registro solo dice si se ha mandado. (Encargo TO) En la oficina no hay llave de Telegram: dice
    «NO enviado» y el aviso lo da el vigilante (las lecturas perdidas)."""
    try:
        import escaner2_novedades as nv
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            ok = nv.enviar_telegram(texto, env=env, post=post, imprimir=lambda *a, **k: None)
    except Exception:  # noqa: BLE001
        ok = False
    print(f">>> Telegram de la parada: {'enviado' if ok else 'NO enviado (sin claves o Telegram falla)'}.", flush=True)
    return ok


# ── La foto ───────────────────────────────────────────────────────────────────────────────
def _minimos(c, minimo, min_disp):
    n = c['n_crudo'] - c['n_duplicados']
    if n < minimo:
        raise Rechazo('rechazada_vaciado', f'vaciado: {n} filas distintas en el Excel, por debajo del mínimo {minimo}')
    if c['n_disponibles'] < min_disp:
        raise Rechazo('rechazada_vaciado', f"vaciado: {c['n_disponibles']} disponibles, por debajo del mínimo {min_disp}")


def pasada(sb, web, run_id, usuario, clave, ahora, fichas_funko=FICHAS_FUNKO_MAX, intento=1, guarda=None, oficina=False):
    """La pasada de la foto. Devuelve (codigo, estado, catalogo, guardados, pid, previos): `estado` 'aplicada',
    'al_dia', 'pared' (choco en el login con la pagina anti-robots y queda otro intento en otra maquina: sin Telegram y
    codigo 0), 'corte' (el servidor de TCG se ha cortado: 'fallida' en la base, sin Telegram y codigo 0; nunca con `guarda`) u otro;
    `previos`, (fichas de Funko con dato imposible, fichas de Funko leidas) (encargos DI y DT: cuentan
    para el tope del lector);
    `catalogo` y `guardados` para el lector de tramos (None si la pasada no ha llegado a entender el Excel).
    (Encargo PD) `guarda`: la del Escaneo PRO (escaner2_pro_en_directo.GuardaPro), o None en la horaria.
    (Encargo TO) `oficina`: la lectura desde la maquina de la oficina: la pagina anti-robots no se reintenta (ROJO)."""
    import escaner2_tcg as tcg
    import escaner2_tcg_tramos as tr
    from escaner2_tcg_web import Bloqueo, Pared

    abrir = {'proveedor': PROVEEDOR, 'estado': 'leyendo', 'run_id': int(run_id) if run_id.isdigit() else None}
    pid = sb.table('disp_pasada').insert(abrir).execute().data[0]['id']
    print(f">>> Pasada de disponibilidad de TCG {pid} abierta (leyendo).", flush=True)
    rec = None
    catalogo = guardados = None
    previos = (0, 0)
    try:
        par = (sb.table('disp_parametros').select('crudo_minimo, disponibles_minimo').eq('proveedor', PROVEEDOR)
                 .execute().data or [{}])
        minimo, min_disp = par[0].get('crudo_minimo'), par[0].get('disponibles_minimo')
        for m in (minimo, min_disp):
            if not isinstance(m, int) or isinstance(m, bool) or m <= 0:
                raise Rechazo('fallida', 'sin mínimos: disp_parametros no da crudo_minimo y disponibles_minimo válidos '
                                         'para TCG; no se baja nada')
        ult = (sb.table('disp_pasada').select('id, huella_contenido').eq('proveedor', PROVEEDOR).eq('estado', 'aplicada')
                 .order('creada_en', desc=True).limit(1).execute().data or [{}])

        try:
            web.entrar(usuario, clave)
            contenido = web.excel()
        except Pared as ex:
            donde = 'desde la máquina de la oficina' if oficina else f'intento {intento} de {INTENTOS}'
            raise Rechazo('fallida', f'la web de TCG no deja: {ex} · {donde}', bloqueo=True,
                          pared=True) from None
        except Bloqueo as ex:
            raise corte.marcar(Rechazo('fallida', f'la web de TCG no deja: {ex}', bloqueo=True), corte.es(ex)) from None
        md5, n_bytes = tcg.huella_fichero(contenido)
        sb.table('disp_pasada').update({'fichero_md5': md5, 'fichero_bytes': n_bytes}).eq('id', pid).execute()
        print(f">>> Excel bajado: {n_bytes} bytes.", flush=True)

        guardados = leer_tramos(sb)
        try:
            _l0, c0, catalogo0 = tcg.convertir(contenido, cocientes(guardados), ahora)
        except tcg.LecturaInvalida as ex:
            raise Rechazo('fallida', str(ex)) from None
        _minimos(c0, minimo, min_disp)  # un Excel vaciado no lleva a pedir nada a la web
        # 3 bis · (encargo T4) la web de Funko, ANTES de la foto.
        try:
            vista, rf = funko_antes_de_la_foto(sb, web, catalogo0, guardados, run_id, fichas_funko)
        except (Bloqueo, tr.FichaNoEntendida, tr.ListadoNoEntendido) as ex:
            raise corte.marcar(Rechazo('fallida', f'la web de TCG no deja leer los {MARCA_NOVEDADES} antes de la foto ({ex})',
                                       bloqueo=True), corte.es(ex)) from None
        print(f">>> WEB {MARCA_NOVEDADES.upper()}: listado {rf['paginas']} páginas, {rf['tarjetas']} tarjetas (la web dice "
              f"{rf['total_web']}{', entero' if vista['completo'] else ', A MEDIAS: no se quita nada'}), {rf['desajustes']} ya "
              f"no cuadran · fichas antes de la foto: pendientes {rf['pendientes']}, pedidas {rf['pedidas']} (máximo "
              f"{fichas_funko}), leídas bien {rf['ok']}, sin ficha {rf['sin_ficha']}, de otro EAN {rf['otro_ean']}, sin precio "
              f"en el Excel {rf['sin_precio_excel']}, dato imposible {rf['dato_imposible']} de {rf['leidas']} leídas", flush=True)
        previos = (rf['dato_imposible'], rf['leidas'])
        guardados = leer_tramos(sb)
        try:
            lectura, c, catalogo_leido = tcg.convertir(contenido, cocientes(guardados), ahora, web=vista)
        except tcg.LecturaInvalida as ex:
            raise Rechazo('fallida', str(ex)) from None
        n = c['n_crudo'] - c['n_duplicados']
        rec = {'n_declarado': n, 'n_crudo': c['n_crudo'], 'n_declarado_precios': n, 'n_precios': n,
               'n_declarado_disponibilidades': n, 'n_disponibilidades': n, 'n_sin_gtin': c['n_sin_gtin'],
               'n_duplicados': c['n_duplicados'], 'n_duplicados_precios': 0, 'n_duplicados_disponibilidades': 0,
               'huella_contenido': c['huella_contenido']}
        print(f">>> Leídas {c['n_leidas']} (disponibles {c['n_disponibles']}, agotados {c['n_agotados']}) · repetidas "
              f"{c['n_duplicados']} · sin EAN {c['n_sin_gtin']} · sin precio {c['n_sin_dato_precio']} · en reposición "
              f"{c['n_reposicion']} · preventa {c['n_preventa']} · oferta {c['n_oferta']} · saldo {c['n_saldo']} · "
              f"disponible sin stock {c['n_disponible_sin_stock']} · cajas de 6 {c['n_cajas']} (disponibles "
              f"{c['n_cajas_disponibles']}) · EAN de forma rara {c['n_ean_forma_rara']} · sin URL de ficha {c['n_sin_url']} "
              f"(disponibles {c['n_disponibles_sin_url']}) · con tramo {c['n_con_tramo']} (disponibles "
              f"{c['n_disponibles_con_tramo']}; disponibles sin tramo leído {c['n_disponibles_sin_tramo']}; tramo de hace "
              f"más de 7 días {c['n_tramo_viejo']}) · con la web de {MARCA_NOVEDADES}: a disponible {c['n_web_a_disponible']}, "
              f"a agotado {c['n_web_a_agotado']}, en la web y aún no en el Excel {c['n_web_sin_excel']}", flush=True)
        _minimos(c, minimo, min_disp)
        catalogo = catalogo_leido
        if oficina:
            # (Encargo TO) Justo antes de aplicar (o de confirmar la foto como «al día»): si el equipo se suspendio a media
            # lectura, lo leido es de antes y no se aplica.
            lleva = (_ahora() - ahora).total_seconds() / 60
            if lleva > APLICAR_MAX_MIN:
                raise Rechazo('fallida', f'lectura de la oficina interrumpida: al ir a aplicar llevaba {int(lleva)} min '
                                         f'(más de {APLICAR_MAX_MIN}; el equipo se suspendió a media lectura); lo leído es '
                                         f'de antes y no se aplica')
        if ult[0].get('huella_contenido') == c['huella_contenido']:
            raise AlDia(ult[0].get('id'))
        print(">>> Contenido nuevo (la huella no es la de la última pasada aplicada): se sube.", flush=True)

        sb.table('disp_pasada').update(rec).eq('id', pid).execute()
        for i in range(0, len(lectura), LOTE):
            sb.table('disp_lectura').insert([dict(f, pasada_id=pid) for f in lectura[i:i + LOTE]]).execute()
        sb.table('disp_pasada').update({
            'n_leidas': c['n_leidas'], 'n_disponibles': c['n_disponibles'], 'n_agotados': c['n_agotados'],
            'n_sin_dato_disponibilidad': 0, 'n_sin_dato_precio': c['n_sin_dato_precio'],
        }).eq('id', pid).execute()
        sb.rpc('disp_aplicar_pasada', {'p_pasada': pid}).execute()
    except Rechazo as ex:
        if guarda:
            ex.estado, ex.motivo = guarda.sin_freno(ex.estado, ex.motivo)
        _cerrar(sb, pid, ex.estado, ex.motivo, rec)
        if isinstance(ex, AlDia):
            print(f"TCG_AL_DIA: el contenido es el de la pasada aplicada {ex.pasada_aplicada}; nada nuevo.", flush=True)
            return 0, 'al_dia', catalogo, guardados, pid, previos
        print(f"TCG_NO_APLICADA: pasada {pid} {ex.estado}: {ex.motivo}", flush=True)
        if ex.pared and guarda:
            # (Encargo PD) El Escaneo PRO hace UN intento: sin Telegram ni reintento; la pantalla lo dice.
            print("TCG_PARED: la web ha enseñado su página anti-robots a esta máquina; el Escaneo PRO no reintenta.",
                  flush=True)
            return 0, 'pared', None, None, pid, previos
        if ex.pared and intento < INTENTOS and not oficina:
            # (19-nov-2026) Sin Telegram ni rojo: la pasada se repite en otra maquina (el workflow la relanza).
            print(f"TCG_PARED_REINTENTO: la web ha enseñado su página anti-robots a esta máquina; intento {intento} de "
                  f"{INTENTOS}: se lanza el {intento + 1}.º en otra máquina.", flush=True)
            return 0, 'pared', None, None, pid, previos
        # (29-dic-2026) Un corte de su servidor: ni rojo ni Telegram. Si se repite, avisa el vigilante.
        if corte.es(ex) and not guarda:
            return corte.sin_rojo('TCG', pid), 'corte', None, None, pid, previos
        if ex.bloqueo and not getattr(guarda, 'sin_telegram', False):   # (encargo PD) el PRO: lo ve en la pantalla
            tras = f' Ya van {INTENTOS} intentos, cada uno en otra máquina.' if ex.pared and not oficina else ''
            avisar(f'⚠️ Escáner 2 · TCG: la pasada de la foto se ha parado porque la web de TCG no deja ({ex.motivo}).'
                   f'{tras} Nada inventado; el escáner viejo sigue como siempre.')
        return 1, ex.estado, None, None, pid, previos
    except Exception as ex:
        # 🔴 REPO PÚBLICO: el texto de un error puede llevar una URL, la respuesta de la web o una fila de la base.
        motivo_log = f'error inesperado ({type(ex).__name__}); el detalle queda en disp_pasada.motivo'
        try:
            _cerrar(sb, pid, 'fallida', limpio(f'{type(ex).__name__}: {ex}', (usuario, clave)), rec)
        except Exception as ex2:
            motivo_log += f'; tampoco se ha podido cerrar la pasada ({type(ex2).__name__})'
        print(f"TCG_NO_APLICADA: pasada {pid} fallida: {motivo_log}", flush=True)
        return 1, 'fallida', None, None, pid, previos

    fila = sb.table('disp_pasada').select('*').eq('id', pid).execute().data[0]
    if guarda:
        fila = guarda.tras_aplicar(pid, fila)
    print(">>> EN LA BASE: " + ' · '.join(f'{k} {fila.get(k)}' for k in (
        'estado', 'primera', 'caida_aceptada', 'n_crudo', 'n_duplicados', 'n_leidas', 'n_disponibles', 'n_agotados',
        'n_sin_dato_precio', 'n_entran', 'n_vuelven', 'n_salen', 'n_a_disponible', 'n_a_agotado', 'n_cambio_precio',
        'n_ausentes', 'n_en_catalogo', 'n_disponibles_estado')), flush=True)
    if fila.get('estado') != 'aplicada':
        print(f"TCG_NO_APLICADA: pasada {pid} {fila.get('estado')}: {fila.get('motivo')}", flush=True)
        return 1, fila.get('estado'), None, None, pid, previos
    print(f">>> PASADA APLICADA: {fila.get('n_en_catalogo')} productos de TCG en el catálogo, "
          f"{fila.get('n_disponibles_estado')} disponibles.", flush=True)
    codigo = 0
    if fila.get('caida_aceptada'):
        print(f"CAIDA_ACEPTADA: la pasada {pid} se ha aplicado como NUEVA REFERENCIA tras varios rechazos estables por "
              f"el freno del 90 %: hay que mirar si TCG ha caído de verdad.", flush=True)
        codigo = 1
    return codigo, 'aplicada', catalogo, guardados, pid, previos


def novedades(sb, pid, run_id, valorar=True):
    """(Encargo T4) Las novedades de Funko de la pasada aplicada `pid` (como DBLine y OcioStock). NUNCA LANZA. Devuelve
    True si todo fue bien (sin el vigia de la marca). 🔴 Repo publico: el registro, discreto (solo estados y recuentos)."""
    try:
        import escaner2_novedades as nv
        ok, seleccion = nv.novedades_tras_la_pasada(sb, pid, PROVEEDOR, keepa_llave=os.environ.get('KEEPA_API_KEY'),
                                                    imprimir=nv.imprimir_discreto, run_id=run_id or None,
                                                    valorar=valorar)
    except Exception as ex:
        print(f"TCG_NOVEDADES_NO_HECHAS: la pasada {pid} sigue aplicada; las novedades han fallado antes de poder "
              f"apuntarse ({type(ex).__name__})", flush=True)
        return False
    marca_parecida = (seleccion or {}).get('marca_parecida') or 0
    if marca_parecida:
        print(f"MARCA_PARECIDA: {marca_parecida} producto(s) de TCG tienen una marca que se parece a {MARCA_NOVEDADES} y no "
              f"lo es: si TCG cambia la grafía, sus novedades se quedarían a cero en silencio (nov_pasada.n_marca_parecida "
              f"de la pasada {pid}).", flush=True)
    if not ok:
        print(f"TCG_NOVEDADES_EN_ROJO: la pasada {pid} sigue aplicada; las novedades no han salido bien (el detalle, en "
              f"nov_pasada de esa pasada).", flush=True)
    return ok and not marca_parecida


# ── El lector de tramos ───────────────────────────────────────────────────────────────────
def toca_listado(listado, ahora_madrid):
    if listado == 'si':
        return True
    if listado == 'no':
        return False
    return ahora_madrid.weekday() < 5 and ahora_madrid.hour == HORA_LISTADO


def _guardar(sb, fila):
    sb.table('disp_tramo').upsert(fila, on_conflict='proveedor,producto_prov').execute()


def _marcar_desajustes(sb, guardados, malas, reloj):
    """Las fichas que el listado da por desajustadas quedan marcadas (`pide_relectura`) en la base y en `guardados`."""
    marca = reloj().isoformat()
    for i in range(0, len(malas), 200):
        (sb.table('disp_tramo').update({'pide_relectura': marca}).eq('proveedor', PROVEEDOR)
           .in_('producto_prov', malas[i:i + 200]).execute())
    for k in malas:
        guardados[k] = dict(guardados[k], pide_relectura=marca)


def _leer_fichas(sb, web, cola, run, r, reloj):
    """Lee las fichas de `cola`, una a una, y guarda cada una al momento en disp_tramo; deja los recuentos en `r`.
    LANZA al primer bloqueo (Bloqueo, tambien con SIN_FICHA_SEGUIDAS sin producto) o ficha que no se entienda
    (FichaNoEntendida): lo leido ya esta guardado. NUNCA deja un cociente que no salga de una ficha leida entera.
    (Encargo DI) Una ficha con un numero imposible (FichaDatoImposible) se apunta 'no_entendida', SIN cociente nuevo, cuenta en
    r['dato_imposible'] y se sigue. (Encargo DT) r['leidas'] cuenta las que han devuelto tabla (ok, sin precio en el Excel o
    dato imposible; no «sin ficha» ni «otro_ean»); si con las de antes en la corrida (r['dato_imposible_previos'],
    r['leidas_previas']) las de dato imposible pasan A LA VEZ de DATO_IMPOSIBLE_MIN y de DATO_IMPOSIBLE_PROPORCION de las
    leidas, LANZA FichaNoEntendida: se para como con una forma que no se entiende."""
    import escaner2_tcg_tramos as tr
    from escaner2_tcg_web import Bloqueo

    seguidas = 0
    for e in cola:
        html = web.ficha(e['url'])
        r['pedidas'] += 1
        base = {'proveedor': PROVEEDOR, 'producto_prov': e['producto_prov'], 'url': e['url'],
                'intento_en': reloj().isoformat(), 'run_id': run}
        try:
            ficha = None if html is None else tr.leer_ficha(html)
        except tr.FichaNoEntendida:
            _guardar(sb, dict(base, intento_resultado='no_entendida'))
            raise
        except tr.FichaDatoImposible:
            _guardar(sb, dict(base, intento_resultado='no_entendida'))
            r['dato_imposible'] += 1
            r['leidas'] += 1
            seguidas = 0  # es la ficha de un producto: corta la racha de «sin ficha»
            malas = r['dato_imposible'] + r.get('dato_imposible_previos', 0)
            leidas = r['leidas'] + r.get('leidas_previas', 0)
            if malas > DATO_IMPOSIBLE_MIN and malas > DATO_IMPOSIBLE_PROPORCION * leidas:
                raise tr.FichaNoEntendida(f'{malas} fichas con un número imposible en su tabla de tramos de {leidas} leídas '
                                          f'en esta corrida, más de {DATO_IMPOSIBLE_MIN} y más del '
                                          f'{round(DATO_IMPOSIBLE_PROPORCION * 100)} %: ya no es una errata suelta') from None
            continue
        except tr.FichaNoEsProducto:
            ficha = None
        if ficha is None:
            _guardar(sb, dict(base, intento_resultado='sin_ficha'))
            r['sin_ficha'] += 1
            seguidas += 1
            if seguidas >= SIN_FICHA_SEGUIDAS:
                raise Bloqueo(f'{seguidas} fichas seguidas sin producto (404 o a otra página): algo ha cambiado en la web')
            continue
        seguidas = 0
        if not tr.ean_casa(ficha['eans'], e['producto_prov'], e['ean_core'], e['es_caja']):
            _guardar(sb, dict(base, intento_resultado='otro_ean'))
            r['otro_ean'] += 1
            continue
        t = tr.tramo_de_ficha(ficha, e['precio_excel'])
        r['leidas'] += 1
        if t['cociente'] is None:
            _guardar(sb, dict(base, intento_resultado='sin_precio_excel'))
            r['sin_precio_excel'] += 1
            continue
        _guardar(sb, dict(base, intento_resultado='ok', leido_en=base['intento_en'], pide_relectura=None,
                          suelto_web=_num(t['suelto_web']), suelto_exacto=_num(t['suelto_exacto']),
                          rel=_num(t['rel']), tramos=t['tramos'], mas_barato=_num(t['mas_barato']),
                          uds_mas_barato=t['uds_mas_barato'], precio_excel=_num(t['precio_excel']),
                          cociente=_num(t['cociente'])))
        r['ok'] += 1
        r['con_tramo'] += t['uds_mas_barato'] > 1


def funko_antes_de_la_foto(sb, web, catalogo, guardados, run_id, fichas_max, reloj=_ahora):
    """(Encargo T4, paso 3 bis) El listado de la marca de las novedades y sus fichas que tocan YA. Devuelve (web, r):
    `web` es lo que escaner2_tcg.convertir se pone encima ({'marca', 'disponibles': {url: estado}, 'completo'}) y `r`, los
    recuentos. LANZA (Bloqueo, FichaNoEntendida, ListadoNoEntendido) al primer bloqueo o forma que no se entienda, o si
    el listado trae menos de WEB_MINIMO de lo que el Excel da disponible de la marca (no se cree). `guardados` queda con
    las marcas de relectura puestas."""
    import escaner2_tcg as tcg
    import escaner2_tcg_tramos as tr

    r = {'paginas': 0, 'tarjetas': 0, 'total_web': None, 'desajustes': 0, 'pendientes': 0, 'pedidas': 0, 'ok': 0,
         'con_tramo': 0, 'sin_ficha': 0, 'otro_ean': 0, 'sin_precio_excel': 0, 'dato_imposible': 0, 'leidas': 0}
    run = int(run_id) if run_id.isdigit() else None
    trozos, r['paginas'] = web.listado(CATEGORIA_FUNKO, marca=MARCA_NOVEDADES)
    cards, vistas = [], set()
    for trozo in trozos:
        for t in tr.tarjetas(trozo):
            if t['url'] and t['url'] not in vistas:
                vistas.add(t['url'])
                cards.append(t)
    r['tarjetas'], r['total_web'] = len(cards), web.total_listado
    del_excel = sum(1 for e in catalogo if e.get('marca') == MARCA_NOVEDADES and e['disponible'])
    if r['total_web'] is None:
        raise tr.ListadoNoEntendido('el listado no dice cuántos productos tiene (products_num)')
    if len(cards) < WEB_MINIMO * del_excel:
        raise tr.ListadoNoEntendido(f'el listado de {MARCA_NOVEDADES} trae {len(cards)} tarjetas y el Excel da {del_excel} '
                                    f'disponibles: no se pone encima de la foto')
    vista = {'marca': MARCA_NOVEDADES, 'completo': len(cards) >= r['total_web'],
             'disponibles': {t['url']: (t['estado'] if t['estado'] in tr.ESTADOS_BUENOS else 'Disponible') for t in cards}}
    por_url = {g['url']: g for g in guardados.values() if g.get('cociente') is not None and g.get('url')}
    malas = sorted(tr.desajustes(cards, por_url))
    r['desajustes'] = len(malas)
    _marcar_desajustes(sb, guardados, malas, reloj)
    con_web = [dict(e, disponible=tcg.veredicto_web(e['disponible'], e['url'], e.get('marca'), vista)[0]) for e in catalogo]
    cola, r['pendientes'] = tr.pendientes_antes_de_la_foto(con_web, guardados, set(malas), reloj(), fichas_max,
                                                           MARCA_NOVEDADES)
    _leer_fichas(sb, web, cola, run, r, reloj)
    return vista, r


def leer_tramos_web(sb, web, catalogo, guardados, run_id, fichas_max, hacer_listado, reloj=_ahora,
                    imposibles_previos=0, leidas_previas=0):
    """El lector (paso 6). Devuelve un dict de recuentos con 'parada' (None si no ha parado). NUNCA deja un cociente
    que no salga de una ficha leida entera. `imposibles_previos` y `leidas_previas`: las fichas con dato imposible y las
    leidas de la web de Funko de esta misma corrida (cuentan para el tope, DATO_IMPOSIBLE_MIN y DATO_IMPOSIBLE_PROPORCION,
    no para los recuentos de este paso)."""
    import escaner2_tcg_tramos as tr
    from escaner2_tcg_web import CATEGORIAS, Bloqueo

    r = {'listado_paginas': 0, 'tarjetas': 0, 'desajustes': 0, 'pendientes': 0, 'pedidas': 0, 'ok': 0,
         'con_tramo': 0, 'sin_ficha': 0, 'otro_ean': 0, 'sin_precio_excel': 0, 'dato_imposible': 0, 'leidas': 0,
         'dato_imposible_previos': imposibles_previos, 'leidas_previas': leidas_previas, 'parada': None, 'segundos': 0}
    t0 = time.monotonic()
    run = int(run_id) if run_id.isdigit() else None
    try:
        if hacer_listado:
            cards = []
            for cat in CATEGORIAS:
                trozos, paginas = web.listado(cat)
                r['listado_paginas'] += paginas
                for t in trozos:
                    cards.extend(tr.tarjetas(t))
            r['tarjetas'] = len(cards)
            por_url = {g['url']: g for g in guardados.values() if g.get('cociente') is not None}
            malas = sorted(tr.desajustes(cards, por_url))
            r['desajustes'] = len(malas)
            _marcar_desajustes(sb, guardados, malas, reloj)

        cola, r['pendientes'] = tr.pendientes(catalogo, guardados, reloj(), fichas_max)
        _leer_fichas(sb, web, cola, run, r, reloj)
    except (Bloqueo, tr.FichaNoEntendida, tr.ListadoNoEntendido) as ex:
        r['parada'] = str(ex)
    r['segundos'] = round(time.monotonic() - t0, 1)
    return r


# ── (Encargo TO, 27-nov-2026) La maquina de la oficina ─────────────────────────────────────────────────────────────
def _fecha_iso(v):
    if not v:
        return None
    t = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def edad_de_la_corrida(env, pedir=None, ahora=_ahora):
    """(edad, desfase): los minutos desde que GitHub creo (o relanzo) ESTA corrida, medidos con la HORA DEL SERVIDOR de
    GitHub (la cabecera Date de su respuesta), y cuantos minutos va adelantado (+) o atrasado (-) el reloj de este equipo
    respecto a ella. (None, None) si no se puede saber, TAMBIEN si la respuesta no trae su hora: nunca se mide con el reloj
    del ordenador sin poder comprobarlo (quien llama sale en ROJO sin leer). Asi un reloj desfasado no hace «viejas» todas
    las corridas ni deja pasar una vieja. Lee la API del repo de la corrida con su token (permiso
    actions: read). NUNCA LANZA. 🔴 No imprime nada: ni la URL ni la respuesta."""
    run, repo, token = (env.get('GITHUB_RUN_ID') or ''), (env.get('GITHUB_REPOSITORY') or ''), (env.get('GITHUB_TOKEN') or '')
    if not (run.isdigit() and repo and token):
        return None, None
    api = (env.get('GITHUB_API_URL') or 'https://api.github.com').rstrip('/')
    try:
        if pedir is None:
            import requests
            pedir = requests.get
        r = pedir(f'{api}/repos/{repo}/actions/runs/{run}', timeout=20,
                  headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                           'X-GitHub-Api-Version': '2022-11-28'})
        if getattr(r, 'status_code', 0) != 200:
            return None, None
        d = r.json()
        # created_at: cuando se pidio; run_started_at: cuando arranco el intento (un relanzamiento a mano es nuevo).
        momentos = [m for m in (_fecha_iso(d.get('created_at')), _fecha_iso(d.get('run_started_at'))) if m]
        if not momentos:
            return None, None
        local = ahora()
        from email.utils import parsedate_to_datetime
        fecha = (getattr(r, 'headers', None) or {}).get('Date')
        if not fecha:
            return None, None
        servidor = parsedate_to_datetime(fecha)   # una fecha que no se entiende lanza: (None, None), abajo
        return (servidor - max(momentos)).total_seconds() / 60, (local - servidor).total_seconds() / 60
    except Exception:  # noqa: BLE001 — sin saberlo, quien llama (principal) sale en ROJO sin leer: TCG_SIN_EDAD
        return None, None


def esperar_turno(sb, ahora=_ahora, dormir=time.sleep, espera_s=ESPERA_TURNO_S):
    """(True, segundos esperados) si no hay ninguna otra lectura de TCG en marcha (una 'leyendo' de menos de TURNO), o
    tras esperar a que acabe; (False, segundos) si sigue en marcha pasado `espera_s`."""
    esperado = 0
    while True:
        t = ahora()
        leyendo = (sb.table('disp_pasada').select('id, creada_en').eq('proveedor', PROVEEDOR).eq('estado', 'leyendo')
                     .execute().data or [])
        vivas = [p for p in leyendo if _fecha_iso(p.get('creada_en')) and t - _fecha_iso(p['creada_en']) < TURNO]
        if not vivas:
            return True, esperado
        if esperado >= espera_s:
            return False, esperado
        dormir(ESPERA_TURNO_CADA_S)
        esperado += ESPERA_TURNO_CADA_S


def principal(argv, env=None, sb=None, sesion=None, dormir=None, pedir=None):
    """`pedir`: el de mentira del banco para la API de GitHub (la edad de la corrida, en la oficina); en el workflow, el de
    verdad."""
    env = os.environ if env is None else env
    rescate = argv == ['--rescate']
    if argv not in ([], ['--rescate']):
        abortar('uso: escaner2_tcg_disponibilidad.py [--rescate]')
    if not rescate and not (env.get('TCG_USER') and env.get('TCG_PASS')):
        abortar('faltan TCG_USER/TCG_PASS (secretos del repo); no se abre ninguna pasada')
    if not (env.get('SUPABASE_URL') and env.get('SUPABASE_SERVICE_KEY')):
        abortar('faltan SUPABASE_URL/SUPABASE_SERVICE_KEY; no se abre ninguna pasada')
    fichas_txt = (env.get('FICHAS_MAX') or str(FICHAS_MAX)).strip()
    listado = (env.get('LISTADO') or 'auto').strip()
    if not fichas_txt.isdigit() or listado not in ('auto', 'si', 'no'):
        abortar('FICHAS_MAX tiene que ser un número entero y LISTADO auto, si o no')
    intento_txt = (env.get('INTENTO') or '1').strip()
    if not (intento_txt.isdigit() and 1 <= int(intento_txt) <= INTENTOS):
        abortar(f'INTENTO tiene que ser un número de 1 a {INTENTOS}')
    intento = int(intento_txt)
    run_id = env.get('GITHUB_RUN_ID') or ''
    maquina = (env.get('MAQUINA') or '').strip()
    if maquina not in ('', MAQUINA_OFICINA):
        abortar(f'MAQUINA tiene que estar vacía o ser {MAQUINA_OFICINA}')
    oficina = maquina == MAQUINA_OFICINA and not rescate
    if oficina:
        edad, desfase = edad_de_la_corrida(env, pedir)
        if desfase is not None and abs(desfase) > DESFASE_MAX_MIN:
            # Con el reloj del equipo mal, las horas que la pasada deja en la base (terminada_en) serian falsas: no se lee.
            print(f"TCG_RELOJ_DESFASADO: el reloj de este equipo va {abs(desfase):.0f} min "
                  f"{'adelantado' if desfase > 0 else 'atrasado'} respecto a GitHub (más de {DESFASE_MAX_MIN}); no se lee "
                  f"hasta que se ponga en hora.", flush=True)
            return 1
        if edad is None:
            # Sin la edad ni la hora de GitHub no se puede saber si es una corrida atrasada ni si el reloj va bien.
            print("TCG_SIN_EDAD: no se ha podido preguntar a GitHub cuándo se pidió esta corrida (ni su hora); no se lee.",
                  flush=True)
            return 1
        if edad > EDAD_MAXIMA_MIN:
            print(f"TCG_CORRIDA_VIEJA: esta corrida se pidió hace {int(edad)} min según la hora de GitHub (más de "
                  f"{EDAD_MAXIMA_MIN}: el equipo estaba apagado o la máquina ocupada; el reloj del equipo va "
                  f"{'¿?' if desfase is None else f'{desfase:+.1f} min'} respecto a GitHub); no se lee. La base ya la cuenta "
                  f"como perdida y la siguiente prevista está cerca.", flush=True)
            return 0
    if sb is None:
        from escaner2_base import cliente
        sb = cliente(env['SUPABASE_URL'], env['SUPABASE_SERVICE_KEY'])
    if rescate:
        try:
            rescatar(sb, run_id)
        except Exception as ex:
            abortar(f'el rescate ha fallado ({type(ex).__name__})')
        return 0
    # (Encargo TO) Las dos lecturas horarias, la de la oficina y la de GitHub, esperan a otra lectura de TCG viva: los grupos
    # de concurrency son por repo y no se ven. Mirar e insertar no es atomico: dos que miran en el mismo segundo pueden
    # abrir las dos (queda dicho en el parte).
    try:
        libre, esperado = esperar_turno(sb, dormir=dormir or time.sleep)
    except Exception as ex:  # noqa: BLE001 — 🔴 solo el tipo: el texto puede llevar la respuesta de la base
        print(f"TCG_NO_EJECUTADA: no se ha podido mirar si hay otra lectura de TCG en marcha ({type(ex).__name__}); no se "
              f"abre ninguna pasada.", flush=True)
        return 1
    if not libre:
        # ROJO: esta lectura prevista no se hace (en fin de semana, la unica del dia); el vigilante la cuenta como perdida.
        print(f"TCG_OTRA_EN_MARCHA: otra lectura de TCG sigue en marcha tras esperar {esperado} s; esta no lee (no "
              f"se lee a la vez) y sale en ROJO.", flush=True)
        return 1
    if esperado:
        print(f">>> TURNO: había otra lectura de TCG en marcha; ha acabado tras {esperado} s.", flush=True)

    from escaner2_tcg_web import Web, sesion_de_verdad
    web = Web(sesion if sesion is not None else sesion_de_verdad(), **({'dormir': dormir} if dormir else {}))
    ahora = _ahora()
    codigo, estado, catalogo, guardados, pid, previos = pasada(sb, web, run_id, env['TCG_USER'], env['TCG_PASS'], ahora,
                                                               intento=intento, oficina=oficina)
    if estado == 'pared':
        # (19-nov-2026) El workflow lee esto y lanza la pasada otra vez, en una ejecucion nueva (otra maquina).
        salida = env.get('GITHUB_OUTPUT')
        if not salida:
            print(">>> OTRA MÁQUINA: sin GITHUB_OUTPUT no se puede pedir el siguiente intento; sale en rojo.", flush=True)
            return 1
        with open(salida, 'a', encoding='utf-8') as fh:
            fh.write(f'pared=1\nsiguiente={intento + 1}\n')
        return 0
    if estado == 'corte':
        return codigo
    if estado not in ('aplicada', 'al_dia') or catalogo is None:
        print(">>> TRAMOS: no se leen (la pasada no ha entendido el Excel o la web no deja).", flush=True)
        return codigo or 1
    # 5 bis · (encargo T4) las novedades de Funko, con la pasada aplicada y antes del lector (no esperan a sus fichas).
    if estado == 'aplicada':
        if not novedades(sb, pid, run_id, valorar=not oficina):
            codigo = 1
        elif oficina:
            print(f">>> NOVEDADES: seleccionadas en la base, sin valorar aquí; las valora {WORKFLOW_VALORAR} (reloj) o las "
                  f"cuentas de novedades de TCG (a y 45).", flush=True)

    hacer_listado = toca_listado(listado, ahora.astimezone(ZoneInfo('Europe/Madrid')))
    try:
        r = leer_tramos_web(sb, web, catalogo, guardados, run_id, int(fichas_txt), hacer_listado,
                            imposibles_previos=previos[0], leidas_previas=previos[1])
    except Exception as ex:  # noqa: BLE001 — 🔴 solo el tipo: el texto puede llevar una URL o una fila
        print(f"TCG_TRAMOS_NO_HECHOS: la foto sigue como ha quedado; el lector ha fallado ({type(ex).__name__}).",
              flush=True)
        return 1
    print(f">>> TRAMOS: listado {'sí' if hacer_listado else 'no'} ({r['listado_paginas']} páginas, {r['tarjetas']} "
          f"tarjetas, {r['desajustes']} ya no cuadran) · fichas pendientes {r['pendientes']}, pedidas {r['pedidas']} "
          f"(máximo {fichas_txt}) · leídas bien {r['ok']} (con tramo de más de 1 ud {r['con_tramo']}) · sin ficha "
          f"{r['sin_ficha']} · de otro EAN {r['otro_ean']} · sin precio en el Excel {r['sin_precio_excel']} · "
          f"{r['segundos']} s · peticiones a la web en la corrida {web.peticiones} · dato imposible "
          f"{r['dato_imposible']} de {r['leidas']} leídas", flush=True)
    if r['parada']:
        print(f"TCG_TRAMOS_PARADO: {r['parada']}. Lo leído queda guardado; ningún cociente inventado.", flush=True)
        avisar(f"⚠️ Escáner 2 · TCG: el lector de tramos se ha parado ({r['parada']}). Fichas leídas bien en esta "
               f"corrida: {r['ok']} (guardadas). Ningún cociente inventado; la foto de TCG sigue con lo que tenía.")
        return 1
    return codigo


def rescatar(sb, run_id):
    """Si el run muere a medias, SOLO la pasada de ESTE run, de TCG, y solo si sigue leyendo, queda 'fallida'."""
    if not run_id.isdigit():
        abortar('sin GITHUB_RUN_ID: no se sabe qué pasada es de este run')
    res = (sb.table('disp_pasada').select('id').eq('run_id', int(run_id)).eq('proveedor', PROVEEDOR)
             .eq('estado', 'leyendo').execute())
    for f in res.data or []:
        _cerrar(sb, f['id'], 'fallida', f'el run {run_id} terminó sin cerrar la pasada (tope de tiempo, cancelación o '
                                         f'caída); mira su log en Actions')
    print(f">>> RESCATE disp_pasada: {len(res.data or [])} pasada(s) de TCG de este run pasan de 'leyendo' a 'fallida'.")


if __name__ == '__main__':
    try:
        codigo = principal(sys.argv[1:])
    except SystemExit:
        raise
    except BaseException as ex:  # noqa: BLE001 — 🔴 nada de trazas: pueden llevar la respuesta de la web
        print(f"TCG_NO_EJECUTADA: error inesperado ({type(ex).__name__})")
        sys.exit(1)
    sys.exit(codigo)
