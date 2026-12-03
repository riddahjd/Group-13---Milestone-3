
PAGE_SIZE = 4096
COST_PER_KB = 0.07


class CacheStatistics:
    def __init__(self, cache_size_kb, block_size, associativity,
                 implementation_bytes=None):
        cache_bytes = cache_size_kb * 1024

        if cache_bytes <= 0 or block_size <= 0 or associativity <= 0:
            raise ValueError("Cache size, block size, and associativity must be positive")
        if cache_bytes % (block_size * associativity) != 0:
            raise ValueError("Cache must contain a whole number of sets")
        if PAGE_SIZE % block_size != 0:
            raise ValueError("Block size must divide the 4096-byte page size")

        self.block_size = block_size
        self.associativity = associativity
        self.total_blocks = cache_bytes // block_size
        self.total_sets = self.total_blocks // associativity

        self.used_slots = bytearray(self.total_blocks)
        self.used_blocks = 0

        self.total_accesses = 0
        self.hits = 0
        self.misses = 0
        self.compulsory_misses = 0
        self.conflict_misses = 0
        self.invalidated_blocks = 0

        self.implementation_bytes = cache_bytes
        if implementation_bytes is not None:
            self.set_implementation_size(implementation_bytes)

    def set_implementation_size(self, implementation_bytes):
        minimum = self.total_blocks * self.block_size
        if implementation_bytes < minimum:
            raise ValueError("Implementation size cannot be smaller than cache data")
        self.implementation_bytes = implementation_bytes

    def record_access(self, hit, set_index=None, way_index=None, was_valid=None):

        if hit:
            self.total_accesses += 1
            self.hits += 1
            return

        if set_index is None or way_index is None or was_valid is None:
            raise ValueError("Misses need set_index, way_index and was_valid")
        if not 0 <= set_index < self.total_sets:
            raise ValueError("Invalid cache set index")
        if not 0 <= way_index < self.associativity:
            raise ValueError("Invalid cache way index")

        self.total_accesses += 1
        self.misses += 1

        if was_valid:
            self.conflict_misses += 1
        else:
            self.compulsory_misses += 1

        slot = set_index * self.associativity + way_index
        if self.used_slots[slot] == 0:
            self.used_slots[slot] = 1
            self.used_blocks += 1

    def invalidate_page(self, physical_page, cache_sets):
       
        if physical_page < 0:
            raise ValueError("Physical page cannot be negative")
        if len(cache_sets) != self.total_sets:
            raise ValueError("Wrong number of cache sets")

        start_address = physical_page * PAGE_SIZE
        invalidated = 0

        for address in range(start_address, start_address + PAGE_SIZE,
                             self.block_size):
            block_number = address // self.block_size
            set_index = block_number % self.total_sets
            tag = block_number // self.total_sets

            for line in cache_sets[set_index]:
                if line["valid"] and line["tag"] == tag:
                    line["valid"] = False
                    invalidated += 1

        self.invalidated_blocks += invalidated
        return invalidated

    def get_statistics(self):
        unused_blocks = self.total_blocks - self.used_blocks
        unused_bytes = (unused_blocks * self.implementation_bytes
                        / self.total_blocks)
        waste_cost = unused_bytes / 1024 * COST_PER_KB

        hit_rate = 0.0
        miss_rate = 0.0
        if self.total_accesses > 0:
            hit_rate = self.hits * 100 / self.total_accesses
            miss_rate = self.misses * 100 / self.total_accesses

        return {
            "total_accesses": self.total_accesses,
            "hits": self.hits,
            "misses": self.misses,
            "compulsory_misses": self.compulsory_misses,
            "conflict_misses": self.conflict_misses,
            "hit_rate": hit_rate,
            "miss_rate": miss_rate,
            "unused_blocks": unused_blocks,
            "unused_cache_space": round(unused_bytes, 2),
            "unused_cache_space_kb": round(unused_bytes / 1024, 2),
            "waste_cost": round(waste_cost, 2),
            "used_blocks": self.used_blocks,
            "invalidated_blocks": self.invalidated_blocks,
        }
