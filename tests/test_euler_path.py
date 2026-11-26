import unittest
from euler_path import euler_path

class Test_euler_path(unittest.TestCase):

    def test_backtrack(self):
        """Ensure the system can backtrack to cover every node"""
        edges = [[(0,1),(0,2)], [(0,0),(0,1)]]
        double_edges = [[(0,0),(0,1)]]
        path, colours = euler_path(edges, double_edges)
        assert path == [((0,1),(0,0)), ((0,0), (0,1)), ((0,1),(0,2))], path
        assert len(colours) == len(path), colours

    def test_direction(self):
        """Ensure the path goes in a straight line"""
        edges = [[(0,0),(0,1)], [(0,1), (0,10)], [(0,1), (1,1)]]
        double_edges = [[(0,0),(0,1)], [(0,1), (0,10)], [(0,1), (1,1)]]
        path, colours = euler_path(edges, double_edges)
        assert path == [((0,0),(0,1)), ((0,1), (0,10)), ((0,10), (0,1)), ((0,1), (1,1)), ((1,1), (0,1)), ((0,1), (0,0))], path
        assert len(colours) == len(path), colours

    def test_disjoint(self):
        """A graph in two pieces can't be covered by one route"""
        edges = [[(0,0),(0,1)], [(5,5),(5,6)]]
        path, colours = euler_path(edges, edges)
        assert path is None and colours is None

if __name__ == '__main__':
    unittest.main()
