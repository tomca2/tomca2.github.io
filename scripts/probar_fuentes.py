
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
import ssl
import certifi

contexto_ssl = ssl.create_default_context(cafile=certifi.where())


# --------------------------------------------------
# RUTAS DEL PROYECTO
# --------------------------------------------------

CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
ARCHIVO_FUENTES = CARPETA_PROYECTO / "scripts" / "fuentes.json"


# --------------------------------------------------
# FUNCIONES AUXILIARES
# --------------------------------------------------

def nombre_etiqueta(elemento):
    """Obtiene el nombre de una etiqueta XML, incluso si tiene namespace."""
    return elemento.tag.split("}")[-1].lower()


def obtener_texto(elemento, etiqueta):
    """Busca el texto de una etiqueta dentro de un elemento XML."""
    for hijo in elemento.iter():
        if nombre_etiqueta(hijo) == etiqueta.lower():
            return (hijo.text or "").strip()
    return ""




def comprobar_fuente(fuente):
    """Descarga y comprueba que una fuente contiene noticias."""

    url = fuente["url"]

    solicitud = urllib.request.Request(
        url,
        headers={"User-Agent": "PanoramaAcademico/1.0"}
    )

    try:
        with urllib.request.urlopen(
            solicitud,
            timeout=25,
            context=contexto_ssl
        ) as respuesta:
            contenido = respuesta.read()

        raiz = ET.fromstring(contenido)

        elementos = [
            elemento
            for elemento in raiz.iter()
            if nombre_etiqueta(elemento) in ("item", "entry")
        ]

        if not elementos:
            return "SIN NOTICIAS", 0, ""

        primera_noticia = elementos[0]
        titulo = obtener_texto(primera_noticia, "title")

        return "OK", len(elementos), titulo

    except urllib.error.HTTPError as error:
        return f"ERROR HTTP {error.code}", 0, ""

    except urllib.error.URLError as error:
        return f"ERROR DE CONEXIÓN: {error.reason}", 0, ""

    except ET.ParseError as error:
        return f"XML NO VÁLIDO: {error}", 0, ""

    except Exception as error:
        return f"ERROR: {error}", 0, ""




# --------------------------------------------------
# PROCESO PRINCIPAL
# --------------------------------------------------

def main():

    print("\n==========================================")
    print("   PANORAMA ACADÉMICO")
    print("   COMPROBACIÓN DE FUENTES RSS")
    print("==========================================\n")

    with open(ARCHIVO_FUENTES, "r", encoding="utf-8") as archivo:
        configuracion = json.load(archivo)

    total = 0
    funcionando = 0

    for categoria in configuracion["categorias"]:

        print(f"\n{categoria['nombre'].upper()}")
        print("-" * 50)

        for fuente in categoria["fuentes"]:

            total += 1

            estado, cantidad, titulo = comprobar_fuente(fuente)

            if estado == "OK":
                funcionando += 1

            print(f"\nFuente: {fuente['nombre']}")
            print(f"Estado: {estado}")
            print(f"Noticias encontradas: {cantidad}")

            if titulo:
                print(f"Primera noticia: {titulo}")

    print("\n==========================================")
    print("RESUMEN DE LA COMPROBACIÓN")
    print("==========================================")
    print(f"Fuentes revisadas: {total}")
    print(f"Fuentes funcionando: {funcionando}")
    print(f"Fuentes con problemas: {total - funcionando}")
    print("==========================================\n")


if __name__ == "__main__":
    main()
