from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .client import DEFAULT_BASE_URL, MimoTTSClient, MimoTTSError, save_audio_file
from .env import load_dotenv
from .voices import BUILTIN_VOICES


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "voices":
            print_builtin_voices()
            return 0

        load_env_file(args.env_file)

        if args.command == "synth":
            text = read_required_text(
                args.text,
                args.text_file,
                parser,
                "text",
                "--text",
                "--text-file",
            )
            request = {
                "kind": "synth",
                "text": text,
                "voice": args.voice,
                "style": args.style,
            }
        elif args.command == "design":
            voice_prompt = read_required_text(
                args.voice_prompt,
                args.voice_prompt_file,
                parser,
                "voice prompt",
                "--voice-prompt",
                "--voice-prompt-file",
            )
            text = read_optional_text(args.text, args.text_file, "--text", "--text-file")
            if not text and not args.optimize_text_preview:
                parser.error(
                    "design requires --text/--text-file unless "
                    "--optimize-text-preview is set"
                )
            request = {
                "kind": "design",
                "voice_prompt": voice_prompt,
                "text": text,
                "optimize_text_preview": args.optimize_text_preview,
            }
        elif args.command == "clone":
            text = read_required_text(
                args.text,
                args.text_file,
                parser,
                "text",
                "--text",
                "--text-file",
            )
            request = {
                "kind": "clone",
                "text": text,
                "sample": args.sample,
                "style": args.style,
            }
        else:
            parser.error("unknown command")

        client = MimoTTSClient(
            api_key=args.api_key,
            base_url=args.base_url,
            timeout=args.timeout,
            debug=getattr(args, "debug", None),
        )

        if request["kind"] == "synth":
            result = client.synthesize_with_builtin_voice(
                text=request["text"],
                voice=request["voice"],
                style=request["style"],
                audio_format=args.format,
            )
        elif request["kind"] == "design":
            result = client.synthesize_with_voice_design(
                voice_prompt=request["voice_prompt"],
                text=request["text"],
                audio_format=args.format,
                optimize_text_preview=request["optimize_text_preview"],
            )
        elif request["kind"] == "clone":
            result = client.synthesize_with_voice_clone(
                text=request["text"],
                sample_path=request["sample"],
                style=request["style"],
                audio_format=args.format,
            )
        else:
            parser.error("unknown command")

        output_path = save_audio_file(result, args.out)
    except MimoTTSError as exc:
        print(f"mimo-tts: {exc}", file=sys.stderr)
        return 1

    print(f"Saved {result.audio_format} audio to {output_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mimo-tts",
        description="Xiaomi MiMo V2.5 TTS command-line tool.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Print sanitized MiMo request and response details to stderr.",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--api-key", help="MiMo API key. Defaults to MIMO_API_KEY.")
    common.add_argument(
        "--env-file",
        default=".env",
        help="Path to .env file. Defaults to .env in the current directory.",
    )
    common.add_argument("--base-url", default=DEFAULT_BASE_URL, help="MiMo API base URL.")
    common.add_argument("--timeout", type=float, default=120.0, help="Request timeout.")
    common.add_argument(
        "--debug",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Print sanitized MiMo request and response details to stderr.",
    )
    common.add_argument(
        "--format",
        default="wav",
        choices=["wav", "mp3", "pcm16"],
        help="Output audio format requested from MiMo.",
    )
    common.add_argument("--out", required=True, help="Output audio file path.")

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser(
        "voices",
        help="List built-in voices supported by mimo-v2.5-tts.",
    )

    synth = subparsers.add_parser(
        "synth",
        parents=[common],
        help="Synthesize speech with a built-in voice.",
    )
    add_text_args(synth)
    synth.add_argument("--voice", default="mimo_default", help="Built-in voice ID.")
    synth.add_argument("--style", help="Natural-language style instruction.")

    design = subparsers.add_parser(
        "design",
        parents=[common],
        help="Design a voice from a text prompt and synthesize speech.",
    )
    add_text_args(design)
    design.add_argument("--voice-prompt", help="Voice design description.")
    design.add_argument("--voice-prompt-file", help="File containing voice prompt text.")
    design.add_argument(
        "--optimize-text-preview",
        action="store_true",
        help="Let MiMo optimize or generate preview text.",
    )

    clone = subparsers.add_parser(
        "clone",
        parents=[common],
        help="Clone a voice from an mp3/wav sample and synthesize speech.",
    )
    add_text_args(clone)
    clone.add_argument("--sample", required=True, help="Authorized mp3/wav voice sample.")
    clone.add_argument("--style", help="Natural-language style instruction.")

    return parser


def add_text_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--text", help="Text to synthesize.")
    parser.add_argument("--text-file", help="File containing text to synthesize.")


def read_optional_text(
    text: str | None,
    text_file: str | None,
    text_option: str,
    text_file_option: str,
) -> str | None:
    if text and text_file:
        raise MimoTTSError(
            f"Use either {text_option} or {text_file_option}, not both."
        )
    if text_file:
        return read_text_file(text_file).strip()
    if text:
        return text
    return None


def read_required_text(
    text: str | None,
    text_file: str | None,
    parser: argparse.ArgumentParser,
    label: str,
    text_option: str,
    text_file_option: str,
) -> str:
    value = read_optional_text(text, text_file, text_option, text_file_option)
    if not value:
        parser.error(f"{label} is required; pass {text_option} or {text_file_option}")
    return value


def read_text_file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise MimoTTSError(f"Could not read text file: {path}") from exc


def load_env_file(path: str) -> None:
    try:
        load_dotenv(path)
    except OSError as exc:
        raise MimoTTSError(f"Could not load env file {path}: {exc}") from exc


def print_builtin_voices() -> None:
    rows = [("Voice ID", "Language", "Gender")]
    rows.extend((voice.voice_id, voice.language, voice.gender) for voice in BUILTIN_VOICES)
    widths = [max(len(row[index]) for row in rows) for index in range(3)]
    for index, row in enumerate(rows):
        print("  ".join(value.ljust(widths[col]) for col, value in enumerate(row)))
        if index == 0:
            print("  ".join("-" * width for width in widths))
