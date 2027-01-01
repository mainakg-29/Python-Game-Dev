"""Procedural retro-industrial audio for Astro-Drift."""

from __future__ import annotations

import array
import math

import pygame

SAMPLE_RATE = 44100


def _synth_tone(
    freqs: list[tuple[float, float]],
    waveform: str = "triangle",
    volume: float = 0.20,
    decay: float = 4.0,
) -> pygame.mixer.Sound | None:
    samples = array.array("h")
    phase = 0.0
    total_len = sum(int(d * SAMPLE_RATE) for _, d in freqs)
    if total_len <= 0:
        return None
    idx = 0
    for freq, dur in freqs:
        n = int(dur * SAMPLE_RATE)
        for _ in range(n):
            t = idx / total_len
            env = math.exp(-decay * t) * min(1.0, idx / 40.0)
            if freq <= 0:
                val = 0.0
            elif waveform == "square":
                val = 1.0 if math.sin(phase) >= 0 else -1.0
            elif waveform == "triangle":
                val = (2.0 / math.pi) * math.asin(math.sin(phase))
            elif waveform == "saw":
                val = 2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0
            else:
                val = math.sin(phase)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            samples.append(max(-32767, min(32767, int(val * env * volume * 32767))))
            idx += 1
    try:
        return pygame.mixer.Sound(buffer=samples.tobytes())
    except pygame.error:
        return None


def _synth_ambient_loop() -> pygame.mixer.Sound | None:
    """Deep-space industrial bass pulse loop synthesized in memory."""
    dur_s = 8.0
    total_samples = int(dur_s * SAMPLE_RATE)
    samples = array.array("h")
    p1 = p2 = 0.0
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.5 * t)
        f1 = 55.0 if t < 4.0 else 48.99  # A1 -> G1
        f2 = 110.0 if t < 4.0 else 98.00
        val = (0.34 * math.sin(p1) + 0.14 * pulse * math.sin(p2)) * 0.45
        p1 += 2.0 * math.pi * f1 / SAMPLE_RATE
        p2 += 2.0 * math.pi * f2 / SAMPLE_RATE
        samples.append(max(-32767, min(32767, int(val * 32767))))
    try:
        return pygame.mixer.Sound(buffer=samples.tobytes())
    except pygame.error:
        return None


class SoundManager:
    def __init__(
        self,
        enabled: bool = True,
        music_enabled: bool = True,
        sfx_volume: int = 80,
        music_volume: int = 55,
    ) -> None:
        self.enabled = enabled
        self.music_enabled = music_enabled
        self.sfx_volume = max(0, min(100, int(sfx_volume))) / 100.0
        self.music_volume = max(0, min(100, int(music_volume))) / 100.0
        self.available = False
        self._sounds: dict[str, pygame.mixer.Sound | None] = {}
        self._music: pygame.mixer.Sound | None = None
        self._music_channel: pygame.mixer.Channel | None = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            self._music_channel = pygame.mixer.Channel(0)
            self.available = True
            self._sounds = {
                "nav": _synth_tone([(320, 0.025)], "triangle", 0.14, 7.0),
                "select": _synth_tone([(420, 0.03), (620, 0.05)], "square", 0.14, 4.5),
                "locked": _synth_tone([(180, 0.05), (140, 0.07)], "saw", 0.16, 4.0),
                "buy": _synth_tone([(520, 0.04), (780, 0.05), (1040, 0.09)], "triangle", 0.20, 2.8),
                "fire": _synth_tone([(640, 0.025), (380, 0.035)], "square", 0.12, 6.0),
                "dash": _synth_tone([(220, 0.04), (560, 0.06)], "sine", 0.18, 3.8),
                "explode": _synth_tone([(130, 0.06), (72, 0.12)], "saw", 0.22, 3.2),
                "shield": _synth_tone([(480, 0.04), (720, 0.05)], "triangle", 0.16, 4.5),
                "hit": _synth_tone([(160, 0.06), (92, 0.10)], "square", 0.22, 3.5),
                "scrap": _synth_tone([(760, 0.03), (1080, 0.045)], "triangle", 0.14, 5.0),
            }
            self._music = _synth_ambient_loop()
            if self.music_enabled:
                self.start_music()
        except pygame.error:
            self.available = False

    def start_music(self) -> None:
        if self.available and self._music is not None and self._music_channel is not None:
            self._music_channel.set_volume(self.music_volume)
            self._music_channel.play(self._music, loops=-1)

    def stop_music(self) -> None:
        if self._music_channel is not None:
            self._music_channel.stop()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def set_music_enabled(self, enabled: bool) -> None:
        self.music_enabled = enabled
        if enabled:
            self.start_music()
        else:
            self.stop_music()

    def set_sfx_volume(self, percent: int) -> None:
        self.sfx_volume = max(0, min(100, int(percent))) / 100.0

    def set_music_volume(self, percent: int) -> None:
        self.music_volume = max(0, min(100, int(percent))) / 100.0
        if self._music_channel is not None:
            self._music_channel.set_volume(self.music_volume)

    def play(self, name: str) -> None:
        if not self.enabled or not self.available or self.sfx_volume <= 0:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            snd.set_volume(self.sfx_volume)
            ch = pygame.mixer.find_channel(True)
            if ch is not None and ch is not self._music_channel:
                ch.play(snd)
            else:
                snd.play()
