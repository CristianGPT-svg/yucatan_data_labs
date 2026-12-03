import sys
import time
import tracemalloc
from src.storage_and_indexes import DynamicArray, PostalRecord, ChainedHashTable, normalize_text
from src.engine import YucatanPostalEngine


def _detect_delimiter(filepath: str, encoding: str) -> str:
    """Detecta automáticamente el delimitador más probable (|, ,, ; o tab)."""
    c_pipe = c_comma = c_semi = c_tab = 0
    with open(filepath, "r", encoding=encoding, errors="replace") as f:
        checked = 0
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("El Catálogo"):
                continue
            c_pipe += line.count("|")
            c_comma += line.count(",")
            c_semi += line.count(";")
            c_tab += line.count("\t")
            checked += 1
            if checked >= 15:
                break

    best_sep = "|"
    best_count = c_pipe
    if c_comma > best_count:
        best_sep, best_count = ",", c_comma
    if c_semi > best_count:
        best_sep, best_count = ";", c_semi
    if c_tab > best_count:
        best_sep, best_count = "\t", c_tab
    return best_sep


def _split_delimited(line: str, sep: str) -> DynamicArray:
    """Divide una línea respetando comillas CSV usando exclusivamente DynamicArray."""
    cols = DynamicArray(16)
    in_quotes = False
    start = 0
    n = len(line)
    for i in range(n):
        ch = line[i]
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == sep and not in_quotes:
            val = line[start:i].strip()
            if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                val = val[1:-1].strip()
            cols.append(val)
            start = i + 1

    val = line[start:].strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        val = val[1:-1].strip()
    cols.append(val)
    return cols


def _get_col(cols: DynamicArray, idx: int, default: str = "") -> str:
    if idx < 0 or idx >= len(cols):
        return default
    return cols[idx].strip()


def load_resilient_catalog(filepath: str, deduplicate: bool = True):
    """
    Cargador universal blindado (.txt, .csv, .tsv):
    - Detecta UTF-8 o latin-1 en bloque de 64 KB.
    - Detecta delimitador (|, ,, ;, tab) y mapea columnas si hay encabezado.
    - Filtra filas corruptas y elimina duplicados en O(1) con ChainedHashTable.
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

    sep = _detect_delimiter(filepath, encoding_used)

    # Índices por defecto (formato oficial SEPOMEX de 14-15 columnas)
    idx_cp, idx_asenta, idx_tipo, idx_mnpio = 0, 1, 2, 3
    idx_estado, idx_ciudad, idx_oficina, idx_zona = 4, 5, 8, 13
    header_checked = False

    with open(filepath, "r", encoding=encoding_used, errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if not line or line.startswith("El Catálogo"):
                continue

            cols = _split_delimited(line, sep)

            # Detectar y mapear encabezado si existe en la primera fila útil
            if not header_checked:
                header_checked = True
                first_norm = normalize_text(_get_col(cols, 0))
                if first_norm in ("d_codigo", "codigo", "cp", "codigo_postal", "codigopostal"):
                    idx_tipo = idx_ciudad = idx_oficina = idx_zona = -1
                    for j in range(len(cols)):
                        col_name = normalize_text(cols[j])
                        if col_name in ("d_codigo", "codigo", "cp", "codigo_postal", "codigopostal"):
                            idx_cp = j
                        elif col_name in ("d_asenta", "asenta", "asentamiento", "colonia", "nombre"):
                            idx_asenta = j
                        elif col_name in ("d_tipo_asenta", "tipo_asenta", "tipo"):
                            idx_tipo = j
                        elif col_name in ("d_mnpio", "mnpio", "municipio"):
                            idx_mnpio = j
                        elif col_name in ("d_estado", "estado", "entidad"):
                            idx_estado = j
                        elif col_name in ("d_ciudad", "ciudad"):
                            idx_ciudad = j
                        elif col_name in ("c_oficina", "oficina"):
                            idx_oficina = j
                        elif col_name in ("d_zona", "zona"):
                            idx_zona = j
                    continue

            cp = _get_col(cols, idx_cp)
            asenta = _get_col(cols, idx_asenta)
            tipo_asenta = _get_col(cols, idx_tipo, "Asentamiento")
            mnpio = _get_col(cols, idx_mnpio, "Desconocido")
            estado = _get_col(cols, idx_estado)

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
                d_ciudad=_get_col(cols, idx_ciudad, mnpio),
                c_oficina=_get_col(cols, idx_oficina, cp_norm),
                d_zona=_get_col(cols, idx_zona, "Urbano"),
            ))

    return records, encoding_used, sep, stats_dirty, stats_duplicates


def run_surprise_audit(filepath: str):
    print(f"=== AUDITORÍA DE ARCHIVO EXTERNO: {filepath} ===")
    tracemalloc.start()
    t0 = time.perf_counter()

    records, enc, sep, dirty, dups = load_resilient_catalog(filepath, deduplicate=True)
    load_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    engine = YucatanPostalEngine(records, cache_capacity=256)
    index_ms = (time.perf_counter() - t1) * 1000

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    sep_label = "\\t (TAB)" if sep == "\t" else f"'{sep}'"
    print(f"Codificación detectada : {enc}")
    print(f"Delimitador detectado  : {sep_label}")
    print(f"Registros válidos      : {len(records)}")
    print(f"Filas sucias filtradas : {dirty}")
    print(f"Duplicados eliminados  : {dups}")
    print(f"Tiempo de carga        : {load_ms:.1f} ms")
    print(f"Tiempo de indexación   : {index_ms:.1f} ms")
    print(f"Memoria RAM pico       : {peak_bytes / (1024 * 1024):.2f} MB")
    return records, engine


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "data/CPdescarga.txt"
    run_surprise_audit(target)