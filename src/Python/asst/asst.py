import ctypes
import ctypes.util
import json
import os
import pathlib
import platform
from typing import Optional, Union

from .utils import JSON, InstanceOptionType, StaticOptionType


class Asst:
    CallBackType = ctypes.CFUNCTYPE(
        None, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p
    )
    """
    回调函数，使用实例可参照 my_callback

    :params:
        ``param1 message``: 消息类型
        ``param2 details``: json string
        ``param3 arg``:     自定义参数
    """

    @staticmethod
    def load(
        path: Union[pathlib.Path, str],
        incremental_path: Optional[Union[pathlib.Path, str]] = None,
        user_dir: Optional[Union[pathlib.Path, str]] = None,
    ) -> bool:
        """
        加载 dll 及资源

        :params:
            ``path``:    DLL及资源所在文件夹路径
            ``incremental_path``:   增量资源所在文件夹路径
            ``user_dir``:   用户数据（日志、调试图片等）写入文件夹路径
        """

        platform_values = {
            "windows": {"libpath": "MaaCore.dll", "environ_var": "PATH"},
            "darwin": {
                "libpath": "libMaaCore.dylib",
                "environ_var": "DYLD_LIBRARY_PATH",
            },
            "linux": {"libpath": "libMaaCore.so", "environ_var": "LD_LIBRARY_PATH"},
        }
        lib_import_func = None

        platform_type = platform.system().lower()
        if platform_type == "windows":
            lib_import_func = ctypes.WinDLL
        else:
            lib_import_func = ctypes.CDLL

        Asst.__libpath = pathlib.Path(path) / platform_values[platform_type]["libpath"]
        try:
            os.environ[platform_values[platform_type]["environ_var"]] += (
                os.pathsep + str(path)
            )
        except KeyError:
            os.environ[platform_values[platform_type]["environ_var"]] = (
                os.pathsep + str(path)
            )

        try:
            Asst.__lib = lib_import_func(str(Asst.__libpath))
        except OSError:
            Asst.__libpath = ctypes.util.find_library("MaaCore")
            Asst.__lib = lib_import_func(str(Asst.__libpath))

        Asst.__set_lib_properties()

        ret: bool = True
        if user_dir:
            ret &= Asst.__lib.AsstSetUserDir(str(user_dir).encode("utf-8"))

        ret &= Asst.__lib.AsstLoadResource(str(path).encode("utf-8"))
        if incremental_path:
            ret &= Asst.__lib.AsstLoadResource(str(incremental_path).encode("utf-8"))

        return ret

    def __init__(self, callback: CallBackType = None, arg=None):
        """
        :params:
            ``callback``:   回调函数
            ``arg``:        自定义参数
        """
        self.__callback = callback
        if callback:
            self.__ptr = Asst.__lib.AsstCreateEx(callback, arg)
        else:
            self.__ptr = Asst.__lib.AsstCreate()

    def __del__(self):
        Asst.__lib.AsstDestroy(self.__ptr)
        self.__ptr = None

    def set_instance_option(self, option_type: InstanceOptionType, option_value: str):
        """
        设置额外配置
        参见${MaaAssistantArknights}/src/MaaCore/Assistant.cpp#set_instance_option

        :params:
            ``externa_config``: 额外配置类型
            ``config_value``:   额外配置的值

        :return: 是否设置成功
        """
        return Asst.__lib.AsstSetInstanceOption(
            self.__ptr, int(option_type), option_value.encode("utf-8")
        )

    @staticmethod
    def set_static_option(option_type: StaticOptionType, option_value: str):
        """
        设置进程级参数
        参见${MaaAssistantArknights}/src/MaaCore/Assistant.cpp#set_static_option

        :params:
            ``option_type``:    进程级参数类型
            ``option_value``:   进程级参数的值

        :return: 是否设置成功
        """
        return Asst.__lib.AsstSetStaticOption(
            int(option_type), option_value.encode("utf-8")
        )

    def connect(self, adb_path: str, address: str, config: str = "General"):
        """
        连接设备

        :params:
            ``adb_path``:       adb 程序的路径
            ``address``:        adb 地址+端口
            ``config``:         adb 配置，可参考 resource/config.json

        :return: 是否连接成功
        """
        return Asst.__lib.AsstConnect(
            self.__ptr,
            adb_path.encode("utf-8"),
            address.encode("utf-8"),
            config.encode("utf-8"),
        )

    def async_connect(
        self,
        adb_path: str,
        address: str,
        config: str = "General",
        block: bool = True,
    ) -> int:
        """
        异步连接设备

        :params:
            ``adb_path``:       adb 程序的路径
            ``address``:        adb 地址+端口
            ``config``:         adb 配置，可参考 resource/config.json
            ``block``:         是否阻塞直到连接结束

        :return: 异步调用 ID，0 表示失败；结果通过 AsyncCallInfo 回调消息返回
        """
        return Asst.__lib.AsstAsyncConnect(
            self.__ptr,
            adb_path.encode("utf-8"),
            address.encode("utf-8"),
            config.encode("utf-8"),
            block,
        )

    def attach_window(
        self,
        hwnd: int,
        screencap_method: int,
        mouse_method: int,
        keyboard_method: int,
    ) -> bool:
        """
        同步绑定到 Win32 窗口（仅 Windows）

        :params:
            ``hwnd``:               目标窗口句柄
            ``screencap_method``:   截图方式，参见 utils.Win32ScreencapMethod
            ``mouse_method``:       鼠标输入方式，参见 utils.Win32InputMethod
            ``keyboard_method``:    键盘输入方式，参见 utils.Win32InputMethod

        :return: 是否绑定成功
        """
        if not hasattr(Asst.__lib, "AsstAttachWindow"):
            raise RuntimeError("AsstAttachWindow is only available on Windows")
        return Asst.__lib.AsstAttachWindow(
            self.__ptr,
            hwnd,
            int(screencap_method),
            int(mouse_method),
            int(keyboard_method),
        )

    def async_attach_window(
        self,
        hwnd: int,
        screencap_method: int,
        mouse_method: int,
        keyboard_method: int,
        block: bool = True,
    ) -> int:
        """
        异步绑定到 Win32 窗口（仅 Windows）

        :params:
            ``hwnd``:               目标窗口句柄
            ``screencap_method``:   截图方式，参见 utils.Win32ScreencapMethod
            ``mouse_method``:       鼠标输入方式，参见 utils.Win32InputMethod
            ``keyboard_method``:    键盘输入方式，参见 utils.Win32InputMethod
            ``block``:              是否阻塞直到绑定结束

        :return: 异步调用 ID，0 表示失败；结果通过 AsyncCallInfo 回调消息返回
        """
        if not hasattr(Asst.__lib, "AsstAsyncAttachWindow"):
            raise RuntimeError("AsstAsyncAttachWindow is only available on Windows")
        return Asst.__lib.AsstAsyncAttachWindow(
            self.__ptr,
            hwnd,
            int(screencap_method),
            int(mouse_method),
            int(keyboard_method),
            block,
        )

    def get_image(self, size: int) -> bytes | None:
        """
        获取上次截图

        :params:
            ``size``:  图像字节数, 如 1280*720*3

        :return: 成功时图像的字节; 失败时 None
        """
        return self.__get_image_data(Asst.__lib.AsstGetImage, size)

    def get_image_bgr(self, size: int) -> bytes | None:
        """
        获取上次截图的 BGR 数据

        :params:
            ``size``:  图像字节数, 如 1280*720*3

        :return: 成功时 BGR 数据的字节; 失败时 None
        """
        return self.__get_image_data(Asst.__lib.AsstGetImageBgr, size)

    def __get_image_data(self, getter, size: int) -> bytes | None:
        buffer = (ctypes.c_byte * size)()
        got = getter(self.__ptr, buffer, size)
        if 0 < got <= size:
            return bytes(buffer)[:got]
        return None

    def get_uuid(self) -> str | None:
        """
        获取实例 UUID

        :return: 成功时 UUID 字符串; 失败时 None
        """
        buffer_size = 256
        while buffer_size <= 64 * 1024:
            buffer = ctypes.create_string_buffer(buffer_size)
            got = Asst.__lib.AsstGetUUID(self.__ptr, buffer, buffer_size)
            if got != Asst.__lib.AsstGetNullSize():
                return buffer.raw[:got].decode("utf-8")
            buffer_size *= 2
        return None

    def get_tasks_list(self) -> list[int] | None:
        """
        获取当前任务 ID 列表

        :return: 成功时任务 ID 列表; 失败时 None
        """
        # buff_size 的单位是元素个数而非字节数，且没有查询所需大小的接口，
        # 因此按 2 的幂扩容重试，参见 src/MaaCore/AsstCaller.cpp 中的 AsstGetTasksList
        count = 64
        while count <= 64 * 1024:
            buffer = (ctypes.c_int32 * count)()
            got = Asst.__lib.AsstGetTasksList(self.__ptr, buffer, count)
            if got != Asst.__lib.AsstGetNullSize():
                return list(buffer)[:got]
            count *= 2
        return None

    @staticmethod
    def get_null_size() -> int:
        """
        获取接口失败时的返回值（AsstSize 的 -1）

        :return: 空大小
        """
        return Asst.__lib.AsstGetNullSize()

    @staticmethod
    def set_connection_extras(name: str, extras: JSON):
        """
        连接模拟器端的Extras

        :params:
            ``name``:           Extras名称
            ``extras``:         Extras配置
        """
        Asst.__lib.AsstSetConnectionExtras(
            name.encode("utf-8"), json.dumps(extras, ensure_ascii=False).encode("utf-8")
        )

    TaskId = int

    def append_task(self, type_name: str, params: JSON = {}) -> TaskId:
        """
        添加任务

        :params:
            ``type_name``:  任务类型，请参考 docs/集成文档.md
            ``params``:     任务参数，请参考 docs/集成文档.md

        :return: 任务 ID, 可用于 set_task_params 接口
        """
        return Asst.__lib.AsstAppendTask(
            self.__ptr,
            type_name.encode("utf-8"),
            json.dumps(params, ensure_ascii=False).encode("utf-8"),
        )

    def set_task_params(self, task_id: TaskId, params: JSON) -> bool:
        """
        动态设置任务参数

        :params:
            ``task_id``:  任务 ID, 使用 append_task 接口的返回值
            ``params``:   任务参数，同 append_task 接口，请参考 docs/集成文档.md

        :return: 是否成功
        """
        return Asst.__lib.AsstSetTaskParams(
            self.__ptr, task_id, json.dumps(params, ensure_ascii=False).encode("utf-8")
        )

    def start(self) -> bool:
        """
        开始任务

        :return: 是否成功
        """
        return Asst.__lib.AsstStart(self.__ptr)

    def stop(self) -> bool:
        """
        停止并清空所有任务

        :return: 是否成功
        """
        return Asst.__lib.AsstStop(self.__ptr)

    def running(self) -> bool:
        """
        是否正在运行

        :return: 是否正在运行
        """
        return Asst.__lib.AsstRunning(self.__ptr)

    def connected(self) -> bool:
        """
        是否已连接

        :return: 是否已连接
        """
        return Asst.__lib.AsstConnected(self.__ptr)

    def back_to_home(self) -> bool:
        """
        返回主界面

        :return: 是否成功
        """
        return Asst.__lib.AsstBackToHome(self.__ptr)

    def async_click(self, x: int, y: int, block: bool = True) -> int:
        """
        异步点击

        :params:
            ``x``:      点击位置 x
            ``y``:      点击位置 y
            ``block``:  是否阻塞直到点击结束

        :return: 异步调用 ID，0 表示失败；结果通过 AsyncCallInfo 回调消息返回
        """
        return Asst.__lib.AsstAsyncClick(self.__ptr, x, y, block)

    def async_screencap(self, block: bool = True) -> int:
        """
        异步截图

        :params:
            ``block``:  是否阻塞直到截图结束

        :return: 异步调用 ID，0 表示失败；结果通过 AsyncCallInfo 回调消息返回
        """
        return Asst.__lib.AsstAsyncScreencap(self.__ptr, block)

    @staticmethod
    def log(level: str, message: str) -> None:
        """
        打印日志

        :params:
            ``level``:      日志等级标签
            ``message``:    日志内容
        """

        Asst.__lib.AsstLog(level.encode("utf-8"), message.encode("utf-8"))

    def get_version(self) -> str:
        """
        获取DLL版本号

        : return: 版本号
        """
        return Asst.__lib.AsstGetVersion().decode("utf-8")

    @staticmethod
    def __set_lib_properties():
        Asst.__lib.AsstSetUserDir.restype = ctypes.c_bool
        Asst.__lib.AsstSetUserDir.argtypes = (ctypes.c_char_p,)

        Asst.__lib.AsstLoadResource.restype = ctypes.c_bool
        Asst.__lib.AsstLoadResource.argtypes = (ctypes.c_char_p,)

        Asst.__lib.AsstSetStaticOption.restype = ctypes.c_bool
        Asst.__lib.AsstSetStaticOption.argtypes = (
            ctypes.c_int,
            ctypes.c_char_p,
        )

        Asst.__lib.AsstCreate.restype = ctypes.c_void_p
        Asst.__lib.AsstCreate.argtypes = ()

        Asst.__lib.AsstCreateEx.restype = ctypes.c_void_p
        Asst.__lib.AsstCreateEx.argtypes = (
            Asst.CallBackType,
            ctypes.c_void_p,
        )

        Asst.__lib.AsstDestroy.restype = None
        Asst.__lib.AsstDestroy.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstSetInstanceOption.restype = ctypes.c_bool
        Asst.__lib.AsstSetInstanceOption.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_char_p,
        )

        Asst.__lib.AsstConnect.restype = ctypes.c_bool
        Asst.__lib.AsstConnect.argtypes = (
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        )

        Asst.__lib.AsstAsyncConnect.restype = ctypes.c_int
        Asst.__lib.AsstAsyncConnect.argtypes = (
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_bool,
        )

        Asst.__lib.AsstAppendTask.restype = ctypes.c_int
        Asst.__lib.AsstAppendTask.argtypes = (
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        )

        Asst.__lib.AsstSetTaskParams.restype = ctypes.c_bool
        Asst.__lib.AsstSetTaskParams.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_char_p,
        )

        Asst.__lib.AsstStart.restype = ctypes.c_bool
        Asst.__lib.AsstStart.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstStop.restype = ctypes.c_bool
        Asst.__lib.AsstStop.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstRunning.restype = ctypes.c_bool
        Asst.__lib.AsstRunning.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstConnected.restype = ctypes.c_bool
        Asst.__lib.AsstConnected.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstBackToHome.restype = ctypes.c_bool
        Asst.__lib.AsstBackToHome.argtypes = (ctypes.c_void_p,)

        Asst.__lib.AsstSetConnectionExtras.restype = None
        Asst.__lib.AsstSetConnectionExtras.argtypes = (
            ctypes.c_char_p,
            ctypes.c_char_p,
        )

        if platform.system().lower() == "windows":
            Asst.__lib.AsstAttachWindow.restype = ctypes.c_bool
            Asst.__lib.AsstAttachWindow.argtypes = (
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_uint64,
                ctypes.c_uint64,
                ctypes.c_uint64,
            )

            Asst.__lib.AsstAsyncAttachWindow.restype = ctypes.c_int
            Asst.__lib.AsstAsyncAttachWindow.argtypes = (
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_uint64,
                ctypes.c_uint64,
                ctypes.c_uint64,
                ctypes.c_bool,
            )

        Asst.__lib.AsstAsyncClick.restype = ctypes.c_int
        Asst.__lib.AsstAsyncClick.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_bool,
        )

        Asst.__lib.AsstAsyncScreencap.restype = ctypes.c_int
        Asst.__lib.AsstAsyncScreencap.argtypes = (
            ctypes.c_void_p,
            ctypes.c_bool,
        )

        Asst.__lib.AsstGetImage.restype = ctypes.c_uint64
        Asst.__lib.AsstGetImage.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint64,
        )

        Asst.__lib.AsstGetImageBgr.restype = ctypes.c_uint64
        Asst.__lib.AsstGetImageBgr.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint64,
        )

        Asst.__lib.AsstGetUUID.restype = ctypes.c_uint64
        Asst.__lib.AsstGetUUID.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint64,
        )

        Asst.__lib.AsstGetTasksList.restype = ctypes.c_uint64
        Asst.__lib.AsstGetTasksList.argtypes = (
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint64,
        )

        Asst.__lib.AsstGetNullSize.restype = ctypes.c_uint64
        Asst.__lib.AsstGetNullSize.argtypes = ()

        Asst.__lib.AsstGetVersion.restype = ctypes.c_char_p
        Asst.__lib.AsstGetVersion.argtypes = ()

        Asst.__lib.AsstLog.restype = None
        Asst.__lib.AsstLog.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
