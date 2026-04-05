"""
Purpose:
Pruebas unitarias del reloj vectorial de 3 posiciones.

Owner:
Persona 3 - Sync Logic

Inputs:
- instancias de VectorClock
- vectores locales y remotos simulados

Outputs:
- validación del comportamiento esperado

Dependencies:
- unittest
- apps.backend.app.sync_logic.vector_clock

Config keys used:
- Ninguna

Related endpoints:
- Ninguno

Related entities:
- DistributedEvent

Common errors:
- imports incorrectos
- ejecutar pruebas fuera de la raíz del proyecto
"""

import unittest
from apps.backend.app.sync_logic.vector_clock import VectorClock


class TestVectorClock(unittest.TestCase):
    def test_initial_state(self):
        vc = VectorClock(node_id="NODE_1")
        self.assertEqual(vc.current_clock(), [0, 0, 0])

    def test_local_tick_node_1(self):
        vc = VectorClock(node_id="NODE_1")
        self.assertEqual(vc.tick(), [1, 0, 0])
        self.assertEqual(vc.tick(), [2, 0, 0])

    def test_local_tick_node_2(self):
        vc = VectorClock(node_id="NODE_2")
        self.assertEqual(vc.tick(), [0, 1, 0])

    def test_remote_merge_for_node_2(self):
        vc = VectorClock(node_id="NODE_2", clock=[1, 0, 0])
        updated = vc.update_from_remote([2, 3, 1])
        self.assertEqual(updated, [2, 4, 1])

    def test_remote_merge_for_node_3(self):
        vc = VectorClock(node_id="NODE_3", clock=[1, 2, 0])
        updated = vc.update_from_remote([1, 5, 4])
        self.assertEqual(updated, [1, 5, 5])

    def test_serialize(self):
        vc = VectorClock(node_id="NODE_1", clock=[2, 1, 3])
        self.assertEqual(vc.serialize(), [2, 1, 3])

    def test_deserialize(self):
        vc = VectorClock.deserialize("NODE_3", [4, 2, 1])
        self.assertEqual(vc.current_clock(), [4, 2, 1])

    def test_invalid_node(self):
        with self.assertRaises(ValueError):
            VectorClock(node_id="NODE_X")

    def test_invalid_clock_size(self):
        with self.assertRaises(ValueError):
            VectorClock(node_id="NODE_1", clock=[0, 0])

    def test_negative_clock_value(self):
        with self.assertRaises(ValueError):
            VectorClock(node_id="NODE_1", clock=[0, -1, 0])


if __name__ == "__main__":
    unittest.main()