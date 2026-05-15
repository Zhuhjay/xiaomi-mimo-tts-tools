from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mimo_tts_tool.client import TTSAudioResult  # noqa: E402
from mimo_tts_tool.web import (  # noqa: E402
    ParsedForm,
    RateLimitError,
    RateLimiter,
    UploadedFile,
    WebConfig,
    audio_mime,
    get_client_key,
    is_kill_switch_active,
    parse_request_form,
    result_to_payload,
    resolve_positive_int,
    synthesize_from_form,
)


class WebHelpersTests(unittest.TestCase):
    def test_urlencoded_form_parsing(self):
        form = parse_request_form(
            "application/x-www-form-urlencoded",
            b"mode=synth&text=hello&voice=Chloe",
        )

        self.assertEqual(
            form,
            ParsedForm(
                fields={"mode": "synth", "text": "hello", "voice": "Chloe"},
                files={},
            ),
        )

    def test_multipart_form_parsing_with_file(self):
        boundary = "----mimo"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="mode"\r\n\r\n'
            "clone\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="sample"; filename="voice.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
        ).encode("utf-8") + b"abc\r\n" + f"--{boundary}--\r\n".encode("utf-8")

        form = parse_request_form(f"multipart/form-data; boundary={boundary}", body)

        self.assertEqual(form.fields["mode"], "clone")
        self.assertEqual(
            form.files["sample"],
            UploadedFile(filename="voice.mp3", content_type="audio/mpeg", data=b"abc"),
        )

    def test_result_payload_encodes_audio(self):
        result = TTSAudioResult(
            audio=b"audio",
            audio_format="wav",
            model="mimo-v2.5-tts",
            raw_response={},
        )

        payload = result_to_payload(result)

        self.assertEqual(base64.b64decode(payload["audio"]), b"audio")
        self.assertEqual(payload["mime"], "audio/wav")
        self.assertEqual(payload["filename"], "mimo-tts.wav")

    def test_audio_mime_for_mp3(self):
        self.assertEqual(audio_mime("mp3"), "audio/mpeg")

    def test_kill_switch_active_when_file_exists(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            kill_file = Path(tmp_dir) / "disabled"
            config = make_config(kill_file=kill_file)

            self.assertFalse(is_kill_switch_active(config))
            kill_file.write_text("stop", encoding="utf-8")
            self.assertTrue(is_kill_switch_active(config))

    def test_text_length_limit_is_enforced_before_client_call(self):
        config = make_config(max_text_chars=3)
        form = ParsedForm(fields={"mode": "synth", "text": "hello"}, files={})

        with self.assertRaisesRegex(ValueError, "maximum is 3"):
            synthesize_from_form(config, form)

    def test_rate_limiter_rejects_minute_overflow(self):
        limiter = RateLimiter(max_per_minute=1, max_per_day=10, max_concurrent=1)

        limiter.acquire("127.0.0.1", now=1000)
        limiter.release()

        with self.assertRaises(RateLimitError):
            limiter.acquire("127.0.0.1", now=1001)

    def test_rate_limiter_releases_concurrency(self):
        limiter = RateLimiter(max_per_minute=10, max_per_day=10, max_concurrent=1)

        limiter.acquire("127.0.0.1", now=1000)
        with self.assertRaises(RateLimitError):
            limiter.acquire("127.0.0.2", now=1000)

        limiter.release()
        limiter.acquire("127.0.0.2", now=1001)
        limiter.release()

    def test_resolve_positive_int_prefers_cli_value(self):
        self.assertEqual(resolve_positive_int(3, "MISSING_ENV", 1), 3)

    def test_resolve_positive_int_rejects_zero(self):
        with self.assertRaises(ValueError):
            resolve_positive_int(0, "MISSING_ENV", 1)

    def test_client_key_ignores_forwarded_for_by_default(self):
        config = make_config()
        headers = {"X-Forwarded-For": "203.0.113.10, 10.0.0.1"}

        self.assertEqual(get_client_key("127.0.0.1", headers, config), "127.0.0.1")

    def test_client_key_uses_forwarded_for_when_trusted(self):
        config = make_config(trust_proxy=True)
        headers = {"X-Forwarded-For": "203.0.113.10, 10.0.0.1"}

        self.assertEqual(get_client_key("127.0.0.1", headers, config), "203.0.113.10")


def make_config(
    kill_file: Path | None = None,
    max_text_chars: int = 1000,
    trust_proxy: bool = False,
) -> WebConfig:
    return WebConfig(
        api_key="key",
        base_url="https://example.test/v1",
        timeout=1,
        access_token=None,
        kill_switch_file=kill_file or Path("missing.kill"),
        max_text_chars=max_text_chars,
        max_requests_per_minute=10,
        max_requests_per_day=100,
        max_concurrent=2,
        trust_proxy=trust_proxy,
        debug=None,
    )


if __name__ == "__main__":
    unittest.main()
