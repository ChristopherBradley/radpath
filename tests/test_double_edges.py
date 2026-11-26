import unittest
from collections import Counter
from double_edges import choose_double_edges

class Test_double_edges(unittest.TestCase):

    def test_kite(self):
        edges = [[(244, 313), (309, 421)], [(309, 421), (420, 359)], [(420, 359), (244, 313)], [(244, 313), (350, 237)],
                 [(350, 237), (420, 359)], [(350, 237), (557, 134)]]
        double_edges = choose_double_edges(edges)
        # Should probably make the assertion allow the edges to be flipped too.
        assert double_edges == [((244, 313), (420, 359)), ((350, 237), (557, 134))], double_edges

    def test_every_odd_node_is_matched(self):
        """Regression: the furthest-apart pair of odd nodes used to be left unmatched, which broke the route.
        This graph is a tree, so every edge has to be run twice."""
        edges = [[(885, 992), (217, 989)], [(560, 811), (651, 137)], [(885, 992), (411, 669)], [(560, 811), (885, 992)]]
        double_edges = choose_double_edges(edges)
        degree = Counter(node for edge in edges + double_edges for node in edge)
        assert all(d % 2 == 0 for d in degree.values()), degree
        assert len(double_edges) == len(edges), double_edges

if __name__ == '__main__':
    unittest.main()
