from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BuiltinVoice:
    name: str
    voice_id: str
    language: str
    gender: str


BUILTIN_VOICES = [
    BuiltinVoice("MiMo-default", "mimo_default", "cluster default", "varies"),
    BuiltinVoice("冰糖", "冰糖", "Chinese", "Female"),
    BuiltinVoice("茉莉", "茉莉", "Chinese", "Female"),
    BuiltinVoice("苏打", "苏打", "Chinese", "Male"),
    BuiltinVoice("白桃", "白桃", "Chinese", "Male"),
    BuiltinVoice("Mia", "Mia", "English", "Female"),
    BuiltinVoice("Chloe", "Chloe", "English", "Female"),
    BuiltinVoice("Milo", "Milo", "English", "Male"),
    BuiltinVoice("Dean", "Dean", "English", "Male"),
]
