import unittest
from src.storage_and_indexes import load_cp_catalog, PlainBST, AVLTree
from src.sorting_and_ranking import insertion_sort, merge_sort, heap_sort, top_k_municipalities_by_density
from src.graph_and_history import MunicipalityGraph
from src.engine import YucatanPostalEngine


class TestPostalEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = load_cp_catalog("data/CPdescarga.txt", limit=5000)
        cls.engine = YucatanPostalEngine(cls.sample, cache_capacity=16)

    def test_exact_lookup_one_to_many_and_missing(self):
        res = self.engine.execute_query("EXACT", "01000")
        self.assertGreaterEqual(len(res), 1)
        self.assertEqual(res[0].d_asenta, "San Ángel")

        missing = self.engine.execute_query("EXACT", "99999")
        self.assertEqual(len(missing), 0)

    def test_avl_vs_plain_bst_sorted_skew(self):
        pbst = PlainBST()
        avl = AVLTree()
        for rec in self.sample:
            pbst.insert(rec.cp_int, rec)
            avl.insert(rec.cp_int, rec)
        self.assertGreater(pbst.height(), 500)
        self.assertLessEqual(avl.root.height, 14)

    def test_range_prefix_and_fuzzy(self):
        rng = self.engine.execute_query("RANGE", (1000, 1050))
        self.assertGreater(len(rng), 0)

        pref = self.engine.execute_query("PREFIX", "san ang")
        self.assertGreater(len(pref), 0)

        fuzzy = self.engine.execute_query("FUZZY", "san agel")
        self.assertGreater(len(fuzzy), 0)

    def test_three_sorting_families_match(self):
        s1 = insertion_sort(self.sample.copy())
        s2 = merge_sort(self.sample.copy())
        s3 = heap_sort(self.sample.copy())
        for i in range(len(s1)):
            self.assertEqual(s1[i].d_codigo, s2[i].d_codigo)
            self.assertEqual(s2[i].d_codigo, s3[i].d_codigo)
            self.assertEqual(s2[i].d_asenta, s3[i].d_asenta)

    def test_top_k_and_graph_routing(self):
        top3 = top_k_municipalities_by_density(self.sample, k=3)
        self.assertEqual(len(top3), 3)
        self.assertGreaterEqual(top3[0][0], top3[1][0])

        graph = MunicipalityGraph.build_from_records(self.sample)
        m0 = graph.node_names[0]
        hops = graph.bfs_within_hops(m0, max_hops=2)
        self.assertGreaterEqual(len(hops), 1)

    def test_lru_cache_and_undo_redo(self):
        self.engine.execute_query("EXACT", "01020")
        hits_before = self.engine.cache.hits
        self.engine.execute_query("EXACT", "01020")
        self.assertEqual(self.engine.cache.hits, hits_before + 1)

        self.engine.undo()
        restored = self.engine.redo()
        self.assertEqual(restored[1], "01020")


if __name__ == "__main__":
    unittest.main(verbosity=2)