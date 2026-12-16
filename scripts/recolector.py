
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
import re
import ssl
import certifi
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode


# --------------------------------------------------
# CONFIGURACIÓN
# --------------------------------------------------

CONTEXTO_SSL = ssl.create_default_context(cafile=certifi.where())

CARPETA_PROYECTO = Path(__file__).resolve().parent.parent

ARCHIVO_FUENTES = CARPETA_PROYECTO / "scripts" / "fuentes.json"

CARPETA_NOTICIAS = CARPETA_PROYECTO / "noticias"

# Archivos de almacenamiento
ARCHIVO_SALIDA = CARPETA_NOTICIAS / "noticias_capturadas.json"

ARCHIVO_RECIENTES = CARPETA_NOTICIAS / "noticias_recientes.json"

ARCHIVO_HISTORICO = CARPETA_NOTICIAS / "archivo_historico.json"

ARCHIVO_REVISION = CARPETA_NOTICIAS / "noticias_revision.json"


# Configuración del filtro de actualidad
DIAS_ACTUALIDAD = 30


# Configuración de descarga
USER_AGENT = "PanoramaAcademico/1.0"
TIEMPO_ESPERA = 25


# --------------------------------------------------
# FUNCIONES AUXILIARES
# --------------------------------------------------

def nombre_etiqueta(elemento):
    """Obtiene el nombre de una etiqueta XML sin namespace."""
    return elemento.tag.split("}")[-1].lower()


def buscar_elemento(elemento, etiquetas):
    """Busca el primer elemento que coincida con las etiquetas."""
    for hijo in elemento.iter():
        if nombre_etiqueta(hijo) in etiquetas:
            return hijo

    return None


def obtener_texto(elemento, etiquetas):
    """Extrae el texto de una etiqueta XML."""
    encontrado = buscar_elemento(elemento, etiquetas)

    if encontrado is None:
        return ""

    texto = "".join(encontrado.itertext())
    return limpiar_html(texto)


def limpiar_html(texto):
    """Elimina etiquetas HTML y normaliza espacios."""
    if not texto:
        return ""

    texto = unescape(texto)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"\s+", " ", texto)

    return texto.strip()


def obtener_enlace(elemento):
    """Obtiene el enlace de una noticia RSS o Atom."""

    for hijo in elemento:
        if nombre_etiqueta(hijo) == "link":

            # RSS
            if hijo.text and hijo.text.strip():
                return hijo.text.strip()

            # Atom
            enlace = hijo.attrib.get("href", "")
            relacion = hijo.attrib.get("rel", "alternate")

            if enlace and relacion == "alternate":
                return enlace

    return ""


def normalizar_fecha(fecha):
    """Convierte las fechas RSS o Atom a formato ISO 8601."""

    if not fecha:
        return None

    try:
        fecha_convertida = parsedate_to_datetime(fecha)

        if fecha_convertida.tzinfo is None:
            fecha_convertida = fecha_convertida.replace(
                tzinfo=timezone.utc
            )

        return fecha_convertida.isoformat()

    except (TypeError, ValueError, OverflowError):
        pass

    try:
        fecha_convertida = datetime.fromisoformat(
            fecha.replace("Z", "+00:00")
        )

        if fecha_convertida.tzinfo is None:
            fecha_convertida = fecha_convertida.replace(
                tzinfo=timezone.utc
            )

        return fecha_convertida.isoformat()

    except (TypeError, ValueError):
        return None


def obtener_fecha(elemento):
    """Busca las fechas habituales de RSS y Atom."""

    fecha = obtener_texto(
        elemento,
        {"pubdate", "published", "updated", "date"}
    )

    return normalizar_fecha(fecha)


def obtener_noticias_xml(contenido):
    """Extrae los elementos item o entry de un canal RSS o Atom."""

    raiz = ET.fromstring(contenido)

    return [
        elemento
        for elemento in raiz.iter()
        if nombre_etiqueta(elemento) in {"item", "entry"}
    ]


# --------------------------------------------------
# DESCARGA DE FUENTES
# --------------------------------------------------

def descargar_fuente(fuente):

    url = fuente["url"]

    solicitud = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT}
    )

    with urllib.request.urlopen(
        solicitud,
        timeout=TIEMPO_ESPERA,
        context=CONTEXTO_SSL
    ) as respuesta:

        contenido = respuesta.read()

    return obtener_noticias_xml(contenido)


# --------------------------------------------------
# EXTRACCIÓN DE NOTICIAS
# --------------------------------------------------

def extraer_noticia(elemento, categoria, fuente):

    titulo = obtener_texto(elemento, {"title"})
    enlace = obtener_enlace(elemento)

    descripcion = obtener_texto(
        elemento,
        {"description", "summary", "content"}
    )

    fecha = obtener_fecha(elemento)

    return {
        "titulo_original": titulo,
        "enlace_original": enlace,
        "fecha_publicacion": fecha,
        "descripcion_original": descripcion,
        "fuente": fuente["nombre"],
        "categoria_id": categoria["id"],
        "categoria": categoria["nombre"],
        "idioma_original": fuente.get("idioma", "desconocido"),
        "pais": fuente.get("pais"),
        "prioridad_fuente": fuente.get("prioridad", 99),
        "fecha_captura": datetime.now(timezone.utc).isoformat()
    }



# --------------------------------------------------
# NORMALIZAR ENLACES
# --------------------------------------------------

def normalizar_enlace(enlace):
    """
    Normaliza una URL para identificar publicaciones duplicadas.
    Elimina parámetros de seguimiento y fragmentos.
    """

    if not enlace:
        return ""

    try:
        partes = urlsplit(enlace.strip())

        parametros_excluidos = {
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_term",
            "utm_content",
            "fbclid",
            "gclid"
        }

        parametros = [
            (clave, valor)
            for clave, valor in parse_qsl(partes.query)
            if clave.lower() not in parametros_excluidos
        ]

        consulta = urlencode(parametros)

        return urlunsplit((
            partes.scheme.lower(),
            partes.netloc.lower(),
            partes.path.rstrip("/"),
            consulta,
            ""
        ))

    except ValueError:
        return enlace.strip()


# --------------------------------------------------
# CLASIFICAR PUBLICACIONES POR ACTUALIDAD
# --------------------------------------------------

def clasificar_actualidad(noticia, fecha_referencia):
    """
    Clasifica una publicación como reciente, histórica
    o pendiente de revisión.
    """

    fecha_texto = noticia.get("fecha_publicacion")

    if not fecha_texto:
        return "revision"

    try:
        fecha = datetime.fromisoformat(
            fecha_texto.replace("Z", "+00:00")
        )

        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)

        fecha = fecha.astimezone(timezone.utc)

    except (TypeError, ValueError):
        return "revision"

    if fecha > fecha_referencia:
        return "revision"

    limite = fecha_referencia - timedelta(days=DIAS_ACTUALIDAD)

    if fecha >= limite:
        return "reciente"

    return "historico"


# --------------------------------------------------
# VALIDAR INFORMACIÓN BÁSICA
# --------------------------------------------------

def validar_noticia(noticia):
    """
    Comprueba que la publicación tenga título,
    enlace válido y descripción suficiente.
    """

    problemas = []

    titulo = noticia.get("titulo_original", "").strip()
    enlace = noticia.get("enlace_original", "").strip()
    descripcion = noticia.get("descripcion_original", "").strip()

    if not titulo:
        problemas.append("Título ausente")

    if not enlace:
        problemas.append("Enlace ausente")

    else:
        try:
            partes = urlsplit(enlace)

            if partes.scheme not in {"http", "https"} or not partes.netloc:
                problemas.append("Enlace no válido")

        except ValueError:
            problemas.append("Enlace no válido")

    if len(descripcion) < 40:
        problemas.append("Descripción insuficiente")

    return problemas


# --------------------------------------------------
# EVITAR NOTICIAS DUPLICADAS
# --------------------------------------------------

def eliminar_duplicados(noticias):
    """
    Elimina publicaciones duplicadas mediante URL normalizada.
    Si no hay URL, utiliza título, fuente y fecha como referencia.
    """

    noticias_unicas = {}

    for noticia in noticias:

        enlace = normalizar_enlace(
            noticia.get("enlace_original", "")
        )

        if enlace:
            clave = ("url", enlace)

        else:
            titulo = noticia.get("titulo_original", "").strip().lower()
            fuente = noticia.get("fuente", "").strip().lower()
            fecha = noticia.get("fecha_publicacion") or ""

            if titulo or fuente or fecha:
                clave = ("datos", titulo, fuente, fecha)
            else:
                # Si no hay datos identificables, conservamos el registro.
                clave = ("sin_datos", len(noticias_unicas))

        if clave not in noticias_unicas:
            noticias_unicas[clave] = noticia

    return list(noticias_unicas.values())


# --------------------------------------------------
# GUARDAR RESULTADOS
# --------------------------------------------------

def guardar_noticias(noticias):

    resultado = {
        "fecha_captura": datetime.now(timezone.utc).isoformat(),
        "total_noticias": len(noticias),
        "noticias": noticias
    }

    ARCHIVO_SALIDA.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with ARCHIVO_SALIDA.open("w", encoding="utf-8") as archivo:
        json.dump(
            resultado,
            archivo,
            ensure_ascii=False,
            indent=2
        )


# --------------------------------------------------
# LEER ARCHIVOS EXISTENTES
# --------------------------------------------------

def leer_noticias_archivo(ruta):
    """
    Lee las publicaciones de un archivo JSON.
    Si el archivo todavía no existe, devuelve una lista vacía.
    """

    if not ruta.exists():
        return []

    with ruta.open("r", encoding="utf-8") as archivo:
        contenido = json.load(archivo)

    return contenido.get("noticias", [])


# --------------------------------------------------
# GUARDAR RESULTADOS DE UN FILTRO
# --------------------------------------------------

def guardar_resultado(ruta, noticias):
    """
    Guarda una colección de publicaciones en formato JSON.
    """

    resultado = {
        "fecha_actualizacion": datetime.now(timezone.utc).isoformat(),
        "total_noticias": len(noticias),
        "noticias": noticias
    }

    ruta.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with ruta.open("w", encoding="utf-8") as archivo:
        json.dump(
            resultado,
            archivo,
            ensure_ascii=False,
            indent=2
        )


# --------------------------------------------------
# ACUMULAR ARCHIVO HISTÓRICO
# --------------------------------------------------

def acumular_historico(noticias_nuevas):
    """
    Acumula publicaciones históricas sin perder registros anteriores
    ni duplicar publicaciones.
    """

    noticias_existentes = leer_noticias_archivo(
        ARCHIVO_HISTORICO
    )

    # Los registros anteriores tienen prioridad.
    historico_actualizado = eliminar_duplicados(
        noticias_existentes + noticias_nuevas
    )

    guardar_resultado(
        ARCHIVO_HISTORICO,
        historico_actualizado
    )

    return historico_actualizado



# --------------------------------------------------
# PROCESO PRINCIPAL
# --------------------------------------------------

def main():

    print("\n==========================================")
    print("       PANORAMA ACADÉMICO")
    print("       RECOLECTOR DE NOTICIAS")
    print("==========================================\n")

    # Fecha de referencia para el filtro
    fecha_referencia = datetime.now(timezone.utc)

    with ARCHIVO_FUENTES.open(
        "r",
        encoding="utf-8"
    ) as archivo:

        configuracion = json.load(archivo)


   # Recuperar publicaciones recientes de ejecuciones anteriores
    noticias_recientes_anteriores = leer_noticias_archivo(
        ARCHIVO_RECIENTES
    )

    # Recuperar publicaciones que quedaron pendientes de revisión
    noticias_revision_anteriores = leer_noticias_archivo(
        ARCHIVO_REVISION
    )

    noticias = []

    fuentes_revisadas = 0
    fuentes_correctas = 0
    fuentes_con_error = 0

    # --------------------------------------------------
    # RECOLECCIÓN
    # --------------------------------------------------

    for categoria in configuracion["categorias"]:

        print(f"\n{categoria['nombre'].upper()}")
        print("-" * 50)

        for fuente in categoria["fuentes"]:

            fuentes_revisadas += 1

            print(f"\nConsultando: {fuente['nombre']}")

            try:

                elementos = descargar_fuente(fuente)

                noticias_fuente = []

                for elemento in elementos:

                    noticia = extraer_noticia(
                        elemento,
                        categoria,
                        fuente
                    )

                    if noticia:
                        noticias_fuente.append(noticia)

                noticias.extend(noticias_fuente)

                fuentes_correctas += 1

                print("Estado: OK")
                print(
                    f"Publicaciones encontradas: "
                    f"{len(noticias_fuente)}"
                )

            except urllib.error.HTTPError as error:

                fuentes_con_error += 1
                print(f"Error HTTP: {error.code}")

            except urllib.error.URLError as error:

                fuentes_con_error += 1
                print(f"Error de conexión: {error.reason}")

            except ET.ParseError as error:

                fuentes_con_error += 1
                print(f"Error XML: {error}")

            except Exception as error:

                fuentes_con_error += 1
                print(f"Error: {error}")

    # --------------------------------------------------
    # ELIMINAR DUPLICADOS Y RECUPERAR PUBLICACIONES
    # --------------------------------------------------

    # Primero conservamos las noticias capturadas en esta ejecución.
    noticias_capturadas = eliminar_duplicados(noticias)

    # Combinamos las publicaciones nuevas con las recientes anteriores.
    # Las nuevas tienen prioridad si existe alguna coincidencia.
    noticias_para_filtrar = eliminar_duplicados(
        noticias_capturadas
        + noticias_recientes_anteriores
        + noticias_revision_anteriores
    )

    # --------------------------------------------------
    # CLASIFICAR PUBLICACIONES
    # --------------------------------------------------

    noticias_recientes = []
    noticias_historicas = []
    noticias_revision = []

    for noticia in noticias_para_filtrar:

        # Eliminar el motivo anterior para volver a evaluar el registro.
        noticia.pop("motivos_revision", None)
        
        problemas = validar_noticia(noticia)

        # Si existen problemas técnicos, pasa a revisión.
        if problemas:

            noticia["motivos_revision"] = problemas
            noticias_revision.append(noticia)
            continue

        clasificacion = clasificar_actualidad(
            noticia,
            fecha_referencia
        )

        if clasificacion == "reciente":

            noticias_recientes.append(noticia)

        elif clasificacion == "historico":

            noticias_historicas.append(noticia)

        else:

            noticia["motivos_revision"] = [
                "Fecha ausente o inválida, o fecha futura"
            ]

            noticias_revision.append(noticia)

    # --------------------------------------------------
    # GUARDAR RESULTADOS
    # --------------------------------------------------

    # Conserva todas las publicaciones capturadas
    guardar_noticias(noticias_capturadas)

    # Guarda las publicaciones recientes de esta ejecución
    guardar_resultado(
        ARCHIVO_RECIENTES,
        noticias_recientes
    )

    # Acumula las publicaciones antiguas
    historico_actualizado = acumular_historico(
        noticias_historicas
    )

    # Guarda los registros que requieren revisión
    guardar_resultado(
        ARCHIVO_REVISION,
        noticias_revision
    )

    # --------------------------------------------------
    # INFORME FINAL
    # --------------------------------------------------

    print("\n==========================================")
    print("RESUMEN DE LA RECOLECCIÓN Y FILTRADO")
    print("==========================================")

    print(f"Fuentes revisadas: {fuentes_revisadas}")
    print(f"Fuentes correctas: {fuentes_correctas}")
    print(f"Fuentes con errores: {fuentes_con_error}")

    print("\nPUBLICACIONES CAPTURADAS")
    print(f"Total: {len(noticias)}")

    print("\nRESULTADOS DEL FILTRO 1")
    print(f"Publicaciones recientes: {len(noticias_recientes)}")
    print(f"Publicaciones históricas nuevas: {len(noticias_historicas)}")
    print(f"Total del archivo histórico: {len(historico_actualizado)}")
    print(f"Publicaciones para revisión: {len(noticias_revision)}")

    print("\nARCHIVOS GENERADOS")
    print(ARCHIVO_SALIDA)
    print(ARCHIVO_RECIENTES)
    print(ARCHIVO_HISTORICO)
    print(ARCHIVO_REVISION)

    print("\n==========================================\n")
if __name__ == "__main__":
    main()


