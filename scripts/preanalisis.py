
import json
import re
from pathlib import Path
from datetime import datetime, timezone
FECHA_EVALUACION = datetime.now(timezone.utc).isoformat()


# ==================================================
# RUTAS
# ==================================================

CARPETA_PROYECTO = Path(__file__).resolve().parent.parent

ARCHIVO_NOTICIAS = (
    CARPETA_PROYECTO / "noticias" / "noticias_recientes.json"
)

ARCHIVO_CRITERIOS = (
    CARPETA_PROYECTO / "scripts" / "criterios_editoriales.json"
)

ARCHIVO_SALIDA = (
    CARPETA_PROYECTO / "noticias" / "noticias_evaluacion.json"
)



# ==================================================
# CONFIGURACIÓN DE CLASIFICACIÓN
# ==================================================

# Clasificación orientativa según la fuente.
# No representa una decisión editorial definitiva.

TIPO_POR_FUENTE = {
    "arXiv Mathematics": "investigacion_original",
    "Conecta Tec": "noticia_institucional",
    "ANUIES": "noticia_institucional",
    "ScienceDaily": "divulgacion_cientifica",
    "NASA": "divulgacion_cientifica",
    "Quanta Magazine": "divulgacion_cientifica",
    "OpenAI": "comunicado",
    "MIT Technology Review": "divulgacion_cientifica",
    "Mathematical Association of America": "divulgacion_cientifica"
}

# Indicadores explícitos que permiten corregir
# la clasificación orientativa de la fuente.

INDICADORES_TIPO = {
    "opinion": [
        r"\(opinión\)",
        r"\(opinion\)",
        r"columna de opinión",
        r"columna de opinion",
        r"editorial",
        r"punto de vista"
    ],

    "entrevista": [
        r"entrevista",
        r"interview",
        r"conversación con",
        r"dialoga con"
    ],

    "revision_cientifica": [
        r"systematic review",
        r"literature review",
        r"review article",
        r"revisión sistemática",
        r"revision sistematica",
        r"revisión bibliográfica",
        r"revision bibliografica",
    ],

    "investigacion_original": [
        r"original research",
        r"artículo de investigación original",
        r"articulo de investigacion original"
    ],

    "comunicado": [
        r"press release",
        r"comunicado oficial",
        r"comunicado de prensa"
    ]
}

CATEGORIAS_VALIDAS = {
    "educacion",
    "investigacion",
    "matematicas",
    "ciencias",
    "inteligencia-artificial"
}



# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

def cargar_json(ruta):
    with open(ruta, "r", encoding="utf-8") as archivo:
        return json.load(archivo)


def guardar_json(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(
            datos,
            archivo,
            ensure_ascii=False,
            indent=2
        )


def normalizar(texto):
    return str(texto or "").lower().strip()



def identificar_tipo(noticia):

    titulo = normalizar(
        noticia.get("titulo_original", "")
    )

    descripcion = normalizar(
        noticia.get("descripcion_original", "")
    )

    fuente = noticia.get("fuente", "")

    # 1. Buscar indicadores explícitos en el título.

    for tipo, patrones in INDICADORES_TIPO.items():

        for patron in patrones:

            if re.search(patron, titulo):
                return tipo

    # 2. Identificar posibles revisiones científicas de arXiv.

    if fuente == "arXiv Mathematics":

        texto = titulo + " " + descripcion[:1500]

        for patron in INDICADORES_TIPO["revision_cientifica"]:

            if re.search(patron, texto):
                return "revision_cientifica"

    # 3. Utilizar la clasificación orientativa de la fuente.

    tipo_fuente = TIPO_POR_FUENTE.get(fuente)

    if tipo_fuente:
        return tipo_fuente

    # 4. Conservar una categoría neutral si no hay información.

    return "otro"



def detectar_alertas(noticia):
    alertas = []

    titulo = normalizar(noticia.get("titulo_original"))
    descripcion = normalizar(
        noticia.get("descripcion_original")
    )
    enlace = normalizar(noticia.get("enlace_original"))
    fecha = noticia.get("fecha_publicacion")
    categoria = noticia.get("categoria_id")

    if not titulo:
        alertas.append("Título ausente.")

    if not descripcion:
        alertas.append("Descripción ausente.")

    elif len(descripcion) < 300:
        alertas.append(
            "Descripción breve: puede ser insuficiente "
            "para evaluar el contenido."
        )

    if not enlace.startswith(("http://", "https://")):
        alertas.append("Enlace original ausente o no válido.")

    if not fecha:
        alertas.append("Fecha de publicación ausente.")

    if categoria not in CATEGORIAS_VALIDAS:
        alertas.append(
            "Categoría no reconocida o pendiente de revisión."
        )

    if len(titulo) < 15:
        alertas.append("Título demasiado breve.")

    return alertas


def evaluar_dimension(valoracion, justificacion):
    return {
        "valoracion": valoracion,
        "justificacion": justificacion,
        "evidencia_consultada": []
    }



def obtener_criterios_editoriales(criterios):

    evaluacion = criterios.get("evaluacion_editorial", {})

    dimensiones = evaluacion.get("dimensiones", [])
    valoraciones = evaluacion.get("valoraciones", [])
    reglas = evaluacion.get("reglas_de_decision", {})

    return {
        "dimensiones": dimensiones,
        "valoraciones": valoraciones,
        "reglas_de_decision": reglas
    }


def analizar_noticia(noticia, criterios_editoriales):
    dimensiones = criterios_editoriales["dimensiones"]

    criterios_por_dimension = {
        dimension["id"]: dimension["criterios"]
        for dimension in dimensiones
    }

    tipo = identificar_tipo(noticia)
    alertas = detectar_alertas(noticia)

    titulo = noticia.get("titulo_original", "")
    descripcion = noticia.get("descripcion_original", "")
    fuente = noticia.get("fuente", "")
    categoria = noticia.get("categoria_id", "")

    # Evaluaciones preliminares.
    # No sustituyen la revisión del artículo original.

    confiabilidad = evaluar_dimension(
        "no_verificable",
        "La fuente y el enlace están registrados. "
        "Aún no se ha verificado directamente el contenido "
        "original ni la autoría."
    )

    relevancia = evaluar_dimension(
        "parcial" if categoria in CATEGORIAS_VALIDAS
        else "no_verificable",
        "La categoría registrada permite identificar "
        "una posible relación temática. "
        "La contribución académica requiere revisión."
    )

    calidad_evidencia = evaluar_dimension(
        "no_verificable",
        "El preanálisis no comprueba datos, metodología, "
        "resultados ni correspondencia entre evidencia y afirmaciones."
    )

    claridad_rigor = evaluar_dimension(
        "no_verificable",
        "Se dispone del título y la descripción del RSS, "
        "pero todavía no se ha contrastado el contenido "
        "con la publicación original."
    )

    pertinencia = evaluar_dimension(
        "parcial" if categoria in CATEGORIAS_VALIDAS
        else "no_verificable",
        "La categoría registrada parece pertinente "
        "para el ámbito académico del proyecto. "
        "Se requiere confirmar su correspondencia con el contenido."
    )

    # La selección es preliminar: no equivale a aprobación.
    # Si hay información insuficiente, permanece en revisión.

    estado = "requiere_revision"

    observaciones = [
        "Preanálisis automatizado mediante reglas locales.",
        "No se utilizó una API ni un modelo de inteligencia artificial.",
        "La evaluación editorial definitiva requiere revisión humana."
    ]

    if not descripcion or len(descripcion) < 300:
        observaciones.append(
            "Se recomienda consultar el artículo original "
            "antes de emitir una valoración editorial."
        )

    return {
        "noticia_original": noticia,

        "preanalisis": {
            "tipo_contenido": tipo,
            "clasificacion_automatica": True,
            "observaciones": observaciones,
            "alertas": alertas
        },

        "evaluacion_editorial": {
            "confiabilidad": confiabilidad,
            "relevancia_academica": relevancia,
            "calidad_evidencia": calidad_evidencia,
            "claridad_rigor": claridad_rigor,
            "pertinencia_tematica": pertinencia,
            "estado": estado,
            "observaciones_generales": [
                "Evaluación preliminar pendiente de revisión."
            ]
        },

        "revision_humana": {
            "estado": "pendiente",
            "decision": None,
            "observaciones": "",
            "fecha_revision": None
        }
    }


# ==================================================
# PROCESO PRINCIPAL
# ==================================================

def main():

    print("\n" + "=" * 55)
    print("PANORAMA ACADÉMICO")
    print("FILTRO 2 - PREANÁLISIS EDITORIAL")
    print("=" * 55)

    if not ARCHIVO_NOTICIAS.exists():
        print("\nERROR: No se encontró noticias_recientes.json.")
        return

    if not ARCHIVO_CRITERIOS.exists():
        print("\nERROR: No se encontró criterios_editoriales.json.")
        return

    criterios = cargar_json(ARCHIVO_CRITERIOS)
    datos = cargar_json(ARCHIVO_NOTICIAS)

    noticias = datos.get("noticias", [])

    print("\nNoticias recibidas:", len(noticias))
    print("Criterios editoriales:", "Cargados correctamente")

    resultados = []

    for numero, noticia in enumerate(noticias, start=1):

        resultado = analizar_noticia(noticia)
        resultados.append(resultado)

        if numero % 100 == 0:
            print(f"Procesadas: {numero}/{len(noticias)}")

    salida = {
        "proyecto": "Panorama Académico",
        "filtro": "Filtro 2 - Evaluación editorial",
        "version_criterios": "1.0",
        "fecha_evaluacion": FECHA_EVALUACION,
        "total_procesadas": len(resultados),
        "total_seleccionadas": 0,
        "total_revision": len(resultados),
        "total_descartadas": 0,
        "noticias": resultados
    }

    guardar_json(ARCHIVO_SALIDA, salida)

    print("\n" + "=" * 55)
    print("RESULTADOS DEL PREANÁLISIS")
    print("=" * 55)

    print("Noticias procesadas:", len(resultados))
    print("Requieren revisión:", len(resultados))
    print("Archivo generado:", ARCHIVO_SALIDA.name)

    print("\nProceso terminado correctamente.")


if __name__ == "__main__":
    main()
