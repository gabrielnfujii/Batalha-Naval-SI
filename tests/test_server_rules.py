import unittest

from batalha_naval.config import BOARD_SIZE
from batalha_naval.game import RESULT_HIT, RESULT_MISS, RESULT_SUNK, create_board
from batalha_naval.server_app import PlayerState, all_ships_destroyed, place_ship, register_attack


def make_player(name: str = "Jogador") -> PlayerState:
    return PlayerState(conn=None, reader=None, writer=None, name=name, board=create_board(BOARD_SIZE))


class ServerRulesTest(unittest.TestCase):
    def test_place_ship_rejects_overlap(self) -> None:
        player = make_player()
        place_ship(player, "A1", "H", 2, "D")

        with self.assertRaises(ValueError):
            place_ship(player, "A1", "V", 2, "B")

    def test_register_attack_tracks_miss_and_repeated_attack(self) -> None:
        defender = make_player()

        self.assertEqual(register_attack(defender, "C3"), RESULT_MISS)

        with self.assertRaises(ValueError):
            register_attack(defender, "C3")

    def test_register_attack_reports_hit_sunk_and_victory(self) -> None:
        defender = make_player()
        place_ship(defender, "A1", "H", 2, "D")

        self.assertEqual(register_attack(defender, "A1"), RESULT_HIT)
        self.assertFalse(all_ships_destroyed(defender))
        self.assertEqual(register_attack(defender, "A2"), RESULT_SUNK)
        self.assertTrue(all_ships_destroyed(defender))


if __name__ == "__main__":
    unittest.main()
