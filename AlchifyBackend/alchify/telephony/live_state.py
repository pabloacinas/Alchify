"""Estados explícitos del turno de audio de una llamada Live."""

from enum import StrEnum


class AudioTurnState(StrEnum):
    PROCESSING = "PROCESSING"
    PLAYING = "PLAYING"
    LISTENING = "LISTENING"
