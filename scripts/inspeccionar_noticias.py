
import json
from pathlib import Path

ruta = (
    Path(__file__).resolve().parent.parent
    / "noticias"
    / "noticias_evaluacion.json"
)

with open(ruta, "r", encoding="utf-8") as archivo:
    datos = json.load(archivo)

busqueda = "Causal clustering"

for noticia in datos["noticias"]:

    original = noticia["noticia_original"]

    if busqueda.lower() in original.get("titulo_original", "").lower():

        print("\n" + "=" * 60)
        print("NOTICIA ENCONTRADA")
        print("=" * 60)

        print("\nTÍTULO:")
        print(original.get("titulo_original", ""))

        print("\nDESCRIPCIÓN ORIGINAL:")
        print(original.get("descripcion_original", ""))

        print("\nTIPO ASIGNADO:")
        print(noticia["preanalisis"]["tipo_contenido"])

        break

else:
    print("No se encontró la noticia.")
