"""Procedural synth audio and looping soundtrack for Neon Snake: Overdrive."""

from __future__ import annotations

import array
import math

import pygame

SAMPLE_RATE = 44100


def _synth_tone(
    freqs: list[tuple[float, float]],
    waveform: str = "square",
    volume: float = 0.22,
    decay: float = 3.5,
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


def _synth_music_loop() -> pygame.mixer.Sound | None:
    """Driving D-minor synth-grid loop synthesized in memory."""
    bpm = 136.0
    step_s = (60.0 / bpm) / 2.0
    steps = 32
    total_samples = int(steps * step_s * SAMPLE_RATE)
    step_samples = max(1, int(step_s * SAMPLE_RATE))

    notes = {
        "D2": 73.42, "Bb1": 58.27, "F2": 87.31, "C2": 65.41,
        "D3": 146.83, "F3": 174.61, "A3": 220.00, "Bb3": 233.08,
        "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23,
        "G4": 392.00, "A4": 440.00, "R": 0.0,
    }
    bass = (
        ["D2", "R", "D2", "D2"] * 2
        + ["Bb1", "R", "Bb1", "Bb1"] * 2
        + ["F2", "R", "F2", "F2"] * 2
        + ["C2", "R", "C2", "C2"] * 2
    )
    arp = (
        ["D3", "F3", "A3", "D4", "A3", "F3", "D3", "A3"]
        + ["Bb3", "D4", "F4", "D4", "Bb3", "F3", "D3", "F3"]
        + ["F3", "A3", "C4", "F4", "C4", "A3", "F3", "C4"]
        + ["C4", "E4", "G4", "E4", "C4", "G4", "E4", "C4"]
    )

    samples = array.array("h")
    pb = pa = 0.0
    for i in range(total_samples):
        s_idx = min(steps - 1, i // step_samples)
        lt = (i % step_samples) / step_samples
        bf = notes.get(bass[s_idx], 0.0)
        af = notes.get(arp[s_idx], 0.0)
        val = 0.0
        if bf > 0:
            env = math.exp(-3.6 * lt)
            val += 0.36 * env * (2.0 / math.pi) * math.asin(math.sin(pb))
            pb += 2.0 * math.pi * bf / SAMPLE_RATE
        if af > 0:
            env = math.exp(-4.2 * lt)
            val += 0.14 * env * math.sin(pa)
            pa += 2.0 * math.pi * af / SAMPLE_RATE
        samples.append(max(-32767, min(32767, int(val * 0.44 * 32767))))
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
        music_volume: int = 60,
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
                "eat": _synth_tone([(580, 0.03), (880, 0.05)], "triangle", 0.20, 4.0),
                "bonus": _synth_tone([(660, 0.04), (880, 0.04), (1320, 0.10)], "square", 0.18, 2.5),
                "phase": _synth_tone([(260, 0.04), (520, 0.05), (960, 0.08)], "saw", 0.18, 2.4),
                "clear": _synth_tone([(523, 0.06), (659, 0.06), (784, 0.06), (1046, 0.18)], "triangle", 0.22, 2.0),
                "crash": _synth_tone([(220, 0.08), (150, 0.10), (80, 0.20)], "saw", 0.22, 2.0),
                "menu_move": _synth_tone([(440, 0.025)], "sine", 0.12, 6.0),
                "menu_select": _synth_tone([(560, 0.035), (840, 0.065)], "triangle", 0.18, 4.0),
            }
            self._music = _synth_music_loop()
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
