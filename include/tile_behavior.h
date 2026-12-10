// Generado por tools/behavior2c.py - no editar a mano
#ifndef TILE_BEHAVIOR_H
#define TILE_BEHAVIOR_H

#include "tileset_data.h"

#define BEH_WALK  0
#define BEH_BLOCK 1
#define BEH_LEDGE 2
#define BEH_MASK  3   // los 2 bits bajos son block/ledge
#define BEH_OVER  4   // la pieza se dibuja delante del jugador

extern const unsigned char tileBehavior[TILESET_META_COUNT];

#endif
