from __future__ import annotations

import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-tts"
VOICE_DESIGN_MODEL = "mimo-v2.5-tts-voicedesign"
VOICE_CLONE_MODEL = "mimo-v2.5-tts-voiceclone"
MAX_CLONE_BASE64_BYTES = 10 * 1024 * 1024


class MimoTTSError(RuntimeError):
    """Base exception for MiMo TTS failures."""


class MimoTTSConfigError(MimoTTSError):
    """Raised when required local configuration is missing or invalid."""


class MimoTTSResponseError(MimoTTSError):
    """Raised when the remote API returns an unexpected response shape."""


class JsonTransport(Protocol):
    def post_json(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class TTSAudioResult:
    audio: bytes
    audio_format: str
    model: str
    raw_response: dict[str, Any]


class UrllibJsonTransport:
    def post_json(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                response_body = response.read()
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            raise MimoTTSError(
                f"MiMo API HTTP {exc.code}: {details or exc.reason}"
            ) from exc
        except urllib.error.URLError as exc:
            raise MimoTTSError(f"MiMo API request failed: {exc.reason}") from exc

        try:
            parsed = json.loads(response_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            preview = response_body[:500].decode("utf-8", errors="replace")
            raise MimoTTSResponseError(
                f"MiMo API returned non-JSON response: {preview}"
            ) from exc

        if not isinstance(parsed, dict):
            raise MimoTTSResponseError("MiMo API returned a non-object JSON response")
        return parsed


class MimoTTSClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 120.0,
        transport: JsonTransport | None = None,
        debug: bool | None = None,
    ) -> None:
        self.api_key = os.environ.get("MIMO_API_KEY") if api_key is None else api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport or UrllibJsonTransport()
        self.debug = is_debug_enabled() if debug is None else debug

        if not self.api_key:
            raise MimoTTSConfigError(
                "Missing MiMo API key. Set MIMO_API_KEY or pass api_key."
            )

    def synthesize_with_builtin_voice(
        self,
        text: str,
        voice: str = "mimo_default",
        style: str | None = None,
        audio_format: str = "wav",
    ) -> TTSAudioResult:
        payload = {
            "model": DEFAULT_MODEL,
            "messages": self._tts_messages(text=text, user_content=style or ""),
            "audio": {
                "format": audio_format,
                "voice": voice,
            },
        }
        return self._create_audio(payload=payload, audio_format=audio_format)

    def synthesize_with_voice_design(
        self,
        voice_prompt: str,
        text: str | None = None,
        audio_format: str = "wav",
        optimize_text_preview: bool = False,
    ) -> TTSAudioResult:
        messages = [{"role": "user", "content": voice_prompt}]
        if text:
            messages.append({"role": "assistant", "content": text})
        elif not optimize_text_preview:
            raise MimoTTSConfigError(
                "Voice design requires text unless optimize_text_preview is enabled."
            )

        payload = {
            "model": VOICE_DESIGN_MODEL,
            "messages": messages,
            "audio": {
                "format": audio_format,
                "optimize_text_preview": optimize_text_preview,
            },
        }
        return self._create_audio(payload=payload, audio_format=audio_format)

    def synthesize_with_voice_clone(
        self,
        text: str,
        sample_path: str | Path,
        style: str | None = None,
        audio_format: str = "wav",
    ) -> TTSAudioResult:
        voice_data_uri = encode_clone_sample(sample_path)
        payload = {
            "model": VOICE_CLONE_MODEL,
            "messages": self._tts_messages(text=text, user_content=style or ""),
            "audio": {
                "format": audio_format,
                "voice": voice_data_uri,
            },
        }
        return self._create_audio(payload=payload, audio_format=audio_format)

    def synthesize_with_voice_clone_data(
        self,
        text: str,
        sample_bytes: bytes,
        sample_name: str,
        style: str | None = None,
        audio_format: str = "wav",
    ) -> TTSAudioResult:
        voice_data_uri = encode_clone_sample_bytes(sample_bytes, sample_name)
        payload = {
            "model": VOICE_CLONE_MODEL,
            "messages": self._tts_messages(text=text, user_content=style or ""),
            "audio": {
                "format": audio_format,
                "voice": voice_data_uri,
            },
        }
        return self._create_audio(payload=payload, audio_format=audio_format)

    def _create_audio(
        self,
        payload: dict[str, Any],
        audio_format: str,
    ) -> TTSAudioResult:
        url = f"{self.base_url}/chat/completions"
        self._debug(f"POST {url} payload={response_preview(payload)}")
        try:
            response = self.transport.post_json(
                url=url,
                headers={
                    "api-key": self.api_key or "",
                    "Content-Type": "application/json",
                },
                payload=payload,
                timeout=self.timeout,
            )
        except MimoTTSError as exc:
            self._debug(f"request failed: {exc}")
            raise

        self._debug(f"response={response_preview(response)}")
        audio_data = extract_audio_data(response)
        try:
            audio_bytes = base64.b64decode(audio_data, validate=True)
        except ValueError as exc:
            raise MimoTTSResponseError("MiMo API returned invalid base64 audio") from exc

        model = str(response.get("model") or payload.get("model") or "")
        return TTSAudioResult(
            audio=audio_bytes,
            audio_format=audio_format,
            model=model,
            raw_response=response,
        )

    @staticmethod
    def _tts_messages(text: str, user_content: str) -> list[dict[str, str]]:
        if not text:
            raise MimoTTSConfigError("TTS text cannot be empty.")
        return [
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": text},
        ]

    def _debug(self, message: str) -> None:
        if self.debug:
            print(f"mimo-tts debug: {message}", file=sys.stderr, flush=True)


def extract_audio_data(response: dict[str, Any]) -> str:
    api_error = describe_api_error(response)
    if api_error:
        raise MimoTTSResponseError(api_error)

    try:
        choices = response["choices"]
        message = choices[0]["message"]
        audio = message["audio"]
        audio_data = audio["data"]
    except (KeyError, IndexError, TypeError) as exc:
        raise MimoTTSResponseError(
            "MiMo API response did not contain choices[0].message.audio.data; "
            f"response preview: {response_preview(response)}"
        ) from exc

    if not isinstance(audio_data, str) or not audio_data:
        raise MimoTTSResponseError("MiMo API returned empty audio data")
    return audio_data


def describe_api_error(response: dict[str, Any]) -> str | None:
    error = response.get("error")
    if isinstance(error, dict):
        message = error.get("message") or error.get("msg") or error.get("detail")
        code = error.get("code") or error.get("type")
        if message and code:
            return f"MiMo API error: {message} (code: {code})"
        if message:
            return f"MiMo API error: {message}"
        return f"MiMo API error: {response_preview(error)}"
    if isinstance(error, str) and error:
        return f"MiMo API error: {error}"

    if "choices" not in response:
        message = response.get("message") or response.get("msg") or response.get("detail")
        code = response.get("code") or response.get("status")
        if message and code:
            return f"MiMo API error: {message} (code: {code})"
        if message:
            return f"MiMo API error: {message}"

    return None


def response_preview(value: Any, max_chars: int = 500) -> str:
    def scrub(item: Any) -> Any:
        if isinstance(item, dict):
            scrubbed = {}
            for key, child in item.items():
                lower_key = key.lower()
                if lower_key in {"api-key", "api_key", "authorization", "token"}:
                    scrubbed[key] = "<redacted>"
                elif key == "data" and isinstance(child, str) and len(child) > 120:
                    scrubbed[key] = f"<{len(child)} base64 chars>"
                elif key == "voice" and isinstance(child, str) and child.startswith("data:"):
                    scrubbed[key] = f"<{len(child)} data-uri chars>"
                else:
                    scrubbed[key] = scrub(child)
            return scrubbed
        if isinstance(item, list):
            return [scrub(child) for child in item[:3]]
        if isinstance(item, str) and len(item) > 180:
            return f"{item[:140]}...<{len(item)} chars>"
        return item

    preview = json.dumps(scrub(value), ensure_ascii=False, separators=(",", ":"))
    if len(preview) > max_chars:
        return f"{preview[:max_chars]}..."
    return preview


def is_debug_enabled() -> bool:
    return os.environ.get("MIMO_TTS_DEBUG", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def encode_clone_sample(sample_path: str | Path) -> str:
    path = Path(sample_path)
    if not path.exists():
        raise MimoTTSConfigError(f"Clone sample does not exist: {path}")
    if not path.is_file():
        raise MimoTTSConfigError(f"Clone sample is not a file: {path}")

    mime_type = detect_supported_audio_mime(path)
    try:
        sample_bytes = path.read_bytes()
    except OSError as exc:
        raise MimoTTSConfigError(f"Could not read clone sample: {path}") from exc
    return encode_audio_data_uri(sample_bytes, mime_type)


def encode_clone_sample_bytes(sample_bytes: bytes, sample_name: str) -> str:
    if not sample_bytes:
        raise MimoTTSConfigError("Clone sample cannot be empty.")
    mime_type = detect_supported_audio_mime(Path(sample_name))
    return encode_audio_data_uri(sample_bytes, mime_type)


def encode_audio_data_uri(sample_bytes: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(sample_bytes).decode("ascii")

    if len(encoded.encode("ascii")) > MAX_CLONE_BASE64_BYTES:
        raise MimoTTSConfigError(
            "Clone sample is too large after base64 encoding; maximum is 10 MB."
        )
    return f"data:{mime_type};base64,{encoded}"


def detect_supported_audio_mime(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".mp3":
        return "audio/mpeg"
    if suffix == ".wav":
        return "audio/wav"

    guessed_type, _ = mimetypes.guess_type(str(path))
    if guessed_type in {"audio/mpeg", "audio/mp3", "audio/wav"}:
        return guessed_type

    raise MimoTTSConfigError("Clone sample must be an mp3 or wav file.")


def save_audio_file(result: TTSAudioResult, output_path: str | Path) -> Path:
    path = Path(output_path)
    if path.parent != Path("."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(result.audio)
    return path
