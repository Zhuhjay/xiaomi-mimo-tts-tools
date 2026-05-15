import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mimo_tts_tool.client import (  # noqa: E402
    DEFAULT_BASE_URL,
    MimoTTSClient,
    MimoTTSConfigError,
    MimoTTSResponseError,
    encode_clone_sample,
    extract_audio_data,
    response_preview,
)


class FakeTransport:
    def __init__(self):
        self.calls = []

    def post_json(self, url, headers, payload, timeout):
        self.calls.append(
            {
                "url": url,
                "headers": headers,
                "payload": payload,
                "timeout": timeout,
            }
        )
        return {
            "model": payload["model"],
            "choices": [
                {
                    "message": {
                        "audio": {
                            "data": base64.b64encode(b"audio-bytes").decode("ascii")
                        }
                    }
                }
            ],
        }


class MimoTTSClientTests(unittest.TestCase):
    def test_builtin_voice_payload_and_audio_decoding(self):
        transport = FakeTransport()
        client = MimoTTSClient(api_key="key", transport=transport)

        result = client.synthesize_with_builtin_voice(
            text="hello",
            voice="Chloe",
            style="bright",
        )

        self.assertEqual(result.audio, b"audio-bytes")
        call = transport.calls[0]
        self.assertEqual(call["url"], f"{DEFAULT_BASE_URL}/chat/completions")
        self.assertEqual(call["headers"]["api-key"], "key")
        self.assertEqual(call["payload"]["model"], "mimo-v2.5-tts")
        self.assertEqual(call["payload"]["messages"][0]["content"], "bright")
        self.assertEqual(call["payload"]["messages"][1]["content"], "hello")
        self.assertEqual(call["payload"]["audio"]["voice"], "Chloe")
        self.assertEqual(call["payload"]["audio"]["format"], "wav")

    def test_voice_design_can_omit_assistant_with_optimize_preview(self):
        transport = FakeTransport()
        client = MimoTTSClient(api_key="key", transport=transport)

        client.synthesize_with_voice_design(
            voice_prompt="young male voice",
            optimize_text_preview=True,
        )

        payload = transport.calls[0]["payload"]
        self.assertEqual(payload["model"], "mimo-v2.5-tts-voicedesign")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "young male voice"}])
        self.assertTrue(payload["audio"]["optimize_text_preview"])

    def test_voice_design_requires_text_without_optimize_preview(self):
        client = MimoTTSClient(api_key="key", transport=FakeTransport())

        with self.assertRaises(MimoTTSConfigError):
            client.synthesize_with_voice_design(voice_prompt="young male voice")

    def test_clone_sample_data_uri_and_payload(self):
        transport = FakeTransport()
        client = MimoTTSClient(api_key="key", transport=transport)

        with tempfile.TemporaryDirectory() as tmp_dir:
            sample = Path(tmp_dir) / "voice.mp3"
            sample.write_bytes(b"sample")

            client.synthesize_with_voice_clone(
                text="hello",
                sample_path=sample,
                style="calm",
            )

        payload = transport.calls[0]["payload"]
        self.assertEqual(payload["model"], "mimo-v2.5-tts-voiceclone")
        self.assertEqual(payload["messages"][0]["content"], "calm")
        self.assertTrue(payload["audio"]["voice"].startswith("data:audio/mpeg;base64,"))

    def test_encode_clone_sample_rejects_unsupported_format(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            sample = Path(tmp_dir) / "voice.ogg"
            sample.write_bytes(b"sample")

            with self.assertRaises(MimoTTSConfigError):
                encode_clone_sample(sample)

    def test_missing_api_key_is_config_error(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(MimoTTSConfigError):
                MimoTTSClient(api_key="")

    def test_extract_audio_data_reports_api_error_body(self):
        with self.assertRaisesRegex(
            MimoTTSResponseError,
            r"MiMo API error: content rejected \(code: content_policy\)",
        ):
            extract_audio_data(
                {"error": {"message": "content rejected", "code": "content_policy"}}
            )

    def test_extract_audio_data_includes_preview_when_audio_missing(self):
        with self.assertRaisesRegex(
            MimoTTSResponseError,
            r"response preview: .*finish_reason",
        ):
            extract_audio_data(
                {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]}
            )

    def test_response_preview_redacts_large_audio_fields(self):
        preview = response_preview(
            {
                "audio": {
                    "voice": "data:audio/mpeg;base64," + ("a" * 200),
                    "data": "b" * 200,
                }
            }
        )

        self.assertIn("<223 data-uri chars>", preview)
        self.assertIn("<200 base64 chars>", preview)


if __name__ == "__main__":
    unittest.main()
