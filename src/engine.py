import time
from src.storage_and_indexes import DynamicArray, ChainedHashTable, AVLTree, PrefixTrie, LRUCache
from src.graph_and_history import QueryStack, BatchQueue


class YucatanPostalEngine:
    def __init__(self, records: DynamicArray, cache_capacity: int = 256):
        self.records = records
        self.hash_idx = ChainedHashTable(initial_buckets=max(1024, len(records) // 2))
        self.avl_idx = AVLTree()
        self.trie_idx = PrefixTrie()
        self.cache = LRUCache(capacity=cache_capacity)
        self.undo_stack = QueryStack()
        self.redo_stack = QueryStack()
        self.batch_queue = BatchQueue(32)

        for rec in records:
            self.hash_idx.insert(rec.d_codigo, rec)
            self.avl_idx.insert(rec.cp_int, rec)
            self.trie_idx.insert(rec.norm_asenta, rec)

    def execute_query(self, q_type: str, arg, record_history: bool = True):
        cache_key = f"{q_type}:{arg}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            res = cached
        else:
            if q_type == "EXACT":
                res = self.hash_idx.get(arg)
            elif q_type == "RANGE":
                res = self.avl_idx.range_query(arg[0], arg[1])
            elif q_type == "PREFIX":
                res = self.trie_idx.autocomplete(arg, limit=25)
            elif q_type == "FUZZY":
                res = self.trie_idx.fuzzy_search(arg, max_dist=1, limit=15)
            else:
                raise ValueError(f"Tipo de consulta desconocido: {q_type}")
            self.cache.put(cache_key, res)

        if record_history:
            self.undo_stack.push((q_type, arg, len(res)))
            self.redo_stack.clear()
        return res

    def undo(self):
        if len(self.undo_stack) == 0:
            return None
        cmd = self.undo_stack.pop()
        self.redo_stack.push(cmd)
        return self.undo_stack.peek()

    def redo(self):
        if len(self.redo_stack) == 0:
            return None
        cmd = self.redo_stack.pop()
        self.undo_stack.push(cmd)
        return cmd

    def enqueue_batch(self, q_type: str, arg) -> None:
        self.batch_queue.enqueue((q_type, arg))

    def run_batch(self) -> DynamicArray:
        outputs = DynamicArray(len(self.batch_queue))
        while len(self.batch_queue) > 0:
            q_type, arg = self.batch_queue.dequeue()
            t0 = time.perf_counter()
            res = self.execute_query(q_type, arg)
            elapsed_us = (time.perf_counter() - t0) * 1e6
            outputs.append((q_type, arg, len(res), round(elapsed_us, 2)))
        return outputs