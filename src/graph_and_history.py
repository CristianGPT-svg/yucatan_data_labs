import ctypes
from src.storage_and_indexes import DynamicArray, ChainedHashTable


class BatchQueue:
    """Cola circular FIFO para procesamiento de consultas por lotes."""
    def __init__(self, initial_cap: int = 32):
        self._cap = max(4, initial_cap)
        self._buf = (self._cap * ctypes.py_object)()
        self._head = 0
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def enqueue(self, item) -> None:
        if self._size == self._cap:
            new_cap = self._cap * 2
            new_buf = (new_cap * ctypes.py_object)()
            for i in range(self._size):
                new_buf[i] = self._buf[(self._head + i) % self._cap]
            self._buf = new_buf
            self._cap = new_cap
            self._head = 0
        tail = (self._head + self._size) % self._cap
        self._buf[tail] = item
        self._size += 1

    def dequeue(self):
        if self._size == 0:
            raise IndexError("Dequeue from empty BatchQueue")
        val = self._buf[self._head]
        self._buf[self._head] = None
        self._head = (self._head + 1) % self._cap
        self._size -= 1
        return val


class StackNode:
    __slots__ = ("value", "next")

    def __init__(self, value, nxt=None):
        self.value = value
        self.next = nxt


class QueryStack:
    """Pila enlazada LIFO para Undo / Redo en O(1)."""
    def __init__(self):
        self._top = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def push(self, value) -> None:
        self._top = StackNode(value, self._top)
        self._size += 1

    def pop(self):
        if self._top is None:
            raise IndexError("Pop from empty QueryStack")
        val = self._top.value
        self._top = self._top.next
        self._size -= 1
        return val

    def peek(self):
        return self._top.value if self._top is not None else None

    def clear(self) -> None:
        self._top = None
        self._size = 0


class GraphEdge:
    __slots__ = ("to_idx", "weight", "next")

    def __init__(self, to_idx: int, weight: float, nxt=None):
        self.to_idx = to_idx
        self.weight = weight
        self.next = nxt


class CPStat:
    __slots__ = ("total", "count")

    def __init__(self, total: int, count: int):
        self.total = total
        self.count = count


class MinPriorityQueue:
    """Cola de prioridad mínima basada en Binary Heap para Dijkstra."""
    def __init__(self):
        self.heap = DynamicArray(64)

    def __len__(self) -> int:
        return len(self.heap)

    def push(self, priority: float, vertex_idx: int) -> None:
        self.heap.append((priority, vertex_idx))
        idx = len(self.heap) - 1
        while idx > 0:
            parent = (idx - 1) // 2
            if self.heap[idx][0] < self.heap[parent][0]:
                self.heap[idx], self.heap[parent] = self.heap[parent], self.heap[idx]
                idx = parent
            else:
                break

    def pop_min(self):
        top = self.heap[0]
        last = self.heap.pop()
        if len(self.heap) > 0:
            self.heap[0] = last
            n = len(self.heap)
            idx = 0
            while True:
                smallest = idx
                l = 2 * idx + 1
                r = 2 * idx + 2
                if l < n and self.heap[l][0] < self.heap[smallest][0]:
                    smallest = l
                if r < n and self.heap[r][0] < self.heap[smallest][0]:
                    smallest = r
                if smallest != idx:
                    self.heap[idx], self.heap[smallest] = self.heap[smallest], self.heap[idx]
                    idx = smallest
                else:
                    break
        return top


class MunicipalityGraph:
    """Grafo de municipios conectados por oficinas postales compartidas (c_oficina)."""
    def __init__(self):
        self.node_names = DynamicArray(2500)
        self.name_to_idx = ChainedHashTable(initial_buckets=4096)
        self.adj = DynamicArray(2500)

    def get_or_add_vertex(self, muni_name: str) -> int:
        found = self.name_to_idx.get(muni_name)
        if len(found) > 0:
            return found[0]
        idx = len(self.node_names)
        self.node_names.append(muni_name)
        self.name_to_idx.insert(muni_name, idx)
        self.adj.append(None)
        return idx

    def add_undirected_edge(self, u_name: str, v_name: str, weight: float) -> None:
        u = self.get_or_add_vertex(u_name)
        v = self.get_or_add_vertex(v_name)
        if u == v:
            return
        self.adj[u] = GraphEdge(v, weight, self.adj[u])
        self.adj[v] = GraphEdge(u, weight, self.adj[v])

    @classmethod
    def build_from_records(cls, records: DynamicArray) -> "MunicipalityGraph":
        graph = cls()
        office_to_munis = ChainedHashTable(initial_buckets=4096)
        office_keys = DynamicArray(4096)
        muni_cp_stats = ChainedHashTable(initial_buckets=4096)

        for rec in records:
            muni = f"{rec.d_estado} :: {rec.d_mnpio}"
            graph.get_or_add_vertex(muni)

            stat = muni_cp_stats.get(muni)
            if len(stat) == 0:
                muni_cp_stats.insert(muni, CPStat(rec.cp_int, 1))
            else:
                stat[0].total += rec.cp_int
                stat[0].count += 1

            if rec.c_oficina:
                m_list = office_to_munis.get(rec.c_oficina)
                if len(m_list) == 0:
                    office_to_munis.insert(rec.c_oficina, muni)
                    office_keys.append(rec.c_oficina)
                else:
                    exists = False
                    for existing in m_list:
                        if existing == muni:
                            exists = True
                            break
                    if not exists:
                        m_list.append(muni)

        for office in office_keys:
            munis = office_to_munis.get(office)
            k = len(munis)
            if k > 1:
                for i in range(k):
                    for j in range(i + 1, k):
                        s1 = muni_cp_stats.get(munis[i])[0]
                        s2 = muni_cp_stats.get(munis[j])[0]
                        avg1 = s1.total / s1.count
                        avg2 = s2.total / s2.count
                        weight = round(10.0 + 0.005 * abs(avg1 - avg2), 3)
                        graph.add_undirected_edge(munis[i], munis[j], weight)
        return graph

    def bfs_within_hops(self, start_muni: str, max_hops: int) -> DynamicArray:
        found = self.name_to_idx.get(start_muni)
        if len(found) == 0:
            return DynamicArray(1)
        start_idx = found[0]
        n = len(self.node_names)
        visited = DynamicArray(n)
        for _ in range(n):
            visited.append(False)

        q = BatchQueue(64)
        visited[start_idx] = True
        q.enqueue((start_idx, 0))
        reachable = DynamicArray(32)

        while len(q) > 0:
            u, dist = q.dequeue()
            reachable.append((self.node_names[u], dist))
            if dist < max_hops:
                edge = self.adj[u]
                while edge is not None:
                    if not visited[edge.to_idx]:
                        visited[edge.to_idx] = True
                        q.enqueue((edge.to_idx, dist + 1))
                    edge = edge.next
        return reachable

    def dijkstra_shortest_path(self, start_muni: str, end_muni: str):
        s_found = self.name_to_idx.get(start_muni)
        e_found = self.name_to_idx.get(end_muni)
        if len(s_found) == 0 or len(e_found) == 0:
            return float("inf"), DynamicArray(1)

        s_idx, e_idx = s_found[0], e_found[0]
        n = len(self.node_names)
        dist = DynamicArray(n)
        parent = DynamicArray(n)
        for _ in range(n):
            dist.append(float("inf"))
            parent.append(-1)

        dist[s_idx] = 0.0
        pq = MinPriorityQueue()
        pq.push(0.0, s_idx)

        while len(pq) > 0:
            d, u = pq.pop_min()
            if d > dist[u]:
                continue
            if u == e_idx:
                break
            edge = self.adj[u]
            while edge is not None:
                v = edge.to_idx
                nd = d + edge.weight
                if nd < dist[v]:
                    dist[v] = nd
                    parent[v] = u
                    pq.push(nd, v)
                edge = edge.next

        if dist[e_idx] == float("inf"):
            return float("inf"), DynamicArray(1)

        rev_path = DynamicArray(16)
        curr = e_idx
        while curr != -1:
            rev_path.append(self.node_names[curr])
            curr = parent[curr]
        path = DynamicArray(len(rev_path))
        for i in range(len(rev_path) - 1, -1, -1):
            path.append(rev_path[i])
        return dist[e_idx], path