from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class RecognizeRequest(_message.Message):
    __slots__ = ("audio_chunk",)
    AUDIO_CHUNK_FIELD_NUMBER: _ClassVar[int]
    audio_chunk: bytes
    def __init__(self, audio_chunk: _Optional[bytes] = ...) -> None: ...

class RecognizeResponse(_message.Message):
    __slots__ = ("transcript", "is_final")
    TRANSCRIPT_FIELD_NUMBER: _ClassVar[int]
    IS_FINAL_FIELD_NUMBER: _ClassVar[int]
    transcript: str
    is_final: bool
    def __init__(self, transcript: _Optional[str] = ..., is_final: bool = ...) -> None: ...

class SynthesizeRequest(_message.Message):
    __slots__ = ("text", "voice_id", "speed", "language")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    VOICE_ID_FIELD_NUMBER: _ClassVar[int]
    SPEED_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_FIELD_NUMBER: _ClassVar[int]
    text: str
    voice_id: str
    speed: float
    language: str
    def __init__(self, text: _Optional[str] = ..., voice_id: _Optional[str] = ..., speed: _Optional[float] = ..., language: _Optional[str] = ...) -> None: ...

class SynthesizeResponse(_message.Message):
    __slots__ = ("audio_content",)
    AUDIO_CONTENT_FIELD_NUMBER: _ClassVar[int]
    audio_content: bytes
    def __init__(self, audio_content: _Optional[bytes] = ...) -> None: ...

class AudioChunk(_message.Message):
    __slots__ = ("audio_chunk",)
    AUDIO_CHUNK_FIELD_NUMBER: _ClassVar[int]
    audio_chunk: bytes
    def __init__(self, audio_chunk: _Optional[bytes] = ...) -> None: ...

class CloneVoiceRequest(_message.Message):
    __slots__ = ("user_id", "audio_samples")
    USER_ID_FIELD_NUMBER: _ClassVar[int]
    AUDIO_SAMPLES_FIELD_NUMBER: _ClassVar[int]
    user_id: str
    audio_samples: _containers.RepeatedScalarFieldContainer[bytes]
    def __init__(self, user_id: _Optional[str] = ..., audio_samples: _Optional[_Iterable[bytes]] = ...) -> None: ...

class CloneVoiceResponse(_message.Message):
    __slots__ = ("voice_id", "success", "message")
    VOICE_ID_FIELD_NUMBER: _ClassVar[int]
    SUCCESS_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    voice_id: str
    success: bool
    message: str
    def __init__(self, voice_id: _Optional[str] = ..., success: bool = ..., message: _Optional[str] = ...) -> None: ...

class ModifyVoiceRequest(_message.Message):
    __slots__ = ("base_voice_id", "modifications", "new_voice_id_request")
    class ModificationsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: float
        def __init__(self, key: _Optional[str] = ..., value: _Optional[float] = ...) -> None: ...
    BASE_VOICE_ID_FIELD_NUMBER: _ClassVar[int]
    MODIFICATIONS_FIELD_NUMBER: _ClassVar[int]
    NEW_VOICE_ID_REQUEST_FIELD_NUMBER: _ClassVar[int]
    base_voice_id: str
    modifications: _containers.ScalarMap[str, float]
    new_voice_id_request: str
    def __init__(self, base_voice_id: _Optional[str] = ..., modifications: _Optional[_Mapping[str, float]] = ..., new_voice_id_request: _Optional[str] = ...) -> None: ...

class ModifyVoiceResponse(_message.Message):
    __slots__ = ("new_voice_id", "success", "message")
    NEW_VOICE_ID_FIELD_NUMBER: _ClassVar[int]
    SUCCESS_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    new_voice_id: str
    success: bool
    message: str
    def __init__(self, new_voice_id: _Optional[str] = ..., success: bool = ..., message: _Optional[str] = ...) -> None: ...
