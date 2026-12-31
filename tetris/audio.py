"""Procedural synthwave sound engine (zero external audio assets required)."""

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
    """Synthesize a mono 16-bit PCM sound from (frequency_hz, duration_s) segments."""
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
            sample = max(-32767, min(32767, int(val * env * volume * 32767)))
            samples.append(sample)
            idx += 1

    try:
        return pygame.mixer.Sound(buffer=samples.tobytes())
    except pygame.error:
        return None


def _synth_music_loop() -> pygame.mixer.Sound | None:
    """Generate a looping synthwave/chiptune track (Am - F - C - G) in memory."""
    bpm = 132.0
    beat_s = 60.0 / bpm
    step_s = beat_s / 2.0  # eighth notes
    steps = 32
    total_samples = int(steps * step_s * SAMPLE_RATE)

    # Note frequencies (Hz)
    note = {
        "A2": 110.00,
        "F2": 87.31,
        "C3": 130.81,
        "G2": 98.00,
        "A3": 220.00,
        "B3": 246.94,
        "C4": 261.63,
        "D4": 293.66,
        "E4": 329.63,
        "F4": 349.23,
        "G4": 392.00,
        "A4": 440.00,
        "B4": 493.88,
        "C5": 523.25,
        "D5": 587.33,
        "E5": 659.25,
        "R": 0.0,
    }

    # 32 eighth-note steps (4 bars of 4/4)
    bass_seq = (
        ["A2", "R", "A2", "R", "A2", "R", "A2", "R"]
        + ["F2", "R", "F2", "R", "F2", "R", "F2", "R"]
        + ["C3", "R", "C3", "R", "C3", "R", "C3", "R"]
        + ["G2", "R", "G2", "R", "G2", "R", "G2", "R"]
    )
    arp_seq = (
        ["A3", "C4", "E4", "A4", "E4", "C4", "A3", "E4"]
        + ["F4", "A4", "C5", "A4", "F4", "C4", "A3", "C4"]
        + ["C4", "E4", "G4", "C5", "G4", "E4", "C4", "G4"]
        + ["G3" if "G3" in note else "G2", "B3", "D4", "G4", "D4", "B3", "G4", "D4"]
    )
    lead_seq = [
        "E5", "R", "B4", "C5", "D5", "R", "C5", "B4",
        "A4", "R", "A4", "C5", "E5", "R", "D5", "C5",
        "B4", "R", "C5", "D5", "E5", "R", "C5", "R",
        "A4", "R", "A4", "R", "G4", "R", "B4", "R",
    ]

    samples = array.array("h")
    phase_bass = 0.0
    phase_arp = 0.0
    phase_lead = 0.0
    step_samples = max(1, int(step_s * SAMPLE_RATE))

    for i in range(total_samples):
        step_idx = min(steps - 1, i // step_samples)
        local_t = (i % step_samples) / step_samples

        bf = note.get(bass_seq[step_idx], 0.0)
        af = note.get(arp_seq[step_idx], 0.0)
        lf = note.get(lead_seq[step_idx], 0.0)

        val = 0.0
        if bf > 0:
            env_b = math.exp(-3.2 * local_t)
            val += 0.34 * env_b * (2.0 / math.pi) * math.asin(math.sin(phase_bass))
            phase_bass += 2.0 * math.pi * bf / SAMPLE_RATE

        if af > 0:
            env_a = math.exp(-4.5 * local_t)
            val += 0.16 * env_a * math.sin(phase_arp)
            phase_arp += 2.0 * math.pi * af / SAMPLE_RATE

        if lf > 0:
            env_l = math.exp(-2.6 * local_t) * min(1.0, local_t * 25.0)
            sq = 1.0 if math.sin(phase_lead) >= 0 else -1.0
            tri = (2.0 / math.pi) * math.asin(math.sin(phase_lead))
            val += 0.22 * env_l * (0.45 * sq + 0.55 * tri)
            phase_lead += 2.0 * math.pi * lf / SAMPLE_RATE

        sample = max(-32767, min(32767, int(val * 0.45 * 32767)))
        samples.append(sample)

    try:
        return pygame.mixer.Sound(buffer=samples.tobytes())
    except pygame.error:
        return None


class SoundManager:
    """Manages synthesized sound effects and looping background music."""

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
            self._build_sounds()
            self._music = _synth_music_loop()
            if self.music_enabled:
                self.start_music()
        except pygame.error:
            self.available = False

    def _build_sounds(self) -> None:
        self._sounds = {
            "move": _synth_tone([(320, 0.03)], "triangle", 0.14, 6.0),
            "rotate": _synth_tone([(480, 0.025), (620, 0.03)], "sine", 0.18, 5.0),
            "hold": _synth_tone([(360, 0.035), (270, 0.045)], "triangle", 0.18, 4.0),
            "soft_drop": _synth_tone([(180, 0.025)], "sine", 0.10, 7.0),
            "hard_drop": _synth_tone([(140, 0.03), (78, 0.08)], "square", 0.22, 5.0),
            "clear_1": _synth_tone([(523, 0.06), (659, 0.08)], "square", 0.16, 3.0),
            "clear_2": _synth_tone([(523, 0.05), (659, 0.05), (784, 0.10)], "square", 0.17, 2.8),
            "clear_3": _synth_tone([(523, 0.05), (659, 0.05), (784, 0.05), (988, 0.12)], "square", 0.18, 2.5),
            "tetris": _synth_tone(
                [(523, 0.06), (659, 0.06), (784, 0.06), (1046, 0.14), (784, 0.06), (1046, 0.18)],
                "square",
                0.20,
                2.0,
            ),
            "tspin": _synth_tone([(660, 0.05), (880, 0.05), (1320, 0.14)], "triangle", 0.24, 2.4),
            "level_up": _synth_tone([(440, 0.06), (554, 0.06), (659, 0.06), (880, 0.18)], "triangle", 0.22, 2.0),
            "chrono_on": _synth_tone([(880, 0.05), (660, 0.06), (440, 0.08), (220, 0.14)], "sine", 0.25, 1.8),
            "chrono_off": _synth_tone([(260, 0.05), (520, 0.06), (780, 0.08)], "sine", 0.18, 2.5),
            "menu_move": _synth_tone([(420, 0.025)], "sine", 0.12, 6.0),
            "menu_select": _synth_tone([(540, 0.04), (810, 0.07)], "triangle", 0.18, 4.0),
            "game_over": _synth_tone([(330, 0.12), (277, 0.12), (220, 0.14), (165, 0.28)], "saw", 0.18, 1.8),
        }

    def start_music(self) -> None:
        if not self.available or self._music is None or self._music_channel is None:
            return
        self._music_channel.set_volume(self.music_volume)
        self._music_channel.play(self._music, loops=-1)

    def stop_music(self) -> None:
        if self._music_channel is not None:
            self._music_channel.stop()

    def set_music_enabled(self, enabled: bool) -> None:
        self.music_enabled = enabled
        if enabled:
            self.start_music()
        else:
            self.stop_music()

    def set_music_volume(self, percent: int) -> None:
        self.music_volume = max(0, min(100, int(percent))) / 100.0
        if self._music_channel is not None:
            self._music_channel.set_volume(self.music_volume)

    def set_sfx_volume(self, percent: int) -> None:
        self.sfx_volume = max(0, min(100, int(percent))) / 100.0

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

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
