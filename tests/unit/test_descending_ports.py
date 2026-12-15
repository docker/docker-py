import unittest

from docker.utils.ports import build_port_bindings


class Regression(unittest.TestCase):
    def test_descending_container_range(self):
        with self.assertRaises(ValueError):
            build_port_bindings(['82-80/tcp'])

    def test_descending_host_range(self):
        with self.assertRaises(ValueError):
            build_port_bindings(['9002-9000:80'])

    def test_host_with_descending_container_range(self):
        with self.assertRaises(ValueError):
            build_port_bindings(['127.0.0.1::82-80'])

    def test_valid_ranges(self):
        self.assertEqual(build_port_bindings(['9000-9002:80']),
                         {'80': ['9000-9002']})
        self.assertEqual(build_port_bindings(['80-81/udp']),
                         {'80/udp': [None], '81/udp': [None]})
        self.assertEqual(build_port_bindings(['80-80']), {'80': [None]})
