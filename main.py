import sys
import time
from src.storage_and_indexes import normalize_text
from src.sorting_and_ranking import top_k_municipalities_by_density
from src.graph_and_history import MunicipalityGraph
from src.engine import YucatanPostalEngine
from surprise_runner import load_resilient_catalog


def resolve_muni(graph: MunicipalityGraph, user_input: str) -> str:
    """Normaliza espacios, mayúsculas y acentos sin usar list nativa."""
    raw = user_input.replace(": :", "::")
    idx = raw.find("::")
    if idx != -1:
        cleaned = f"{raw[:idx].strip()} :: {raw[idx + 2:].strip()}"
    else:
        cleaned = raw.strip()
    target = normalize_text(cleaned)
    for name in graph.node_names:
        if normalize_text(name) == target:
            return name
    return cleaned


def load_system(filepath: str):
    """Carga un catálogo (.txt, .csv o .tsv) y reconstruye índices y grafo."""
    print(f"Cargando catálogo '{filepath}'...")
    t0 = time.perf_counter()
    records, enc, sep, dirty, dups = load_resilient_catalog(filepath, deduplicate=True)
    engine = YucatanPostalEngine(records, cache_capacity=128)
    graph = MunicipalityGraph.build_from_records(records)
    elapsed = (time.perf_counter() - t0) * 1000
    sep_label = "\\t" if sep == "\t" else sep
    print(
        f"Listo: {len(records)} registros indexados en {elapsed:.1f} ms "
        f"(encoding={enc}, sep='{sep_label}', sucias={dirty}, duplicados={dups}).\n"
    )
    return records, engine, graph


def run_cli():
    initial_path = sys.argv[1] if len(sys.argv) > 1 else "data/CPdescarga.txt"
    records, engine, graph = load_system(initial_path)

    menu = (
        "1) Búsqueda exacta por CP       2) Búsqueda por rango de CP\n"
        "3) Autocompletado por colonia   4) Búsqueda difusa (con typos)\n"
        "5) Top-K municipios densos      6) Ruta Dijkstra / Saltos BFS\n"
        "7) Ejecutar lote (BatchQueue)   8) Undo / Redo + Estadísticas LRU\n"
        "9) Cargar otro archivo (.txt / .csv)\n"
        "0) Salir\n> "
    )

    while True:
        op = input(menu).strip()
        if op == "0":
            break
        elif op == "1":
            cp = input("CP (5 dígitos, ej. 97000): ").strip().zfill(5)
            t0 = time.perf_counter()
            res = engine.execute_query("EXACT", cp)
            us = (time.perf_counter() - t0) * 1e6
            print(f"Resultados ({len(res)}) en {us:.2f} µs:")
            for r in res:
                print("  ", r)
        elif op == "2":
            try:
                lo = int(input("CP inicial (ej. 97000): ").strip())
                hi = int(input("CP final (ej. 97050): ").strip())
            except ValueError:
                print("Ingresa códigos postales numéricos válidos.")
                continue
            t0 = time.perf_counter()
            res = engine.execute_query("RANGE", (lo, hi))
            us = (time.perf_counter() - t0) * 1e6
            print(f"Total en rango: {len(res)} colonias en {us:.2f} µs (mostrando primeras 10):")
            for i in range(min(10, len(res))):
                print("  ", res[i])
        elif op == "3":
            pref = input("Prefijo de colonia (ej. Francisco): ").strip()
            t0 = time.perf_counter()
            res = engine.execute_query("PREFIX", pref)
            us = (time.perf_counter() - t0) * 1e6
            print(f"Sugerencias ({len(res)}) en {us:.2f} µs:")
            for r in res:
                print("  ", r)
        elif op == "4":
            q = input("Texto con posible error (ej. merda): ").strip()
            t0 = time.perf_counter()
            res = engine.execute_query("FUZZY", q)
            us = (time.perf_counter() - t0) * 1e6
            print(f"Coincidencias difusas ({len(res)}) en {us:.2f} µs:")
            for r in res:
                print("  ", r)
        elif op == "5":
            try:
                k = int(input("Valor de K (ej. 10): ").strip())
            except ValueError:
                print("Ingresa un número entero válido para K.")
                continue
            top_k = top_k_municipalities_by_density(records, k=k)
            for i in range(len(top_k)):
                print(f"  #{i+1}: {top_k[i][1]} -> {top_k[i][0]} asentamientos")
        elif op == "6":
            orig_raw = input("Origen (ej. Yucatán :: Mérida): ").strip()
            dest_raw = input("Destino (ej. Yucatán :: Kanasín): ").strip()
            orig = resolve_muni(graph, orig_raw)
            dest = resolve_muni(graph, dest_raw)
            reachable = graph.bfs_within_hops(orig, max_hops=1)
            cost, path = graph.dijkstra_shortest_path(orig, dest)
            print(f"Vecinos directos (BFS <= 1 salto) desde {orig}: {max(0, len(reachable) - 1)} municipios")
            print(f"Ruta Dijkstra ({orig} -> {dest}) | Costo mínimo: {cost:.2f} | Saltos: {max(0, len(path) - 1)}")
            for node in path:
                print("   ->", node)
        elif op == "7":
            engine.enqueue_batch("EXACT", "97000")
            engine.enqueue_batch("RANGE", (97000, 97020))
            engine.enqueue_batch("PREFIX", "merida")
            out = engine.run_batch()
            for item in out:
                print(f"  Batch {item[0]}({item[1]}) -> {item[2]} hits en {item[3]} µs")
        elif op == "8":
            print(f"LRU Hit Rate: {engine.cache.hit_rate():.1f}% (Hits={engine.cache.hits}, Misses={engine.cache.misses})")
            prev = engine.undo()
            print("Undo aplicado. Consulta actual en tope:", prev)
        elif op == "9":
            new_path = input("Ruta del archivo (ej. data/nuevo.csv): ").strip()
            try:
                records, engine, graph = load_system(new_path)
            except FileNotFoundError:
                print(f"No se encontró el archivo '{new_path}'. Se mantiene el catálogo actual.")


if __name__ == "__main__":
    run_cli()