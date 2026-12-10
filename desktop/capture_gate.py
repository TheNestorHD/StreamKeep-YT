"""Atomic coordination of polling, recording and future update shutdown."""
import threading


class CaptureGate:
    def __init__(self, channels, stop_event):
        self._lock = threading.Lock()
        self._status = {channel: "unknown" for channel in channels}
        self._active = set()
        self._stop = stop_event
        self._quiesced = False

    def begin_probe(self, channel):
        with self._lock:
            if self._quiesced or self._stop.is_set():
                return False
            self._status[channel] = "checking"
            return True

    def end_probe(self, channel, state):
        with self._lock:
            self._status[channel] = state if state in ("live", "offline") else "unknown"

    def begin_capture(self, channel):
        with self._lock:
            if self._quiesced or self._stop.is_set() or channel in self._active:
                return False
            self._status[channel] = "live"
            self._active.add(channel)
            return True

    def end_capture(self, channel):
        with self._lock:
            self._active.discard(channel)
            # Remain live until an actual probe confirms the broadcast ended.
            self._status[channel] = "live"

    def ready(self):
        with self._lock:
            return self._ready()

    def _ready(self):
        return not self._quiesced and not self._stop.is_set() and not self._active and all(
            state == "offline" for state in self._status.values())

    def try_quiesce(self):
        """Reserve a shutdown only when every channel is confirmed offline.
        Callers MUST wait for monitor threads to exit before launching an installer.
        """
        with self._lock:
            if not self._ready():
                return False
            self._quiesced = True
            self._stop.set()
            return True
