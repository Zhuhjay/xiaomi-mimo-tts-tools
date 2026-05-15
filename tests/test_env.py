import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mimo_tts_tool.env import load_dotenv, parse_dotenv_line  # noqa: E402


class DotenvTests(unittest.TestCase):
    def test_parse_basic_and_quoted_values(self):
        self.assertEqual(parse_dotenv_line("MIMO_API_KEY=abc"), ("MIMO_API_KEY", "abc"))
        self.assertEqual(
            parse_dotenv_line('MIMO_API_KEY="abc#123"'),
            ("MIMO_API_KEY", "abc#123"),
        )
        self.assertEqual(
            parse_dotenv_line("export MIMO_API_KEY='abc' # comment"),
            ("MIMO_API_KEY", "abc"),
        )

    def test_ignores_comments_and_invalid_lines(self):
        self.assertIsNone(parse_dotenv_line("# comment"))
        self.assertIsNone(parse_dotenv_line(""))
        self.assertIsNone(parse_dotenv_line("not valid"))
        self.assertIsNone(parse_dotenv_line("1BAD=value"))

    def test_load_dotenv_does_not_override_existing_env_by_default(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text("MIMO_API_KEY=from-file\n", encoding="utf-8")

            with patch.dict(os.environ, {"MIMO_API_KEY": "existing"}, clear=True):
                loaded = load_dotenv(env_path)

                self.assertEqual(loaded["MIMO_API_KEY"], "from-file")
                self.assertEqual(os.environ["MIMO_API_KEY"], "existing")

    def test_load_dotenv_can_override_existing_env(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text("MIMO_API_KEY=from-file\n", encoding="utf-8")

            with patch.dict(os.environ, {"MIMO_API_KEY": "existing"}, clear=True):
                load_dotenv(env_path, override=True)

                self.assertEqual(os.environ["MIMO_API_KEY"], "from-file")


if __name__ == "__main__":
    unittest.main()
