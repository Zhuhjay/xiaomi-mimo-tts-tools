import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mimo_tts_tool.cli import main  # noqa: E402


class MimoTTSCLITests(unittest.TestCase):
    def test_voices_does_not_require_api_key(self):
        stdout = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            with contextlib.redirect_stdout(stdout):
                exit_code = main(["voices"])

        self.assertEqual(exit_code, 0)
        self.assertIn("mimo_default", stdout.getvalue())
        self.assertIn("Chloe", stdout.getvalue())

    def test_synth_missing_text_errors_before_api_key(self):
        stderr = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            with contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as ctx:
                    main(["synth", "--out", "x.wav"])

        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("text is required", stderr.getvalue())

    def test_design_missing_voice_prompt_mentions_voice_prompt_options(self):
        stderr = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            with contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as ctx:
                    main(
                        [
                            "design",
                            "--text",
                            "hello",
                            "--out",
                            "x.wav",
                        ]
                    )

        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("--voice-prompt", stderr.getvalue())

    def test_cli_loads_api_key_from_env_file(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / ".env"
            env_path.write_text("MIMO_API_KEY=from-file\n", encoding="utf-8")

            with patch("mimo_tts_tool.cli.MimoTTSClient") as client_cls:
                client = client_cls.return_value
                client.synthesize_with_builtin_voice.return_value.audio = b"data"
                client.synthesize_with_builtin_voice.return_value.audio_format = "wav"
                with patch("mimo_tts_tool.cli.save_audio_file") as save_audio:
                    save_audio.return_value = Path("out.wav")
                    with contextlib.redirect_stdout(io.StringIO()):
                        exit_code = main(
                            [
                                "synth",
                                "--env-file",
                                str(env_path),
                                "--text",
                                "hello",
                                "--out",
                                "out.wav",
                            ]
                        )

            self.assertEqual(exit_code, 0)
            self.assertEqual(client_cls.call_args.kwargs["api_key"], None)


if __name__ == "__main__":
    unittest.main()
