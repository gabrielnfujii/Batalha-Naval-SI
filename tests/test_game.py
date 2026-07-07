import unittest

from batalha_naval.game import (
    CLIENT_HIT,
    CLIENT_MISS,
    CLIENT_SUNK,
    RESULT_HIT,
    RESULT_MISS,
    RESULT_SUNK,
    build_ship_cells,
    parse_coordinate,
    result_to_client_mark,
    translate_result,
)


class GameRulesTest(unittest.TestCase):
    def test_parse_coordinate_accepts_valid_coordinate(self) -> None:
        self.assertEqual(parse_coordinate("A1", 5), (0, 0))
        self.assertEqual(parse_coordinate("e5", 5), (4, 4))

    def test_parse_coordinate_rejects_invalid_coordinate(self) -> None:
        with self.assertRaises(ValueError):
            parse_coordinate("A0", 5)

        with self.assertRaises(ValueError):
            parse_coordinate("F1", 5)

        with self.assertRaises(ValueError):
            parse_coordinate("11", 5)

    def test_build_ship_cells_respects_orientation_and_direction(self) -> None:
        self.assertEqual(build_ship_cells("C3", "H", 3, 5, "D"), [(2, 2), (2, 3), (2, 4)])
        self.assertEqual(build_ship_cells("C3", "H", 3, 5, "E"), [(2, 2), (2, 1), (2, 0)])
        self.assertEqual(build_ship_cells("C3", "V", 3, 5, "B"), [(2, 2), (3, 2), (4, 2)])
        self.assertEqual(build_ship_cells("C3", "V", 3, 5, "C"), [(2, 2), (1, 2), (0, 2)])

    def test_build_ship_cells_rejects_out_of_bounds_ship(self) -> None:
        with self.assertRaises(ValueError):
            build_ship_cells("A1", "H", 3, 5, "E")

        with self.assertRaises(ValueError):
            build_ship_cells("A1", "V", 3, 5, "C")

    def test_result_helpers_are_shared_by_clients(self) -> None:
        self.assertEqual(result_to_client_mark(RESULT_MISS), CLIENT_MISS)
        self.assertEqual(result_to_client_mark(RESULT_HIT), CLIENT_HIT)
        self.assertEqual(result_to_client_mark(RESULT_SUNK), CLIENT_SUNK)
        self.assertEqual(translate_result(RESULT_SUNK), "afundou um navio")


if __name__ == "__main__":
    unittest.main()
