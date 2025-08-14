from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class VisemeRequest(_message.Message):
    __slots__ = ("text", "language")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_FIELD_NUMBER: _ClassVar[int]
    text: str
    language: str
    def __init__(self, text: _Optional[str] = ..., language: _Optional[str] = ...) -> None: ...

class TimedViseme(_message.Message):
    __slots__ = ("group", "start_time_s", "duration_s")
    GROUP_FIELD_NUMBER: _ClassVar[int]
    START_TIME_S_FIELD_NUMBER: _ClassVar[int]
    DURATION_S_FIELD_NUMBER: _ClassVar[int]
    group: str
    start_time_s: float
    duration_s: float
    def __init__(self, group: _Optional[str] = ..., start_time_s: _Optional[float] = ..., duration_s: _Optional[float] = ...) -> None: ...

class AudioChunk(_message.Message):
    __slots__ = ("audio_chunk",)
    AUDIO_CHUNK_FIELD_NUMBER: _ClassVar[int]
    audio_chunk: bytes
    def __init__(self, audio_chunk: _Optional[bytes] = ...) -> None: ...

class BlendshapeValues(_message.Message):
    __slots__ = ("timestamp_s", "weights")
    class WeightsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: float
        def __init__(self, key: _Optional[str] = ..., value: _Optional[float] = ...) -> None: ...
    TIMESTAMP_S_FIELD_NUMBER: _ClassVar[int]
    WEIGHTS_FIELD_NUMBER: _ClassVar[int]
    timestamp_s: float
    weights: _containers.ScalarMap[str, float]
    def __init__(self, timestamp_s: _Optional[float] = ..., weights: _Optional[_Mapping[str, float]] = ...) -> None: ...

class ExpressionBatch(_message.Message):
    __slots__ = ("expressions",)
    EXPRESSIONS_FIELD_NUMBER: _ClassVar[int]
    expressions: _containers.RepeatedCompositeFieldContainer[BlendshapeValues]
    def __init__(self, expressions: _Optional[_Iterable[_Union[BlendshapeValues, _Mapping]]] = ...) -> None: ...

class AudioClipRequest(_message.Message):
    __slots__ = ("request_id", "audio_bytes", "language", "text")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    AUDIO_BYTES_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    audio_bytes: bytes
    language: str
    text: str
    def __init__(self, request_id: _Optional[str] = ..., audio_bytes: _Optional[bytes] = ..., language: _Optional[str] = ..., text: _Optional[str] = ...) -> None: ...
