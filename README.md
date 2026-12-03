# Yucatán Data Labs — Motor de Inteligencia Postal

Motor de indexación, ordenamiento y enrutamiento logístico desarrollado desde cero en Python para procesar el Catálogo Nacional de Códigos Postales de SEPOMEX (`CPdescarga.txt`, **144,593 asentamientos** válidos).

Cumpliendo con las restricciones del proyecto, todo el sistema opera **sin utilizar contenedores nativos de alto nivel** (`list`, `dict`, `set`, `heapq`, `deque`, `bisect`). Todas las estructuras de datos descansan sobre bloques de memoria contigua propios (`DynamicArray` respaldado por `ctypes.py_object`) y nodos enlazados explícitos.

## Integrantes del Equipo
* Cristian Alejandro Cab Xool
* Alejandro Hernandez Figueroa
* Arcadio Dardon Sanchez


## Estructura del Repositorio

```text
yucatan_data_labs/
├── benchmarks/
│   ├── run_benchmarks.py            # Medición de tiempos (time.perf_counter) y memoria (tracemalloc)
│   ├── grafica1_busquedas.png       # Comparativa Fuerza Bruta vs. Hash, AVL y Trie
│   ├── grafica2_bst_vs_avl.png      # Degradación de altura PlainBST vs. AVLTree
│   └── grafica3_ordenamientos.png   # Comparativa Insertion Sort, Merge Sort y Heap Sort
├── data/
│   └── CPdescarga.txt               # Catálogo oficial de Correos de México (codificación latin-1)
├── docs/
│   ├── Reporte_Tecnico.pdf          # Reporte técnico (máximo 6 páginas + Bitácora de IA)
│   └── Pitch_Inversionistas.pdf     # Presentación ejecutiva (8 diapositivas)
├── src/
│   ├── __init__.py
│   ├── storage_and_indexes.py       # DynamicArray (ctypes), ChainedHashTable, AVLTree, PrefixTrie, LRUCache
│   ├── sorting_and_ranking.py       # InsertionSort, MergeSort, HeapSort, TopKMinHeap
│   ├── graph_and_history.py         # MunicipalityGraph (BFS / Dijkstra), BatchQueue, QueryStack
│   └── engine.py                    # Orquestador central YucatanPostalEngine
├── tests/
│   └── test_all.py                  # Suite de pruebas unitarias automatizadas (6 casos)
├── main.py                          # Interfaz interactiva de consola (CLI)
├── surprise_runner.py               # Cargador resiliente y auditoría de archivos externos
├── .gitignore
└── README.md
```

## Requisitos e Instalación

* **Python 3.10 o superior** (probado en Python 3.14).
* **`matplotlib`** (utilizado exclusivamente en `benchmarks/run_benchmarks.py` para exportar las gráficas).

Para instalar la dependencia de graficación:
```bash
pip install matplotlib
```

## Instrucciones de Ejecución

Ubícate en la carpeta raíz `yucatan_data_labs` y ejecuta cualquiera de los siguientes módulos:

1. **Ejecutar pruebas unitarias (`unittest` — 6/6 casos de prueba):**
   ```bash
   python -m unittest tests/test_all.py
   ```

2. **Ejecutar benchmarks y generar las 3 gráficas en `benchmarks/`:**
   ```bash
   python -m benchmarks.run_benchmarks
   ```

3. **Iniciar la consola interactiva (Demo en vivo):**
   ```bash
   python main.py
   ```
   *Opciones disponibles en el menú:*
   * `1`: Búsqueda exacta por código postal (`ChainedHashTable`).
   * `2`: Búsqueda por rango numérico de códigos postales (`AVLTree`).
   * `3`: Autocompletado de colonias por prefijo (`PrefixTrie`).
   * `4`: Búsqueda difusa tolerante a errores tipográficos (`PrefixTrie` + Levenshtein podado).
   * `5`: Ranking Top-K de municipios con mayor densidad de asentamientos (`TopKMinHeap`).
   * `6`: Alcance logístico (`BFS`) y ruta de costo mínimo (`Dijkstra`) entre municipios.
   * `7`: Ejecución de consultas por lotes (`BatchQueue`).
   * `8`: Estadísticas de aciertos de caché (`LRUCache`) e historial (`Undo` / `Redo`).

4. **Ejecutar auditoría de ingesta resiliente (Ronda Sorpresa):**
   ```bash
   python surprise_runner.py
   ```