import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import time
import tracemalloc
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.storage_and_indexes import load_cp_catalog, DynamicArray, PlainBST, AVLTree
from src.sorting_and_ranking import insertion_sort, merge_sort, heap_sort
from src.engine import YucatanPostalEngine


def run_all_benchmarks():
    print("Cargando catálogo completo (144,593 registros)...")
    full_data = load_cp_catalog("data/CPdescarga.txt")
    sizes = [1000, 10000, 50000, len(full_data)]

    bf_exact_list, idx_exact_list = [], []
    bf_range_list, idx_range_list = [], []
    bf_pref_list, idx_pref_list = [], []
    plain_heights, avl_heights = [], []

    print("\n=== TABLA 1: RENDIMIENTO DE BÚSQUEDAS Y MEMORIA ===")
    print(f"{'N':>7} | {'Build(ms)':>9} | {'RAM(MB)':>7} | {'BF Exact':>9} | {'Hash':>7} | {'BF Range':>9} | {'AVL':>7} | {'BF Trie':>9} | {'Trie':>7}")
    print("-" * 92)

    for n in sizes:
        sub = DynamicArray(n)
        for i in range(n):
            sub.append(full_data[i])

        tracemalloc.start()
        t0 = time.perf_counter()
        engine = YucatanPostalEngine(sub, cache_capacity=64)
        build_ms = (time.perf_counter() - t0) * 1000
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_mb = peak_bytes / (1024 * 1024)

        sample = sub[n - 1]
        cp_target = sample.d_codigo
        r_low, r_high = max(1000, sample.cp_int - 299), sample.cp_int
        pref = sample.norm_asenta[:5]

        reps_bf = 20 if n >= 50000 else 80
        reps_idx = 500

        # 1. Exacta: Fuerza Bruta vs Hash Table
        t0 = time.perf_counter()
        for _ in range(reps_bf):
            out = DynamicArray(4)
            for r in sub:
                if r.d_codigo == cp_target:
                    out.append(r)
        bf_ex = ((time.perf_counter() - t0) / reps_bf) * 1e6

        t0 = time.perf_counter()
        for _ in range(reps_idx):
            engine.hash_idx.get(cp_target)
        idx_ex = ((time.perf_counter() - t0) / reps_idx) * 1e6

        # 2. Rango: Fuerza Bruta vs AVL Tree
        t0 = time.perf_counter()
        for _ in range(reps_bf):
            out = DynamicArray(32)
            for r in sub:
                if r_low <= r.cp_int <= r_high:
                    out.append(r)
        bf_rg = ((time.perf_counter() - t0) / reps_bf) * 1e6

        t0 = time.perf_counter()
        for _ in range(reps_idx):
            engine.avl_idx.range_query(r_low, r_high)
        idx_rg = ((time.perf_counter() - t0) / reps_idx) * 1e6

        # 3. Autocompletado: Fuerza Bruta vs Prefix Trie
        t0 = time.perf_counter()
        for _ in range(reps_bf):
            out = DynamicArray(25)
            for r in sub:
                if r.norm_asenta.startswith(pref):
                    out.append(r)
        bf_pr = ((time.perf_counter() - t0) / reps_bf) * 1e6

        t0 = time.perf_counter()
        for _ in range(reps_idx):
            engine.trie_idx.autocomplete(pref, limit=25)
        idx_pr = ((time.perf_counter() - t0) / reps_idx) * 1e6

        bf_exact_list.append(bf_ex)
        idx_exact_list.append(idx_ex)
        bf_range_list.append(bf_rg)
        idx_range_list.append(idx_rg)
        bf_pref_list.append(bf_pr)
        idx_pref_list.append(idx_pr)

        pbst = PlainBST()
        for r in sub:
            pbst.insert(r.cp_int, r)
        plain_heights.append(pbst.height())
        avl_heights.append(engine.avl_idx.root.height)

        print(f"{n:>7} | {build_ms:>9.1f} | {peak_mb:>7.2f} | {bf_ex:>7.1f}µs | {idx_ex:>5.2f}µs | "
              f"{bf_rg:>7.1f}µs | {idx_rg:>5.1f}µs | {bf_pr:>7.1f}µs | {idx_pr:>5.1f}µs")

    print("\n=== TABLA 2: DEGRADACIÓN BST SIMPLE VS AVL (DATOS ORDENADOS) ===")
    for i, n in enumerate(sizes):
        print(f"N={n:>7} -> Altura PlainBST: {plain_heights[i]:>5} | Altura AVLTree: {avl_heights[i]:>2}")

    # Gráfica 1
    plt.figure(figsize=(8, 5))
    plt.plot(sizes, bf_exact_list, "o--", label="Fuerza Bruta Exacta O(N)")
    plt.plot(sizes, idx_exact_list, "o-", linewidth=2, label="ChainedHashTable O(1)")
    plt.plot(sizes, idx_range_list, "s-", linewidth=2, label="AVLTree Rango O(log U + K)")
    plt.plot(sizes, idx_pref_list, "^-", linewidth=2, label="PrefixTrie Autocompletado O(L + K)")
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("Tamaño del dataset (N registros)")
    plt.ylabel("Tiempo promedio por consulta (µs - escala log)")
    plt.title("Fuerza Bruta vs. Índices Especializados (CPdescarga.txt)")
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig("benchmarks/grafica1_busquedas.png", dpi=200)
    plt.close()

    # Gráfica 2
    plt.figure(figsize=(8, 5))
    plt.plot(sizes, plain_heights, "x--", color="crimson", linewidth=2, label="PlainBST (Degenera O(N))")
    plt.plot(sizes, avl_heights, "o-", color="teal", linewidth=2, label="AVLTree Autobalanceado O(log U)")
    plt.xlabel("Tamaño del dataset (N registros)")
    plt.ylabel("Altura máxima del árbol (niveles)")
    plt.title("Impacto del Autobalanceo ante Datos Pre-Ordenados")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig("benchmarks/grafica2_bst_vs_avl.png", dpi=200)
    plt.close()

    # Gráfica 3
    sort_sizes = [500, 1000, 2500, 5000]
    t_ins, t_mrg, t_hep = [], [], []
    print("\n=== TABLA 3: COMPARACIÓN DE ALGORITMOS DE ORDENAMIENTO (ms) ===")
    for sn in sort_sizes:
        base = DynamicArray(sn)
        for i in range(sn):
            base.append(full_data[(i * 7919) % len(full_data)])

        t0 = time.perf_counter()
        insertion_sort(base.copy())
        ms_ins = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        merge_sort(base.copy())
        ms_mrg = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        heap_sort(base.copy())
        ms_hep = (time.perf_counter() - t0) * 1000

        t_ins.append(ms_ins)
        t_mrg.append(ms_mrg)
        t_hep.append(ms_hep)
        print(f"N={sn:>5} | InsertionSort: {ms_ins:>7.2f} ms | MergeSort: {ms_mrg:>6.2f} ms | HeapSort: {ms_hep:>6.2f} ms")

    plt.figure(figsize=(8, 5))
    plt.plot(sort_sizes, t_ins, "o--", color="darkorange", linewidth=2, label="Insertion Sort O(N²)")
    plt.plot(sort_sizes, t_mrg, "s-", color="royalblue", linewidth=2, label="Merge Sort O(N log N)")
    plt.plot(sort_sizes, t_hep, "^-", color="seagreen", linewidth=2, label="Heap Sort O(N log N)")
    plt.xlabel("Número de registros ordenados (N)")
    plt.ylabel("Tiempo de ejecución (ms)")
    plt.title("Comparación de Familias de Ordenamiento Multi-Llave")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig("benchmarks/grafica3_ordenamientos.png", dpi=200)
    plt.close()

    print("\nListo. Gráficas guardadas en la carpeta benchmarks/.")


if __name__ == "__main__":
    run_all_benchmarks()