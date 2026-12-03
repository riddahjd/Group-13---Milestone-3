import random
import sys
import os

try:
    from cache_statistics import CacheStatistics
except ImportError:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Milestone 3'))
    from cache_statistics import CacheStatistics


class Cache:

    def __init__(self, cache_size_kb, block_size, associativity, replacement_policy):
        policy = str(replacement_policy).upper()

        if cache_size_kb not in [8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192]:
            raise ValueError('bad cache size: ' + str(cache_size_kb) + ' KB')
        if block_size not in [4, 8, 16, 32, 64]:
            raise ValueError('bad block size: ' + str(block_size))
        if associativity not in [1, 2, 4, 8, 16]:
            raise ValueError('bad associativity: ' + str(associativity))
        if policy != 'RR' and policy != 'RND':
            raise ValueError('policy has to be RR or RND')

        self.ways = associativity
        self.policy = policy

        self.numBlocks = cache_size_kb * 1024 // block_size
        self.numSets = self.numBlocks // associativity

        self.offBits = 0
        while (1 << self.offBits) < block_size:
            self.offBits += 1
        self.idxBits = 0
        while (1 << self.idxBits) < self.numSets:
            self.idxBits += 1

        self.sets = []
        for i in range(self.numSets):
            row = []
            for w in range(associativity):
                row.append({'valid': False, 'tag': 0})
            self.sets.append(row)

        self.rrNext = [0] * self.numSets

        self.stats = CacheStatistics(cache_size_kb, block_size, associativity)

    def access(self, address):
        blk = address >> self.offBits
        idx = blk & (self.numSets - 1)
        tag = blk >> self.idxBits
        row = self.sets[idx]

        for line in row:
            if line['valid'] and line['tag'] == tag:
                self.stats.record_access(True)
                return True

        pick = -1
        for w in range(self.ways):
            if not row[w]['valid']:
                pick = w
                break

        if pick == -1:
            if self.policy == 'RND':
                pick = random.randrange(self.ways)
            else:
                pick = self.rrNext[idx]
                self.rrNext[idx] = (pick + 1) % self.ways

        wasValid = row[pick]['valid']
        row[pick]['valid'] = True
        row[pick]['tag'] = tag

        self.stats.record_access(False, idx, pick, wasValid)
        return False

    def invalidate_page(self, physical_page):
        return self.stats.invalidate_page(physical_page, self.sets)

    def get_statistics(self):
        return self.stats.get_statistics()
