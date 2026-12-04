import threading

from media_remote.controllers.dummy import DummyController
from media_remote.service import RemoteService


class ThreadRecordingController(DummyController):
    def __init__(self) -> None:
        super().__init__()
        self.threads: dict[str, int] = {}

    def thread_init(self) -> None:
        self.threads["init"] = threading.get_ident()

    def get_volume(self):
        self.threads["use"] = threading.get_ident()
        return super().get_volume()

    def thread_close(self) -> None:
        self.threads["close"] = threading.get_ident()


def test_close_releases_controller_resources_on_its_worker_thread():
    controller = ThreadRecordingController()
    service = RemoteService(controller)
    service._executor.submit(controller.get_volume).result(5)
    service.close()
    t = controller.threads
    assert t["init"] == t["use"] == t["close"] != threading.get_ident()


def test_close_is_idempotent():
    service = RemoteService(DummyController())
    service.close()
    service.close()
