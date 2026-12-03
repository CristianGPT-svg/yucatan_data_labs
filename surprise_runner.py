import time
import tracemalloc
from src.storage_and_indexes import DynamicArray, PostalRecord, ChainedHashTable, normalize_text
from src.engine import YucatanPostalEngine


def _split_pipe(line: str) -> DynamicArray:
    """Divide una línea por '|' usando exclusivamente DynamicArray (sin list nativa)."""
    cols = DynamicArray(16)
    start = 0
    while True:
        idx = line.find("|", start)
        if idx == -1:
            cols.append(line[start:])
            break
        cols.append(line[start:idx])
        start = idx + 1
    return cols


def load_resilient_catalog(filepath: str, deduplicate: bool = True):
    """
    Cargador resiliente para auditoría de catálogos postales externos:
    - Detecta UTF-8 o latin-1 automáticamente leyendo un bloque de 64 KB.
    - Filtra valores sucios o líneas rotas sin detenerse y sin usar contenedores nativos.
    - Elimina duplicados exactos en O(1) usando ChainedHashTable propia.
    """
    records = DynamicArray(16384)
    seen = ChainedHashTable(initial_buckets=16384)

    stats_dirty = 0
    stats_duplicates = 0

    encoding_used = "utf-8"
    try:
        with open(filepath, "r", encoding="utf-8") as test_f:
            test_f.read(65536)
    except UnicodeDecodeError:
        encoding_used = "latin-1"

    with open(filepath, "r", encoding=encoding_used, errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if not line or line.startswith("El Catálogo") or line.startswith("d_codigo|"):
                continue

            cols = _split_pipe(line)
            if len(cols) < 14:
                stats_dirty += 1
                continue

            cp = cols[0].strip()
            asenta = cols[1].strip()
            tipo_asenta = cols[2].strip()
            mnpio = cols[3].strip()
            estado = cols[4].strip()

            if not cp.isdigit() or len(cp) > 5 or not asenta or not estado:
                stats_dirty += 1
                continue

            cp_norm = cp.zfill(5)

            if deduplicate:
                dedup_key = f"{cp_norm}|{normalize_text(asenta)}|{normalize_text(tipo_asenta)}|{normalize_text(mnpio)}"
                if len(seen.get(dedup_key)) > 0:
                    stats_duplicates += 1
                    continue
                seen.insert(dedup_key, True)

            records.append(PostalRecord(
                d_codigo=cp_norm,
                d_asenta=asenta,
                d_tipo_asenta=tipo_asenta,
                d_mnpio=mnpio,
                d_estado=estado,
                d_ciudad=cols[5].strip(),
                c_oficina=cols[8].strip(),
                d_zona=cols[13].strip(),
            ))

    return records, encoding_used, stats_dirty, stats_duplicates


def run_surprise_audit(filepath: str):
    print(f"=== AUDITORÍA DE ARCHIVO EXTERNO: {filepath} ===")
    tracemalloc.start()
    t0 = time.perf_counter()

    records, enc, dirty, dups = load_resilient_catalog(filepath, deduplicate=True)
    load_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    engine = YucatanPostalEngine(records, cache_capacity=256)
    index_ms = (time.perf_counter() - t1) * 1000

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"Codificación detectada : {enc}")
    print(f"Registros válidos      : {len(records)}")
    print(f"Filas sucias filtradas : {dirty}")
    print(f"Duplicados eliminados  : {dups}")
    print(f"Tiempo de carga        : {load_ms:.1f} ms")
    print(f"Tiempo de indexación   : {index_ms:.1f} ms")
    print(f"Memoria RAM pico       : {peak_bytes / (1024 * 1024):.2f} MB")
    return records, engine


if __name__ == "__main__":
    run_surprise_audit("data/CPdescarga.txt")