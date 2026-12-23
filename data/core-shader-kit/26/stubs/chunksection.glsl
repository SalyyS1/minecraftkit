layout(std140) uniform ChunkSection { ivec3 ChunkPosition; float ChunkVisibility;
#if MCK_GAME >= 2604
    ivec2 BufferStartOffsets;
#endif
};
