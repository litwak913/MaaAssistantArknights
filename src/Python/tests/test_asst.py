import ctypes
import pathlib
import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from asst.asst import Asst


class GetImageTest(unittest.TestCase):
    def setUp(self):
        self.payload = b"\x89PNG\x00\xff"
        self.result_size = len(self.payload)
        callback_type = ctypes.CFUNCTYPE(
            ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint64
        )
        self.callback = callback_type(self.get_image)
        library = SimpleNamespace(
            AsstCreate=lambda: 1,
            AsstDestroy=lambda handle: None,
            AsstGetImage=self.callback,
        )
        self.library_patch = patch.object(Asst, "_Asst__lib", library, create=True)
        self.library_patch.start()
        self.instance = Asst()

    def tearDown(self):
        del self.instance
        self.library_patch.stop()

    def get_image(self, handle, buffer, size):
        if size < len(self.payload):
            return ctypes.c_uint64(-1).value
        ctypes.memmove(buffer, self.payload, len(self.payload))
        return self.result_size

    def test_insufficient_buffer_returns_none(self):
        self.assertIsNone(self.instance.get_image(len(self.payload) - 1))

    def test_larger_buffer_returns_only_image_bytes(self):
        self.assertEqual(self.instance.get_image(len(self.payload) + 4), self.payload)

    def test_exact_buffer_returns_image_bytes(self):
        self.assertEqual(self.instance.get_image(len(self.payload)), self.payload)

    def test_empty_image_returns_none(self):
        self.result_size = 0
        self.assertIsNone(self.instance.get_image(len(self.payload)))


class ApiBindingTest(unittest.TestCase):
    def setUp(self):
        self.null_size = ctypes.c_uint64(-1).value
        self.library = SimpleNamespace(
            AsstCreate=lambda: 1,
            AsstDestroy=lambda handle: None,
            AsstGetNullSize=lambda: self.null_size,
        )
        self.library_patch = patch.object(Asst, "_Asst__lib", self.library, create=True)
        self.library_patch.start()
        self.instance = Asst()

    def tearDown(self):
        del self.instance
        self.library_patch.stop()

    def test_connected(self):
        self.library.AsstConnected = lambda handle: 1
        self.assertTrue(self.instance.connected())

    def test_back_to_home(self):
        self.library.AsstBackToHome = lambda handle: 0
        self.assertFalse(self.instance.back_to_home())

    def test_async_connect_returns_call_id(self):
        calls = []

        def async_connect(handle, adb_path, address, config, block):
            calls.append((handle, adb_path, address, config, block))
            return 42

        self.library.AsstAsyncConnect = async_connect
        self.assertEqual(self.instance.async_connect("adb.exe", "127.0.0.1:5555"), 42)
        self.assertEqual(calls, [(1, b"adb.exe", b"127.0.0.1:5555", b"General", True)])

    def test_async_click_and_screencap(self):
        calls = []

        def async_click(handle, x, y, block):
            calls.append(("click", x, y, block))
            return 3

        def async_screencap(handle, block):
            calls.append(("screencap", block))
            return 4

        self.library.AsstAsyncClick = async_click
        self.library.AsstAsyncScreencap = async_screencap
        self.assertEqual(self.instance.async_click(10, 20, block=False), 3)
        self.assertEqual(self.instance.async_screencap(block=False), 4)
        self.assertEqual(calls, [("click", 10, 20, False), ("screencap", False)])

    def test_attach_window(self):
        self.library.AsstAttachWindow = (
            lambda handle, hwnd, screencap, mouse, keyboard: 1
        )
        self.assertTrue(self.instance.attach_window(0x1234, 1, 2, 4))

    def test_async_attach_window(self):
        calls = []

        def async_attach_window(handle, hwnd, screencap, mouse, keyboard, block):
            calls.append((hwnd, screencap, mouse, keyboard, block))
            return 5

        self.library.AsstAsyncAttachWindow = async_attach_window
        self.assertEqual(self.instance.async_attach_window(0x1234, 1, 2, 4), 5)
        self.assertEqual(calls, [(0x1234, 1, 2, 4, True)])

    def test_attach_window_requires_windows_symbol(self):
        with self.assertRaises(RuntimeError):
            self.instance.attach_window(0x1234, 1, 2, 4)

    def test_get_image_bgr(self):
        payload = b"\x01\x02\x03"

        def get_image_bgr(handle, buffer, size):
            if size < len(payload):
                return self.null_size
            ctypes.memmove(buffer, payload, len(payload))
            return len(payload)

        self.library.AsstGetImageBgr = get_image_bgr
        self.assertEqual(self.instance.get_image_bgr(len(payload)), payload)
        self.assertIsNone(self.instance.get_image_bgr(len(payload) - 1))

    def test_get_uuid(self):
        uuid = "1234567890abcdef"

        def get_uuid(handle, buffer, size):
            ctypes.memmove(buffer, uuid.encode("utf-8"), len(uuid))
            return len(uuid)

        self.library.AsstGetUUID = get_uuid
        self.assertEqual(self.instance.get_uuid(), uuid)

    def test_get_uuid_retries_with_larger_buffer(self):
        uuid = b"x" * 300
        sizes = []

        def get_uuid(handle, buffer, size):
            sizes.append(size)
            if size < len(uuid):
                return self.null_size
            ctypes.memmove(buffer, uuid, len(uuid))
            return len(uuid)

        self.library.AsstGetUUID = get_uuid
        self.assertEqual(self.instance.get_uuid(), uuid.decode("utf-8"))
        self.assertEqual(sizes, [256, 512])

    def test_get_tasks_list(self):
        task_ids = [1, 2, 3]

        def get_tasks_list(handle, buffer, count):
            for index, task_id in enumerate(task_ids):
                buffer[index] = task_id
            return len(task_ids)

        self.library.AsstGetTasksList = get_tasks_list
        self.assertEqual(self.instance.get_tasks_list(), task_ids)

    def test_get_tasks_list_retries_with_larger_count(self):
        task_ids = list(range(100))
        counts = []

        def get_tasks_list(handle, buffer, count):
            counts.append(count)
            if count < len(task_ids):
                return self.null_size
            for index, task_id in enumerate(task_ids):
                buffer[index] = task_id
            return len(task_ids)

        self.library.AsstGetTasksList = get_tasks_list
        self.assertEqual(self.instance.get_tasks_list(), task_ids)
        self.assertEqual(counts, [64, 128])

    def test_get_null_size(self):
        self.assertEqual(Asst.get_null_size(), self.null_size)


HEADER_PATH = pathlib.Path(__file__).resolve().parents[3] / "include" / "AsstCaller.h"
ASST_FUNCTION_PATTERN = re.compile(r"\b(Asst[A-Za-z0-9_]+)\s*\(")


class _RecordingLibrary:
    """Records which Asst* symbols have ctypes signatures registered."""

    def __init__(self):
        self.registered = set()

    def __getattr__(self, name):
        if name.startswith("Asst"):
            self.registered.add(name)
            return SimpleNamespace()
        raise AttributeError(name)


@unittest.skipUnless(HEADER_PATH.exists(), "include/AsstCaller.h is not available")
class HeaderSyncTest(unittest.TestCase):
    def test_all_header_functions_have_ctypes_signatures(self):
        header_functions = set(
            ASST_FUNCTION_PATTERN.findall(HEADER_PATH.read_text(encoding="utf-8"))
        )
        library = _RecordingLibrary()
        with (
            patch.object(Asst, "_Asst__lib", library, create=True),
            patch("asst.asst.platform.system", return_value="Windows"),
        ):
            Asst._Asst__set_lib_properties()
        self.assertEqual(sorted(header_functions), sorted(library.registered))


if __name__ == "__main__":
    unittest.main()
