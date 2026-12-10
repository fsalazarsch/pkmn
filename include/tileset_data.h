// Generado por tools/tileset2gba.py - no editar a mano
#ifndef TILESET_DATA_H
#define TILESET_DATA_H

#define TILESET_COLS 33   // metatiles por fila en tiles.png
#define TILESET_ROWS 40
#define TILESET_META_COUNT 1320   // id = fila*TILESET_COLS + columna
#define TILESET_TILE_COUNT 1883   // tiles 8x8 únicos (8bpp), el 0 es vacío
#define TILESET_TILES_LEN 120512
#define TILESET_PAL_LEN 512

extern const unsigned char  tilesetTiles[120512];
extern const unsigned short tilesetPal[256];
extern const unsigned short tilesetMeta[1320][4];

#endif
