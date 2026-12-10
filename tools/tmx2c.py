
#!/usr/bin/env python3
# tmx2c.py
# Tiled TMX (tiles de 16x16) -> C + H para libtonc
#python tmx2c.py ../maps/pallet_town.tmx --name pallet_town --ground-layer Ground --objects-layer Objects --out-dir ../src/maps

import argparse
import base64
import gzip
import zlib
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

GID_MASK = 0x1FFFFFFF


def load_tilesets(root, tmx_path):
    result = []

    for node in root.findall("tileset"):
        firstgid = int(node.get("firstgid"))
        source = node.get("source")

        if source:
            ts_path = (tmx_path.parent / source).resolve()
            ts = ET.parse(ts_path).getroot()
        else:
            ts = node

        count = ts.get("tilecount")

        if count is None:
            image = ts.find("image")
            if image is None:
                raise ValueError(
                    f"No se puede determinar tilecount: {source}"
                )

            tw = int(ts.get("tilewidth"))
            th = int(ts.get("tileheight"))
            iw = int(image.get("width"))
            ih = int(image.get("height"))
            margin = int(ts.get("margin", 0))
            spacing = int(ts.get("spacing", 0))

            columns = (iw - 2 * margin + spacing) // (tw + spacing)
            rows = (ih - 2 * margin + spacing) // (th + spacing)
            count = columns * rows

        result.append({
            "firstgid": firstgid,
            "count": int(count),
        })

    result.sort(key=lambda x: x["firstgid"])

    offset = 0
    for ts in result:
        ts["offset"] = offset
        offset += ts["count"]

    return result


def decode_layer(layer, width, height):
    data = layer.find("data")

    if data is None:
        raise ValueError(f"Capa sin datos: {layer.get('name')}")

    encoding = data.get("encoding")
    compression = data.get("compression")

    if encoding == "csv":
        gids = [
            int(v.strip())
            for v in (data.text or "").replace("\n", "").split(",")
            if v.strip()
        ]

    elif encoding == "base64":
        raw = base64.b64decode(data.text or "")

        if compression == "zlib":
            raw = zlib.decompress(raw)
        elif compression == "gzip":
            raw = gzip.decompress(raw)
        elif compression is not None:
            raise ValueError(f"Compresión no soportada: {compression}")

        if len(raw) % 4:
            raise ValueError("Datos Base64 inválidos")

        gids = [
            value[0]
            for value in struct.iter_unpack("<I", raw)
        ]

    elif encoding is None:
        gids = [
            int(tile.get("gid", 0))
            for tile in data.findall("tile")
        ]

    else:
        raise ValueError(f"Encoding no soportado: {encoding}")

    expected = width * height

    if len(gids) != expected:
        raise ValueError(
            f"Capa {layer.get('name')}: "
            f"esperados {expected}, encontrados {len(gids)}"
        )

    return gids


def convert_gids(gids, tilesets):
    output = []

    for original_gid in gids:
        gid = original_gid & GID_MASK

        if gid == 0:
            output.append(0)
            continue

        selected = None

        for i, ts in enumerate(tilesets):
            end = (
                tilesets[i + 1]["firstgid"]
                if i + 1 < len(tilesets)
                else ts["firstgid"] + ts["count"]
            )

            if ts["firstgid"] <= gid < end:
                selected = ts
                break

        if selected is None:
            raise ValueError(f"GID sin tileset: {gid}")

        local_id = gid - selected["firstgid"]
        index = selected["offset"] + local_id + 1

        if index > 65535:
            raise ValueError(f"Índice fuera de rango: {index}")

        output.append(index)

    return output


def find_layer(layers, name, fallback):
    if name:
        for layer in layers:
            if layer.get("name") == name:
                return layer
        raise ValueError(f"No existe la capa: {name}")

    if fallback < len(layers):
        return layers[fallback]

    return None


def write_array(name, prefix, values, width, height):
    lines = [
        f"const unsigned short {name}"
        f"[{prefix.upper()}_H][{prefix.upper()}_W] =",
        "{"
    ]

    for y in range(height):
        row = values[y * width:(y + 1) * width]
        numbers = ", ".join(f"{v:4d}" for v in row)
        lines.append(f"    {{ {numbers} }}, // fila {y}")

    lines.append("};")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Convierte TMX de Tiled a C/H para libtonc"
    )

    parser.add_argument("tmx", help="Archivo .tmx")
    parser.add_argument("--name", default="pallet_town")
    parser.add_argument("--ground-layer")
    parser.add_argument("--objects-layer")
    parser.add_argument("--out-dir", default=".")

    args = parser.parse_args()

    tmx_path = Path(args.tmx).resolve()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    root = ET.parse(tmx_path).getroot()

    if root.tag != "map":
        raise ValueError("El archivo no contiene un mapa TMX")

    if root.get("infinite", "0") == "1":
        raise ValueError("No se admiten mapas infinitos")

    width = int(root.get("width"))
    height = int(root.get("height"))
    tw = int(root.get("tilewidth"))
    th = int(root.get("tileheight"))

    if (tw, th) != (16, 16):
        raise ValueError(
            f"Se esperaba tile de 16x16, recibido {tw}x{th}"
        )

    layers = root.findall("layer")

    if not layers:
        raise ValueError("El TMX no contiene capas de tiles")

    ground_layer = find_layer(layers, args.ground_layer, 0)
    objects_layer = find_layer(layers, args.objects_layer, 1)

    tilesets = load_tilesets(root, tmx_path)

    ground = convert_gids(
        decode_layer(ground_layer, width, height),
        tilesets
    )

    objects = (
        convert_gids(
            decode_layer(objects_layer, width, height),
            tilesets
        )
        if objects_layer is not None
        else [0] * (width * height)
    )

    prefix = args.name
    upper = prefix.upper()

    header_name = f"{prefix}_map.h"
    source_name = f"{prefix}_map.c"

    header = f"""#ifndef {upper}_MAP_H
#define {upper}_MAP_H

#define {upper}_W {width}
#define {upper}_H {height}

extern const unsigned short {prefix}Ground[{upper}_H][{upper}_W];
extern const unsigned short {prefix}Objects[{upper}_H][{upper}_W];

#endif
"""

    source = f"""// Generado desde {tmx_path.name}
#include "{header_name}"

// SUELO
{write_array(prefix + "Ground", prefix, ground, width, height)}

// OBJETOS
{write_array(prefix + "Objects", prefix, objects, width, height)}
"""

    (out_dir / header_name).write_text(header, encoding="utf-8")
    (out_dir / source_name).write_text(source, encoding="utf-8")

    print(f"Mapa: {width}x{height}")
    print(f"Tileset(s): {len(tilesets)}")
    print(f"Capa suelo: {ground_layer.get('name')}")
    print(
        f"Capa objetos: "
        f"{objects_layer.get('name') if objects_layer is not None else 'vacía'}"
    )
    print(f"Generado: {out_dir / header_name}")
    print(f"Generado: {out_dir / source_name}")


if __name__ == "__main__":
    main()
