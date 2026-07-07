import unittest

from batalha_naval.protocol import CMD_ATTACK, build_message, parse_message, require_arg_count


class ProtocolTest(unittest.TestCase):
    def test_parse_message_normalizes_command_and_preserves_text(self) -> None:
        message = parse_message("info Ola jogador 1")

        self.assertEqual(message.command, "INFO")
        self.assertEqual(message.args, ("Ola", "jogador", "1"))
        self.assertEqual(message.text, "Ola jogador 1")

    def test_build_message_joins_arguments(self) -> None:
        self.assertEqual(build_message(CMD_ATTACK, "B3"), "ATTACK B3")
        self.assertEqual(build_message("INFO", "O jogo vai comecar."), "INFO O jogo vai comecar.")

    def test_build_message_rejects_line_breaks(self) -> None:
        with self.assertRaises(ValueError):
            build_message("INFO", "linha 1\nlinha 2")

    def test_require_arg_count_rejects_unexpected_shape(self) -> None:
        message = parse_message("ATTACK")

        with self.assertRaises(ValueError):
            require_arg_count(message, {1}, "ATTACK B3")


if __name__ == "__main__":
    unittest.main()
