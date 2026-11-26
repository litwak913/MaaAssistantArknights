from enum import Enum, IntEnum, IntFlag, auto, unique
from typing import Any, Dict, List, Type, Union

JSON = Union[Dict[str, Any], List[Any], int, str, float, bool, Type[None]]


class InstanceOptionType(IntEnum):
    invalid = 0
    touch_type = 2
    deployment_with_pause = 3
    adblite_enabled = 4
    kill_on_adb_exit = 5
    client_type = 6


class StaticOptionType(IntEnum):
    invalid = 0
    cpu_ocr = 1
    gpu_ocr = 2


class Win32ScreencapMethod(IntFlag):
    """
    Win32 截图方式，参见 include/AsstCaller.h
    """

    none_ = 0
    gdi = 1
    frame_pool = 1 << 1
    dxgi_desktop_dup = 1 << 2
    dxgi_desktop_dup_window = 1 << 3
    print_window = 1 << 4
    screen_dc = 1 << 5


class Win32InputMethod(IntFlag):
    """
    Win32 输入方式，参见 include/AsstCaller.h
    """

    none_ = 0
    seize = 1
    send_message = 1 << 1
    post_message = 1 << 2
    legacy_event = 1 << 3
    post_thread_message = 1 << 4
    send_message_with_cursor_pos = 1 << 5
    post_message_with_cursor_pos = 1 << 6
    send_message_with_window_pos = 1 << 7
    post_message_with_window_pos = 1 << 8
    interception = 1 << 9
    anchored_touch = 1 << 10


@unique
class Message(Enum):
    """
    回调消息

    请参考 docs/zh-cn/protocol/callback-schema.md
    """

    InternalError = 0

    InitFailed = auto()

    ConnectionInfo = auto()

    AllTasksCompleted = auto()

    AsyncCallInfo = auto()

    Destroyed = auto()

    TaskChainError = 10000

    TaskChainStart = auto()

    TaskChainCompleted = auto()

    TaskChainExtraInfo = auto()

    TaskChainStopped = auto()

    SubTaskError = 20000

    SubTaskStart = auto()

    SubTaskCompleted = auto()

    SubTaskExtraInfo = auto()

    SubTaskStopped = auto()

    ReportRequest = 30000


@unique
class Version(Enum):
    """
    目标版本
    """

    Nightly = auto()

    Beta = auto()

    Stable = auto()
