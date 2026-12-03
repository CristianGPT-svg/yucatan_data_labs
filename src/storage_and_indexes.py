import ctypes
import unicodedata


def normalize_text(text: str) -> str:
    """Convierte a minúsculas y elimina acentos (NFKD) usando DynamicArray."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    chars = DynamicArray(len(nfkd))
    for ch in nfkd:
        if not unicodedata.combining(ch):
            chars.append(ch)
    return "".join(chars)


class DynamicArray:
    """Arreglo dinámico propio respaldado por bloques de memoria ctypes.py_object."""
    __slots__ = ("_capacity", "_size", "_data")

    def __init__(self, initial_capacity: int = 8):
        self._capacity = max(1, initial_capacity)
        self._size = 0
        self._data = (self._capacity * ctypes.py_object)()

    def __len__(self) -> int:
        return self._size

    def __getitem__(self, idx: int):
        if idx < 0:
            idx += self._size
        if not 0 <= idx < self._size:
            raise IndexError("DynamicArray index out of range")
        return self._data[idx]

    def __setitem__(self, idx: int, value) -> None:
        if idx < 0:
            idx += self._size
        if not 0 <= idx < self._size:
            raise IndexError("DynamicArray index out of range")
        self._data[idx] = value

    def append(self, value) -> None:
        if self._size == self._capacity:
            self._resize(self._capacity * 2)
        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("Pop from empty DynamicArray")
        val = self._data[self._size - 1]
        self._data[self._size - 1] = None
        self._size -= 1
        return val

    def _resize(self, new_cap: int) -> None:
        new_data = (new_cap * ctypes.py_object)()
        for i in range(self._size):
            new_data[i] = self._data[i]
        self._data = new_data
        self._capacity = new_cap

    def __iter__(self):
        data = self._data
        for i in range(self._size):
            yield data[i]

    def copy(self) -> "DynamicArray":
        clone = DynamicArray(max(1, self._size))
        for i in range(self._size):
            clone.append(self._data[i])
        return clone


class PostalRecord:
    __slots__ = (
        "d_codigo", "cp_int", "d_asenta", "d_tipo_asenta",
        "d_mnpio", "d_estado", "d_ciudad", "c_oficina", "d_zona", "norm_asenta"
    )

    def __init__(self, d_codigo, d_asenta, d_tipo_asenta, d_mnpio,
                 d_estado, d_ciudad, c_oficina, d_zona):
        self.d_codigo = d_codigo
        self.cp_int = int(d_codigo) if d_codigo.isdigit() else -1
        self.d_asenta = d_asenta
        self.d_tipo_asenta = d_tipo_asenta
        self.d_mnpio = d_mnpio
        self.d_estado = d_estado
        self.d_ciudad = d_ciudad
        self.c_oficina = c_oficina
        self.d_zona = d_zona
        self.norm_asenta = normalize_text(d_asenta)

    def __repr__(self) -> str:
        return f"[{self.d_codigo}] {self.d_asenta} ({self.d_mnpio}, {self.d_estado})"


def load_cp_catalog(filepath: str, limit: int = None) -> DynamicArray:
    """Lee el catálogo CPdescarga.txt en latin-1 y devuelve un DynamicArray."""
    records = DynamicArray(16384 if limit is None else min(limit, 16384))
    with open(filepath, "r", encoding="latin-1") as f:
        header_found = False
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            if not header_found:
                if line.startswith("d_codigo|"):
                    header_found = True
                continue
            cols = line.split("|")
            if len(cols) < 14:
                continue
            cp = cols[0].strip()
            if not cp.isdigit():
                continue
            records.append(PostalRecord(
                d_codigo=cp.zfill(5),
                d_asenta=cols[1].strip(),
                d_tipo_asenta=cols[2].strip(),
                d_mnpio=cols[3].strip(),
                d_estado=cols[4].strip(),
                d_ciudad=cols[5].strip(),
                c_oficina=cols[8].strip(),
                d_zona=cols[13].strip(),
            ))
            if limit is not None and len(records) >= limit:
                break
    return records


class HashNode:
    __slots__ = ("key", "values", "next")

    def __init__(self, key: str, value, nxt=None):
        self.key = key
        self.values = DynamicArray(2)
        self.values.append(value)
        self.next = nxt


class ChainedHashTable:
    """Tabla Hash con encadenamiento separado para relación 1-a-muchos en O(1)."""
    def __init__(self, initial_buckets: int = 2048):
        self._num_buckets = initial_buckets
        self._buckets = (self._num_buckets * ctypes.py_object)()
        for i in range(self._num_buckets):
            self._buckets[i] = None
        self._unique_keys = 0

    def _hash(self, key: str) -> int:
        h = 0
        for ch in key:
            h = (h * 31 + ord(ch)) & 0x7FFFFFFF
        return h % self._num_buckets

    def insert(self, key: str, record) -> None:
        if self._unique_keys / self._num_buckets > 0.75:
            self._rehash(self._num_buckets * 2)
        idx = self._hash(key)
        curr = self._buckets[idx]
        while curr is not None:
            if curr.key == key:
                curr.values.append(record)
                return
            curr = curr.next
        self._buckets[idx] = HashNode(key, record, self._buckets[idx])
        self._unique_keys += 1

    def get(self, key: str) -> DynamicArray:
        idx = self._hash(key)
        curr = self._buckets[idx]
        while curr is not None:
            if curr.key == key:
                return curr.values
            curr = curr.next
        return DynamicArray(1)

    def _rehash(self, new_buckets: int) -> None:
        old_buckets = self._buckets
        old_cap = self._num_buckets
        self._num_buckets = new_buckets
        self._buckets = (new_buckets * ctypes.py_object)()
        for i in range(new_buckets):
            self._buckets[i] = None
        for i in range(old_cap):
            curr = old_buckets[i]
            while curr is not None:
                nxt = curr.next
                new_idx = self._hash(curr.key)
                curr.next = self._buckets[new_idx]
                self._buckets[new_idx] = curr
                curr = nxt


class TreeNode:
    __slots__ = ("key", "records", "left", "right", "height")

    def __init__(self, key: int, record):
        self.key = key
        self.records = DynamicArray(2)
        self.records.append(record)
        self.left = None
        self.right = None
        self.height = 1


class PlainBST:
    """BST simple sin balanceo para demostrar degradación O(N) con datos ordenados."""
    def __init__(self):
        self.root = None

    def insert(self, key: int, record) -> None:
        if self.root is None:
            self.root = TreeNode(key, record)
            return
        curr = self.root
        while True:
            if key == curr.key:
                curr.records.append(record)
                return
            elif key < curr.key:
                if curr.left is None:
                    curr.left = TreeNode(key, record)
                    return
                curr = curr.left
            else:
                if curr.right is None:
                    curr.right = TreeNode(key, record)
                    return
                curr = curr.right

    def height(self) -> int:
        if self.root is None:
            return 0
        stack = DynamicArray(32)
        stack.append((self.root, 1))
        max_h = 0
        while len(stack) > 0:
            node, d = stack.pop()
            if d > max_h:
                max_h = d
            if node.left is not None:
                stack.append((node.left, d + 1))
            if node.right is not None:
                stack.append((node.right, d + 1))
        return max_h


class AVLTree:
    """Árbol AVL autobalanceado (LL, RR, LR, RL) para rangos en O(log U + K)."""
    def __init__(self):
        self.root = None

    def _h(self, node) -> int:
        return node.height if node is not None else 0

    def _bf(self, node) -> int:
        return self._h(node.left) - self._h(node.right) if node is not None else 0

    def _update(self, node) -> None:
        lh = self._h(node.left)
        rh = self._h(node.right)
        node.height = 1 + (lh if lh > rh else rh)

    def _rotate_right(self, y: TreeNode) -> TreeNode:
        x = y.left
        t2 = x.right
        x.right = y
        y.left = t2
        self._update(y)
        self._update(x)
        return x

    def _rotate_left(self, x: TreeNode) -> TreeNode:
        y = x.right
        t2 = y.left
        y.left = x
        x.right = t2
        self._update(x)
        self._update(y)
        return y

    def insert(self, key: int, record) -> None:
        self.root = self._insert(self.root, key, record)

    def _insert(self, node: TreeNode, key: int, record) -> TreeNode:
        if node is None:
            return TreeNode(key, record)
        if key == node.key:
            node.records.append(record)
            return node
        elif key < node.key:
            node.left = self._insert(node.left, key, record)
        else:
            node.right = self._insert(node.right, key, record)

        self._update(node)
        bf = self._bf(node)

        if bf > 1 and key < node.left.key:
            return self._rotate_right(node)
        if bf < -1 and key > node.right.key:
            return self._rotate_left(node)
        if bf > 1 and key > node.left.key:
            node.left = self._rotate_left(node.left)
            return self._rotate_right(node)
        if bf < -1 and key < node.right.key:
            node.right = self._rotate_right(node.right)
            return self._rotate_left(node)
        return node

    def range_query(self, low: int, high: int) -> DynamicArray:
        results = DynamicArray(32)
        self._range_collect(self.root, low, high, results)
        return results

    def _range_collect(self, node: TreeNode, low: int, high: int, results: DynamicArray) -> None:
        if node is None:
            return
        if node.key > low:
            self._range_collect(node.left, low, high, results)
        if low <= node.key <= high:
            for rec in node.records:
                results.append(rec)
        if node.key < high:
            self._range_collect(node.right, low, high, results)


class TrieNode:
    __slots__ = ("char", "children", "records", "is_end")

    def __init__(self, char: str = ""):
        self.char = char
        self.children = DynamicArray(2)
        self.records = DynamicArray(1)
        self.is_end = False

    def get_child(self, ch: str):
        for child in self.children:
            if child.char == ch:
                return child
        return None

    def get_or_create_child(self, ch: str) -> "TrieNode":
        existing = self.get_child(ch)
        if existing is not None:
            return existing
        node = TrieNode(ch)
        self.children.append(node)
        return node


class PrefixTrie:
    """Trie de prefijos con autocompletado y búsqueda difusa (Levenshtein podado)."""
    def __init__(self):
        self.root = TrieNode()

    def insert(self, norm_name: str, record) -> None:
        curr = self.root
        for ch in norm_name:
            curr = curr.get_or_create_child(ch)
        curr.is_end = True
        curr.records.append(record)

    def autocomplete(self, prefix: str, limit: int = 20) -> DynamicArray:
        norm = normalize_text(prefix)
        curr = self.root
        for ch in norm:
            curr = curr.get_child(ch)
            if curr is None:
                return DynamicArray(1)
        results = DynamicArray(limit)
        self._collect(curr, results, limit)
        return results

    def _collect(self, node: TrieNode, results: DynamicArray, limit: int) -> None:
        if len(results) >= limit:
            return
        if node.is_end:
            for rec in node.records:
                if len(results) >= limit:
                    return
                results.append(rec)
        for child in node.children:
            self._collect(child, results, limit)

    def fuzzy_search(self, query: str, max_dist: int = 1, limit: int = 15) -> DynamicArray:
        target = normalize_text(query)
        m = len(target)
        init_row = DynamicArray(m + 1)
        for j in range(m + 1):
            init_row.append(j)
        results = DynamicArray(limit)
        for child in self.root.children:
            self._fuzzy_dfs(child, target, init_row, max_dist, results, limit)
        return results

    def _fuzzy_dfs(self, node: TrieNode, target: str, prev_row: DynamicArray,
                   max_dist: int, results: DynamicArray, limit: int) -> None:
        if len(results) >= limit:
            return
        m = len(target)
        curr_row = DynamicArray(m + 1)
        curr_row.append(prev_row[0] + 1)
        min_val = curr_row[0]

        for j in range(1, m + 1):
            ins = curr_row[j - 1] + 1
            dele = prev_row[j] + 1
            sub = prev_row[j - 1] + (0 if node.char == target[j - 1] else 1)
            best = ins if ins < dele else dele
            if sub < best:
                best = sub
            curr_row.append(best)
            if best < min_val:
                min_val = best

        if node.is_end and curr_row[m] <= max_dist:
            for rec in node.records:
                if len(results) >= limit:
                    return
                results.append(rec)

        if min_val <= max_dist:
            for child in node.children:
                self._fuzzy_dfs(child, target, curr_row, max_dist, results, limit)


class DListNode:
    __slots__ = ("key", "val", "prev", "next")

    def __init__(self, key=None, val=None):
        self.key = key
        self.val = val
        self.prev = None
        self.next = None


class LRUCache:
    """Caché LRU en O(1) con métricas de Hits/Misses."""
    def __init__(self, capacity: int = 512):
        self.capacity = capacity
        self.size = 0
        self.table = ChainedHashTable(initial_buckets=max(64, capacity * 2))
        self.head = DListNode()
        self.tail = DListNode()
        self.head.next = self.tail
        self.tail.prev = self.head
        self.hits = 0
        self.misses = 0

    def _detach(self, node: DListNode) -> None:
        node.prev.next = node.next
        node.next.prev = node.prev

    def _attach_front(self, node: DListNode) -> None:
        node.prev = self.head
        node.next = self.head.next
        self.head.next.prev = node
        self.head.next = node

    def _lookup_node(self, key: str):
        idx = self.table._hash(key)
        curr = self.table._buckets[idx]
        while curr is not None:
            if curr.key == key:
                return curr.values[0]
            curr = curr.next
        return None

    def _delete_key(self, key: str) -> None:
        idx = self.table._hash(key)
        curr = self.table._buckets[idx]
        prev = None
        while curr is not None:
            if curr.key == key:
                if prev is None:
                    self.table._buckets[idx] = curr.next
                else:
                    prev.next = curr.next
                self.table._unique_keys -= 1
                return
            prev = curr
            curr = curr.next

    def get(self, key: str):
        node = self._lookup_node(key)
        if node is None:
            self.misses += 1
            return None
        self.hits += 1
        self._detach(node)
        self._attach_front(node)
        return node.val

    def put(self, key: str, val) -> None:
        node = self._lookup_node(key)
        if node is not None:
            node.val = val
            self._detach(node)
            self._attach_front(node)
            return
        if self.size >= self.capacity:
            evicted = self.tail.prev
            self._detach(evicted)
            self._delete_key(evicted.key)
            self.size -= 1
        fresh = DListNode(key, val)
        self._attach_front(fresh)
        self.table.insert(key, fresh)
        self.size += 1

    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return (self.hits / total * 100.0) if total > 0 else 0.0