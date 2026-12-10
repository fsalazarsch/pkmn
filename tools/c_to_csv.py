
import re
import xml.etree.ElementTree as ET
from pathlib import Path

WIDTH = 24
HEIGHT = 19

BASE = Path(__file__).parent
SOURCE = BASE / "pallet_town_map.c"
TILESET = BASE / "TILES.tsx"
OUTPUT = BASE / "pallet_town.tmx"


def extract_layer(source, name):
    # Eliminar comentarios C para no interpretar números de comentarios.
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"//.*", "", source)

    match = re.search(r"\b" + re.escape(name) + r"\b", source)

    if not match:
        raise ValueError(f"No se encontró {name}")

    # Localizar el inicializador del arreglo.
    equals = source.find("=", match.end())
    opening = source.find("{", equals)

    if equals == -1 or opening == -1:
        raise ValueError(f"Inicializador no encontrado: {name}")

    depth = 1
    end = opening + 1

    while end < len(source) and depth:
        if source[end] == "{":
            depth += 1
        elif source[end] == "}":
            depth -= 1
        end += 1

    if depth != 0:
        raise ValueError(f"Inicializador incompleto: {name}")

    content = source[opening + 1:end - 1]

    # Extraer las filas del arreglo bidimensional.
    rows = re.findall(r"\{([^{}]*)\}", content)

    result = []

    for row in rows:
        values = [int(x) for x in re.findall(r"-?\d+", row)]
        if values:
            result.append(values)

    if len(result) != HEIGHT:
        raise ValueError(
            f"{name}: se esperaban {HEIGHT} filas, "
            f"se encontraron {len(result)}"
        )

    for i, row in enumerate(result):
        if len(row) != WIDTH:
            raise ValueError(
                f"{name}: fila {i} tiene {len(row)} valores; "
                f"se esperaban {WIDTH}"
            )

    return result


def main():
    source = SOURCE.read_text(encoding="cp1252")

    ground = extract_layer(source, "pallet_townGround")
    objects = extract_layer(source, "pallet_townObjects")

    # Leer las dimensiones del tileset TSX.
    tileset = ET.parse(TILESET).getroot()

    tile_width = int(tileset.attrib["tilewidth"])
    tile_height = int(tileset.attrib["tileheight"])

    # Los índices locales del C se convierten a GID de Tiled.
    # El índice 0 de C corresponde al GID 1.
    def to_gid(layer):
        return [
            [value + 1 if value else 0 for value in row]
            for row in layer
        ]

    ground = to_gid(ground)
    objects = to_gid(objects)

    def csv_data(layer):
        return ",\n".join(
            ",".join(map(str, row))
            for row in layer
        )

    # Construir mapa TMX con dos capas y el tileset existente.
    tmx = f'''<?xml version="1.0" encoding="UTF-8"?>
<map version="1.10" tiledversion="1.11.0"
 orientation="orthogonal"
 renderorder="right-down"
 width="{WIDTH}" height="{HEIGHT}"
 tilewidth="{tile_width}" tileheight="{tile_height}"
 infinite="0">

 <tileset firstgid="1" source="TILES.tsx"/>

 <layer id="1" name="Ground" width="{WIDTH}" height="{HEIGHT}">
  <data encoding="csv">
{csv_data(ground)}
  </data>
 </layer>

 <layer id="2" name="Objects" width="{WIDTH}" height="{HEIGHT}">
  <data encoding="csv">
{csv_data(objects)}
  </data>
 </layer>

</map>
'''

    OUTPUT.write_text(tmx, encoding="utf-8")

    print(f"Mapa generado: {OUTPUT}")
    print(f"Dimensiones: {WIDTH}x{HEIGHT}")
    print("Capas: Ground, Objects")


if __name__ == "__main__":
    main()
