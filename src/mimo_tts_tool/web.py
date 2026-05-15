from __future__ import annotations

import argparse
import base64
import json
import os
import threading
import time
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import parse_qs, urlparse

from .client import DEFAULT_BASE_URL, MimoTTSClient, MimoTTSError, TTSAudioResult
from .env import load_dotenv
from .voices import BUILTIN_VOICES

MAX_REQUEST_BYTES = 12 * 1024 * 1024
STATIC_PACKAGE = "mimo_tts_tool.web_static"


@dataclass(frozen=True)
class UploadedFile:
    filename: str
    content_type: str
    data: bytes


@dataclass(frozen=True)
class ParsedForm:
    fields: dict[str, str]
    files: dict[str, UploadedFile]


@dataclass(frozen=True)
class WebConfig:
    api_key: str | None
    base_url: str
    timeout: float
    access_token: str | None
    kill_switch_file: Path
    max_text_chars: int
    max_requests_per_minute: int
    max_requests_per_day: int
    max_concurrent: int
    trust_proxy: bool
    debug: bool | None = None


class RateLimitError(RuntimeError):
    pass


class RateLimiter:
    def __init__(
        self,
        max_per_minute: int,
        max_per_day: int,
        max_concurrent: int,
    ) -> None:
        self.max_per_minute = max_per_minute
        self.max_per_day = max_per_day
        self.max_concurrent = max_concurrent
        self.lock = threading.Lock()
        self.minute_hits: dict[str, list[float]] = {}
        self.day_hits: dict[str, list[float]] = {}
        self.in_flight = 0

    def acquire(self, key: str, now: float | None = None) -> None:
        timestamp = time.time() if now is None else now
        with self.lock:
            if self.in_flight >= self.max_concurrent:
                raise RateLimitError("Too many concurrent synthesis requests")

            minute_window = timestamp - 60
            day_window = timestamp - 86400
            minute_hits = [
                item for item in self.minute_hits.get(key, []) if item >= minute_window
            ]
            day_hits = [item for item in self.day_hits.get(key, []) if item >= day_window]

            if len(minute_hits) >= self.max_per_minute:
                self.minute_hits[key] = minute_hits
                self.day_hits[key] = day_hits
                raise RateLimitError("Rate limit exceeded; try again later")
            if len(day_hits) >= self.max_per_day:
                self.minute_hits[key] = minute_hits
                self.day_hits[key] = day_hits
                raise RateLimitError("Daily request limit exceeded")

            minute_hits.append(timestamp)
            day_hits.append(timestamp)
            self.minute_hits[key] = minute_hits
            self.day_hits[key] = day_hits
            self.in_flight += 1

    def release(self) -> None:
        with self.lock:
            self.in_flight = max(0, self.in_flight - 1)


class MimoTTSWebServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], config: WebConfig) -> None:
        super().__init__(server_address, MimoTTSWebHandler)
        self.config = config
        self.rate_limiter = RateLimiter(
            max_per_minute=config.max_requests_per_minute,
            max_per_day=config.max_requests_per_day,
            max_concurrent=config.max_concurrent,
        )


class MimoTTSWebHandler(BaseHTTPRequestHandler):
    server: MimoTTSWebServer

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self.send_static("index.html", "text/html; charset=utf-8")
        elif path == "/static/app.css":
            self.send_static("app.css", "text/css; charset=utf-8")
        elif path == "/static/app.js":
            self.send_static("app.js", "application/javascript; charset=utf-8")
        elif path == "/api/voices":
            self.send_json({"voices": [voice.__dict__ for voice in BUILTIN_VOICES]})
        elif path == "/api/config":
            self.send_json(
                {
                    "apiKeyConfigured": bool(resolve_api_key(self.server.config)),
                    "accessTokenRequired": bool(resolve_access_token(self.server.config)),
                    "killSwitchActive": is_kill_switch_active(self.server.config),
                    "limits": {
                        "maxTextChars": self.server.config.max_text_chars,
                        "maxRequestsPerMinute": self.server.config.max_requests_per_minute,
                        "maxRequestsPerDay": self.server.config.max_requests_per_day,
                        "maxConcurrent": self.server.config.max_concurrent,
                    },
                }
            )
        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/synthesize":
            self.send_error_json(HTTPStatus.NOT_FOUND, "Not found")
            return
        if is_kill_switch_active(self.server.config):
            self.send_error_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                "Synthesis is disabled by the kill switch",
            )
            return
        if not self.is_authorized():
            self.send_error_json(HTTPStatus.UNAUTHORIZED, "Access token is required")
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error_json(HTTPStatus.BAD_REQUEST, "Invalid Content-Length")
            return

        if content_length <= 0:
            self.send_error_json(HTTPStatus.BAD_REQUEST, "Request body is empty")
            return
        if content_length > MAX_REQUEST_BYTES:
            self.send_error_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request is too large")
            return

        client_key = get_client_key(self.client_address[0], self.headers, self.server.config)
        try:
            self.server.rate_limiter.acquire(client_key)
        except RateLimitError as exc:
            self.send_error_json(HTTPStatus.TOO_MANY_REQUESTS, str(exc))
            return

        try:
            body = self.rfile.read(content_length)
            form = parse_request_form(self.headers.get("Content-Type", ""), body)
            mode = field(form, "mode", "synth")
            text_chars = len(field(form, "text", ""))
            log_event(
                f"synthesis request client={client_key} mode={mode} "
                f"text_chars={text_chars}"
            )
            result = synthesize_from_form(self.server.config, form)
        except MimoTTSError as exc:
            log_event(f"synthesis failed client={client_key}: {exc}")
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        except ValueError as exc:
            log_event(f"bad synthesis request client={client_key}: {exc}")
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        except Exception as exc:
            log_event(f"unexpected synthesis error client={client_key}: {exc}")
            self.send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))
            return
        finally:
            self.server.rate_limiter.release()

        log_event(
            f"synthesis succeeded client={client_key} model={result.model} "
            f"format={result.audio_format} bytes={len(result.audio)}"
        )
        self.send_json(result_to_payload(result))

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")

    def send_static(self, name: str, content_type: str) -> None:
        try:
            data = resources.files(STATIC_PACKAGE).joinpath(name).read_bytes()
        except FileNotFoundError:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Static file not found")
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_error_json(self, status: HTTPStatus, message: str) -> None:
        self.send_json({"error": message}, status=status)

    def is_authorized(self) -> bool:
        expected = resolve_access_token(self.server.config)
        if not expected:
            return True
        provided = self.headers.get("X-Mimo-Web-Token", "")
        return provided == expected


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        load_dotenv(args.env_file)
    except OSError as exc:
        print(f"mimo-tts-web: could not load env file {args.env_file}: {exc}")
        return 1

    try:
        access_token = args.access_token
        if access_token is None:
            access_token = os.environ.get("MIMO_WEB_TOKEN")
        kill_switch_file = args.kill_switch_file or os.environ.get(
            "MIMO_TTS_KILL_SWITCH", "tmp/mimo-tts.disabled"
        )
        max_text_chars = resolve_positive_int(
            args.max_text_chars, "MIMO_TTS_MAX_TEXT_CHARS", 1000
        )
        max_requests_per_minute = resolve_positive_int(
            args.max_requests_per_minute, "MIMO_TTS_MAX_REQUESTS_PER_MINUTE", 10
        )
        max_requests_per_day = resolve_positive_int(
            args.max_requests_per_day, "MIMO_TTS_MAX_REQUESTS_PER_DAY", 200
        )
        max_concurrent = resolve_positive_int(
            args.max_concurrent, "MIMO_TTS_MAX_CONCURRENT", 2
        )
    except ValueError as exc:
        print(f"mimo-tts-web: {exc}")
        return 1

    config = WebConfig(
        api_key=args.api_key,
        base_url=args.base_url,
        timeout=args.timeout,
        access_token=access_token,
        kill_switch_file=Path(kill_switch_file),
        max_text_chars=max_text_chars,
        max_requests_per_minute=max_requests_per_minute,
        max_requests_per_day=max_requests_per_day,
        max_concurrent=max_concurrent,
        trust_proxy=args.trust_proxy,
        debug=True if args.debug else None,
    )
    server = MimoTTSWebServer((args.host, args.port), config)
    actual_host, actual_port = server.server_address
    print(f"MiMo TTS web is running at http://{actual_host}:{actual_port}")
    print(f"Kill switch file: {config.kill_switch_file}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping MiMo TTS web.")
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mimo-tts-web",
        description="Run the local MiMo TTS web interface.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host.")
    parser.add_argument("--port", type=int, default=8765, help="Bind port.")
    parser.add_argument("--api-key", help="MiMo API key. Defaults to MIMO_API_KEY.")
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to .env file. Defaults to .env in the current directory.",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="MiMo API base URL.")
    parser.add_argument("--timeout", type=float, default=120.0, help="Request timeout.")
    parser.add_argument(
        "--access-token",
        default=None,
        help="Optional web access token. Defaults to MIMO_WEB_TOKEN.",
    )
    parser.add_argument(
        "--kill-switch-file",
        default=None,
        help="If this file exists, synthesis requests are rejected without restart.",
    )
    parser.add_argument(
        "--max-text-chars",
        type=int,
        default=None,
        help="Maximum text length per synthesis request.",
    )
    parser.add_argument(
        "--max-requests-per-minute",
        type=int,
        default=None,
        help="Maximum synthesis requests per IP per minute.",
    )
    parser.add_argument(
        "--max-requests-per-day",
        type=int,
        default=None,
        help="Maximum synthesis requests per IP per day.",
    )
    parser.add_argument(
        "--max-concurrent",
        type=int,
        default=None,
        help="Maximum concurrent synthesis requests.",
    )
    parser.add_argument(
        "--trust-proxy",
        action="store_true",
        help="Use X-Forwarded-For for rate-limit identity. Only enable behind a trusted reverse proxy.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print sanitized MiMo request and response details to stderr.",
    )
    return parser


def resolve_positive_int(
    cli_value: int | None,
    env_name: str,
    default: int,
) -> int:
    raw_value: int | str
    raw_value = cli_value if cli_value is not None else os.environ.get(env_name, str(default))
    try:
        value = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{env_name} must be a positive integer") from exc
    if value < 1:
        raise ValueError(f"{env_name} must be a positive integer")
    return value


def parse_request_form(content_type: str, body: bytes) -> ParsedForm:
    if content_type.startswith("multipart/form-data"):
        return parse_multipart_form(content_type, body)
    if content_type.startswith("application/x-www-form-urlencoded"):
        values = parse_qs(body.decode("utf-8"), keep_blank_values=True)
        return ParsedForm(
            fields={key: value[-1] if value else "" for key, value in values.items()},
            files={},
        )
    raise ValueError("Unsupported Content-Type")


def parse_multipart_form(content_type: str, body: bytes) -> ParsedForm:
    raw = (
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
        + body
    )
    message = BytesParser(policy=policy.default).parsebytes(raw)
    if not message.is_multipart():
        raise ValueError("Invalid multipart form")

    fields: dict[str, str] = {}
    files: dict[str, UploadedFile] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename:
            files[name] = UploadedFile(
                filename=Path(filename).name,
                content_type=part.get_content_type(),
                data=payload,
            )
        else:
            charset = part.get_content_charset() or "utf-8"
            fields[name] = payload.decode(charset, errors="replace")

    return ParsedForm(fields=fields, files=files)


def synthesize_from_form(config: WebConfig, form: ParsedForm) -> TTSAudioResult:
    mode = field(form, "mode", "synth")
    text = field(form, "text", "").strip()
    audio_format = field(form, "format", "wav")
    if not text:
        raise ValueError("Text is required")
    if len(text) > config.max_text_chars:
        raise ValueError(f"Text is too long; maximum is {config.max_text_chars} characters")
    if audio_format not in {"wav", "mp3"}:
        raise ValueError("Output format must be wav or mp3")

    client = MimoTTSClient(
        api_key=config.api_key,
        base_url=config.base_url,
        timeout=config.timeout,
        debug=config.debug,
    )

    if mode == "synth":
        return client.synthesize_with_builtin_voice(
            text=text,
            voice=field(form, "voice", "mimo_default"),
            style=field(form, "style", "").strip() or None,
            audio_format=audio_format,
        )
    if mode == "design":
        voice_prompt = field(form, "voice_prompt", "").strip()
        if not voice_prompt:
            raise ValueError("Voice prompt is required")
        return client.synthesize_with_voice_design(
            voice_prompt=voice_prompt,
            text=text,
            audio_format=audio_format,
            optimize_text_preview=False,
        )
    if mode == "clone":
        uploaded = form.files.get("sample")
        if uploaded is None:
            raise ValueError("Voice sample is required")
        return client.synthesize_with_voice_clone_data(
            text=text,
            sample_bytes=uploaded.data,
            sample_name=uploaded.filename,
            style=field(form, "style", "").strip() or None,
            audio_format=audio_format,
        )
    raise ValueError("Unknown synthesis mode")


def field(form: ParsedForm, name: str, default: str) -> str:
    value = form.fields.get(name)
    return default if value is None else value


def result_to_payload(result: TTSAudioResult) -> dict[str, Any]:
    audio = base64.b64encode(result.audio).decode("ascii")
    return {
        "audio": audio,
        "format": result.audio_format,
        "mime": audio_mime(result.audio_format),
        "model": result.model,
        "filename": f"mimo-tts.{extension_for_format(result.audio_format)}",
    }


def audio_mime(audio_format: str) -> str:
    if audio_format == "mp3":
        return "audio/mpeg"
    if audio_format == "wav":
        return "audio/wav"
    return "application/octet-stream"


def extension_for_format(audio_format: str) -> str:
    if audio_format in {"mp3", "wav"}:
        return audio_format
    return "bin"


def resolve_api_key(config: WebConfig) -> str | None:
    return config.api_key if config.api_key is not None else os.environ.get("MIMO_API_KEY")


def resolve_access_token(config: WebConfig) -> str | None:
    if config.access_token is not None:
        return config.access_token
    return os.environ.get("MIMO_WEB_TOKEN")


def is_kill_switch_active(config: WebConfig) -> bool:
    return config.kill_switch_file.exists()


def get_client_key(remote_addr: str, headers: Any, config: WebConfig) -> str:
    if not config.trust_proxy:
        return remote_addr
    forwarded_for = headers.get("X-Forwarded-For", "")
    first_hop = forwarded_for.split(",", 1)[0].strip()
    return first_hop or remote_addr


def log_event(message: str) -> None:
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp} mimo-tts-web: {message}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
