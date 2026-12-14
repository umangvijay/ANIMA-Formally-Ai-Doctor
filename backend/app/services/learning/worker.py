"""Interruptible lifecycle for the three background workers."""
import threading


class BackgroundWorker(threading.Thread):
    daemon = True

    def __init__(self):
        super().__init__(name=self.__class__.__name__)
        self.stopping = threading.Event()

    def stop(self):
        self.stopping.set()
