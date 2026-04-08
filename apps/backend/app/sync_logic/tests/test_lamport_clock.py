"""
Purpose:
Pruebas unitarias del reloj lógico de Lamport.

Owner:
Persona 3 - Sync Logic

Inputs:
- instancias de LamportClock
- tiempos locales y remotos simulados

Outputs:
- validación del comportamiento esperado

Dependencies:
- unittest
- apps.backend.app.sync_logic.lamport_clock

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
from apps.backend.app.sync_logic.lamport_clock import LamportClock


class TestLamportClock(unittest.TestCase):
    def test_initial_state(self):
        clock = LamportClock(node_id="NODE_1")
        self.assertEqual(clock.current_time(), 0)

    def test_local_event_tick(self):
        clock = LamportClock(node_id="NODE_1")
        self.assertEqual(clock.tick(), 1)
        self.assertEqual(clock.tick(), 2)
        self.assertEqual(clock.current_time(), 2)

    def test_send_timestamp(self):
        clock = LamportClock(node_id="NODE_2")
        clock.tick()
        self.assertEqual(clock.send_timestamp(), 1)

    def test_remote_update_when_remote_is_greater(self):
        clock = LamportClock(node_id="NODE_2")
        clock.tick()
        updated = clock.update_from_remote(5)
        self.assertEqual(updated, 6)
        self.assertEqual(clock.current_time(), 6)

    def test_remote_update_when_local_is_greater(self):
        clock = LamportClock(node_id="NODE_3")
        clock.tick()
        clock.tick()
        clock.tick()
        updated = clock.update_from_remote(1)
        self.assertEqual(updated, 4)
        self.assertEqual(clock.current_time(), 4)

    def test_invalid_node(self):
        with self.assertRaises(ValueError):
            LamportClock(node_id="NODE_X")

    def test_negative_remote_time(self):
        clock = LamportClock(node_id="NODE_1")
        with self.assertRaises(ValueError):
            clock.update_from_remote(-1)


if __name__ == "__main__":
    unittest.main()