from src.storage_and_indexes import DynamicArray, PostalRecord, ChainedHashTable


def multi_key_compare(a: PostalRecord, b: PostalRecord) -> int:
    """Compara por (d_estado, d_mnpio, d_asenta, d_codigo)."""
    if a.d_estado != b.d_estado:
        return -1 if a.d_estado < b.d_estado else 1
    if a.d_mnpio != b.d_mnpio:
        return -1 if a.d_mnpio < b.d_mnpio else 1
    if a.d_asenta != b.d_asenta:
        return -1 if a.d_asenta < b.d_asenta else 1
    if a.d_codigo != b.d_codigo:
        return -1 if a.d_codigo < b.d_codigo else 1
    return 0


def insertion_sort(arr: DynamicArray, cmp=multi_key_compare) -> DynamicArray:
    """Familia 1: Cuadrática O(n^2), estable."""
    n = len(arr)
    for i in range(1, n):
        key_item = arr[i]
        j = i - 1
        while j >= 0 and cmp(arr[j], key_item) > 0:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = key_item
    return arr


def merge_sort(arr: DynamicArray, cmp=multi_key_compare) -> DynamicArray:
    """Familia 2: Divide y Vencerás O(n log n) garantizado, estable."""
    n = len(arr)
    if n <= 1:
        return arr
    mid = n // 2
    left = DynamicArray(mid)
    right = DynamicArray(n - mid)
    for i in range(mid):
        left.append(arr[i])
    for i in range(mid, n):
        right.append(arr[i])

    left = merge_sort(left, cmp)
    right = merge_sort(right, cmp)

    i = j = k = 0
    while i < len(left) and j < len(right):
        if cmp(left[i], right[j]) <= 0:
            arr[k] = left[i]
            i += 1
        else:
            arr[k] = right[j]
            j += 1
        k += 1
    while i < len(left):
        arr[k] = left[i]
        i += 1
        k += 1
    while j < len(right):
        arr[k] = right[j]
        j += 1
        k += 1
    return arr


def heap_sort(arr: DynamicArray, cmp=multi_key_compare) -> DynamicArray:
    """Familia 3: Basada en Montículos O(n log n), in-place O(1) espacio extra."""
    n = len(arr)

    def sift_down(start: int, end: int) -> None:
        root = start
        while True:
            child = 2 * root + 1
            if child > end:
                break
            if child + 1 <= end and cmp(arr[child], arr[child + 1]) < 0:
                child += 1
            if cmp(arr[root], arr[child]) < 0:
                arr[root], arr[child] = arr[child], arr[root]
                root = child
            else:
                break

    for start in range((n - 2) // 2, -1, -1):
        sift_down(start, n - 1)
    for end in range(n - 1, 0, -1):
        arr[end], arr[0] = arr[0], arr[end]
        sift_down(0, end - 1)
    return arr


class TopKMinHeap:
    """Min-Heap binario de tamaño fijo K para Top-K en O(M log K)."""
    def __init__(self, k: int):
        self.k = k
        self.heap = DynamicArray(k + 1)

    def push(self, score: int, label: str) -> None:
        if len(self.heap) < self.k:
            self.heap.append((score, label))
            self._sift_up(len(self.heap) - 1)
        elif score > self.heap[0][0]:
            self.heap[0] = (score, label)
            self._sift_down(0)

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self.heap[idx][0] < self.heap[parent][0]:
                self.heap[idx], self.heap[parent] = self.heap[parent], self.heap[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        n = len(self.heap)
        while True:
            smallest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self.heap[left][0] < self.heap[smallest][0]:
                smallest = left
            if right < n and self.heap[right][0] < self.heap[smallest][0]:
                smallest = right
            if smallest != idx:
                self.heap[idx], self.heap[smallest] = self.heap[smallest], self.heap[idx]
                idx = smallest
            else:
                break

    def extract_sorted_desc(self) -> DynamicArray:
        out = DynamicArray(len(self.heap))
        while len(self.heap) > 0:
            top = self.heap[0]
            last = self.heap.pop()
            if len(self.heap) > 0:
                self.heap[0] = last
                self._sift_down(0)
            out.append(top)
        desc = DynamicArray(len(out))
        for i in range(len(out) - 1, -1, -1):
            desc.append(out[i])
        return desc


def top_k_municipalities_by_density(records: DynamicArray, k: int = 10) -> DynamicArray:
    """Devuelve los K municipios con mayor número de asentamientos."""
    counts = ChainedHashTable(initial_buckets=4096)
    unique_munis = DynamicArray(2500)

    for rec in records:
        muni_key = f"{rec.d_estado} :: {rec.d_mnpio}"
        bucket_vals = counts.get(muni_key)
        if len(bucket_vals) == 0:
            counts.insert(muni_key, 1)
            unique_munis.append(muni_key)
        else:
            bucket_vals[0] += 1

    top_k = TopKMinHeap(k)
    for muni_key in unique_munis:
        total = counts.get(muni_key)[0]
        top_k.push(total, muni_key)
    return top_k.extract_sorted_desc()