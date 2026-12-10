from dataclasses import dataclass
from enum import StrEnum


class Weather(StrEnum):
    CLEAR = 'clear'
    FOG = 'fog'
    SNOW = 'snow'
    RAIN = 'rain'
    HAZE = 'haze'


@dataclass(frozen=True)
class Event:
    line: str
    epoch: str
    camera: str
    frame: int
    weather: Weather
    detected: bool
    actual: bool | None

    @property
    def identity(self):
        return self.line, self.epoch, self.camera, self.frame

    def row(self):
        return {
            'line': self.line,
            'epoch': self.epoch,
            'camera': self.camera,
            'frame': self.frame,
            'weather': self.weather.value,
            'detected': self.detected,
            'actual': self.actual,
        }


@dataclass(frozen=True)
class Recording:
    captures: tuple[Event, ...]
    copies: int

    @property
    def windows(self):
        return tuple(sorted({(item.line, item.epoch) for item in self.captures}))

    def for_window(self, line, epoch):
        return (item for item in self.captures if (item.line, item.epoch) == (line, epoch))

    def available(self):
        return [
            {'line': line, 'epoch': epoch}
            for line, epoch in self.windows
        ]