# 09　C++ 怎样嵌入 Python

[返回学习路线](README.md) · [追踪立方体 Operator](04-operator.md) · [调试内嵌 Python](08-python-debug.md)

Blender 桌面版用 **C++ 程序嵌入 CPython 解释器**。`blender.exe` 拥有 `main()`、事件循环和场景数据。它在进程内初始化 CPython，并用 Python/C API 把应用的功能注册给解释器。Python 执行到 `bpy.ops` 时，会通过绑定调用同一个进程中的 C++ 函数。

## Blender 怎样初始化 Python

```text
creator.cc → main()
├─ WM_init()
│  └─ BPY_python_start()
│     ├─ Py_PreInitialize()        # 设置解释器的早期选项，例如 UTF-8
│     ├─ PyImport_ExtendInittab()  # 注册一批内建模块的初始化函数
│     ├─ Py_InitializeFromConfig() # 用 PyConfig 启动解释器
│     ├─ BPY_rna_init()            # 初始化 Python 绑定使用的 RNA 类型
│     └─ BPy_init_modules()
│        ├─ 把安装目录的 scripts/modules 加入 sys.path
│        ├─ 创建 _bpy，注册 ops、data、context 等接口
│        └─ 导入 Python 包 bpy
└─ WM_main()                       # 进入窗口事件循环
```

构建阶段，`bf_python` 链接工程提供的 Python 依赖。启动阶段，Blender 通过 `PyConfig` 设置解释器环境，找到随应用分发的 Python 后会设置 `config.home`，使解释器能定位自己的标准库。`_bpy` 由 Blender 的原生代码创建，磁盘上的 `bpy` 包再用它来提供 Python 接口。 [构建依赖](../source/blender/python/intern/CMakeLists.txt#L145) · [启动入口](../source/creator/creator.cc#L609) · [内嵌 Python 初始化](../source/blender/python/intern/bpy_interface.cc#L380) · [设置 bundled Python 路径](../source/blender/python/intern/bpy_interface.cc#L546) · [创建 `_bpy`](../source/blender/python/intern/bpy.cc#L785) · [导入 `bpy`](../source/blender/python/intern/bpy.cc#L859)

## Python 怎样调回 C++

在 Python Console 输入 `bpy.ops.mesh.primitive_cube_add(size=2)`，回车后走下面的链路。

```text
Blender GUI 主线程 → 处理控制台回车
└─ ConsoleExec.execute()
   └─ console.push(line_exec)                        # CPython 执行这一行
      ├─ bpy.ops 查找 mesh.primitive_cube_add
      │  └─ _bpy.ops.create_function()               # 构造可调用对象
      └─ 调用该对象
         └─ tp_call → bpy_op_fn_call()               # Python 调用进入 C++
            └─ bpy_op_fn_call_impl()
               └─ WM_operator_call_py()
                  └─ … → add_primitive_cube_exec()
                     └─ geometry::create_cuboid_mesh()
```

`bpy_op_fn_call_impl()` 根据操作名找到 Operator 类型，通过 RNA 把 Python 参数填入 Blender 的属性，再交给 WM 执行。这个入口同步返回。从控制台触发的 Python 代码和 Operator 回调都走同一条 GUI 主线程。进程边界与线程边界是两回事，其他计算工作仍可由应用自己的工作线程承担。 [控制台入口](../scripts/startup/bl_operators/console.py#L38) · [执行输入行](../scripts/modules/_console_python.py#L176) · [Python 查找操作](../scripts/modules/bpy/ops.py#L18) · [`tp_call` 绑定](../source/blender/python/intern/bpy_operator_function.cc#L765) · [调度 Operator](../source/blender/python/intern/bpy_operator_function.cc#L302) · [创建网格](../source/blender/editors/mesh/editmesh_add.cc#L291)

```mermaid
sequenceDiagram
    participant App as C++ 宿主
    participant Py as 进程内 CPython
    participant API as C++ 绑定与业务 API
    App->>Py: 初始化解释器，执行脚本
    Py->>API: 调用已绑定的方法，传入 Python 参数
    API->>API: 转换参数并修改宿主数据
    API-->>Py: 返回 Python 值或抛出 Python 异常
    Py-->>App: 脚本执行结束，宿主继续运行
```

## 好处和代价

| 好处 | 对应的代价 |
| --- | --- |
| Python 可以通过绑定访问当前场景、文档等宿主数据，调用时省去 IPC 通道和消息序列化。 | 仍要做跨语言参数转换。包装 C++ 对象时，还要明确所有权、失效条件和引用释放。 |
| C++ 可以保留核心算法和应用状态，Python 适合写插件、自动化流程和界面逻辑。 | 同步脚本占用 GUI 主线程时，界面和重画都会等待。使用带 GIL 的 CPython 时，原生线程调用 Python 还需要正确管理线程状态和 GIL。 |
| 插件能复用宿主的操作 API，例如同一个 Operator 可以由菜单或脚本触发。 | 脚本和宿主共享进程权限与故障范围。卡死、原生扩展崩溃或调用进程退出接口都可能影响整个应用。`PyConfig` 的 isolated 模式管理解释器环境，权限隔离需要由进程和操作系统提供。 |
| 可以把解释器和模块版本随应用一起发布。 | 发布包要同时解决 CPython 动态库、标准库、扩展模块及其依赖的发现，升级解释器时也要检查原生扩展的 ABI 兼容性。 |

## 在自己的 C++ 工程中做一个最小示例

把下列三个文件放到同一个新目录。C++ 程序启动 CPython，Python 脚本导入宿主注册的 `hostapi`，把 C++ 中的 `cube_size` 从 `2.0` 改成 `3.5`。

### `CMakeLists.txt`

```cmake
cmake_minimum_required(VERSION 3.22)
project(embed_python_demo LANGUAGES CXX)

find_package(Python3 3.13 REQUIRED COMPONENTS Interpreter Development.Embed)
add_executable(embed_demo main.cpp)
target_compile_features(embed_demo PRIVATE cxx_std_17)
target_link_libraries(embed_demo PRIVATE Python3::Python)

enable_testing()
add_test(NAME python_calls_cpp
    COMMAND embed_demo "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/demo.py")
if(WIN32)
    get_filename_component(python_runtime_dir "${Python3_EXECUTABLE}" DIRECTORY)
    set_tests_properties(python_calls_cpp PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${python_runtime_dir}")
endif()
```

`Development.Embed` 提供嵌入所需的头文件和链接库。`Interpreter` 让示例取得匹配的 Python 安装路径。Windows 上用基础 CPython 安装来运行此例，其可执行文件目录包含运行时 DLL。 [CMake FindPython3](https://cmake.org/cmake/help/latest/module/FindPython3.html)

### `main.cpp`

```cpp
#include <Python.h>
#include <cmath>
#include <cstdio>

static double cube_size = 2.0;

static PyObject *set_cube_size(PyObject *, PyObject *value)
{
    const double size = PyFloat_AsDouble(value);
    if (PyErr_Occurred()) {
        return nullptr;
    }
    if (!std::isfinite(size) || size <= 0.0) {
        PyErr_SetString(PyExc_ValueError, "size must be finite and positive");
        return nullptr;
    }
    cube_size = size;
    Py_RETURN_NONE;
}

static PyMethodDef host_methods[] = {
    {"set_cube_size", set_cube_size, METH_O, "Set the host cube size."},
    {nullptr, nullptr, 0, nullptr},
};

static PyModuleDef host_module = {
    PyModuleDef_HEAD_INIT, "hostapi", nullptr, -1, host_methods,
};

PyMODINIT_FUNC PyInit_hostapi()
{
    return PyModule_Create(&host_module);
}

#ifdef _WIN32
int wmain(int argc, wchar_t **argv)
#else
int main(int argc, char **argv)
#endif
{
    if (argc != 3) {
        std::fputs("Usage: embed_demo <python executable> <script.py>\n", stderr);
        return 2;
    }
    if (PyImport_AppendInittab("hostapi", PyInit_hostapi) == -1) {
        std::fputs("Could not register hostapi\n", stderr);
        return 1;
    }

    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);

#ifdef _WIN32
    const auto set_string = PyConfig_SetString;
    const auto set_argv = PyConfig_SetArgv;
#else
    const auto set_string = PyConfig_SetBytesString;
    const auto set_argv = PyConfig_SetBytesArgv;
#endif

    PyStatus status = set_argv(&config, 1, argv + 2);
    if (!PyStatus_Exception(status)) {
        status = set_string(&config, &config.program_name, argv[1]);
    }
    if (!PyStatus_Exception(status)) {
        status = set_string(&config, &config.run_filename, argv[2]);
    }
    if (!PyStatus_Exception(status)) {
        status = Py_InitializeFromConfig(&config);
    }
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status)) {
        Py_ExitStatusException(status);
    }

    const int exit_code = Py_RunMain();
    if (exit_code == 0) {
        std::printf("C++ cube_size = %.1f\n", cube_size);
    }
    return exit_code;
}
```

`PyImport_AppendInittab()` 在解释器初始化前注册 `hostapi`。Python 第一次导入它时，CPython 才调用 `PyInit_hostapi()`。示例把已安装的 Python 可执行文件路径传给 `program_name`，用于定位运行时文件。实际执行 `demo.py` 的是 `embed_demo` 里的解释器。`Py_RunMain()` 执行脚本并在返回前结束本次解释器生命周期。 [CPython 嵌入指南](https://docs.python.org/3.13/extending/embedding.html) · [初始化配置](https://docs.python.org/3.13/c-api/init_config.html) · [`Py_RunMain()`](https://docs.python.org/3.13/c-api/init.html#c.Py_RunMain)

### `demo.py`

```python
import os
import hostapi

print(f"Python running in PID {os.getpid()}")
hostapi.set_cube_size(3.5)
```

在 Windows PowerShell 中，用 Visual Studio 2022 和已安装的 x64 CPython 构建并执行示例。

```powershell
$embedPython = (Get-Command python).Source
cmake -S . -B build -G 'Visual Studio 17 2022' -A x64 "-DPython3_EXECUTABLE=$embedPython"
cmake --build build --config Release
ctest --test-dir build -C Release -V
```

输出会显示 `Python running in PID ...` 和 `C++ cube_size = 3.5`。已在 Windows x64、Visual Studio 2022 和 CPython 3.13.1 上验证，Python 打印的 PID 与 `embed_demo.exe` 的 PID 一致。把 `3.5` 改成 `-1` 后，脚本抛出 `ValueError`，进程以非零状态退出。

## 接入已有的 GUI 工程

1. **选清楚宿主。** 已有 C++ 窗口、事件循环和业务数据，希望增加脚本或插件时，采用嵌入 CPython。如果入口本来是 Python，目标是调用 C++ 算法，可以把算法做成 Python 扩展模块。如果任务要独立重启、限制权限或隔离崩溃，可以让 Python 在独立进程运行，通过 IPC 与宿主交换命令和结果。
2. **先绑定少量业务操作。** 例如先暴露 `set_cube_size()`、`list_objects()`，让 UI 和 Python 共用业务 API。涉及撤销、数据验证和重画时，在业务层统一处理。包装对象之前，先定义宿主何时销毁对象，以及 Python 持有的句柄怎样检测失效。
3. **让解释器随应用存活。** 启动时初始化一次。菜单或事件需要调用脚本时，用 `PyImport_ImportModule()` 取得模块，用 `PyObject_GetAttrString()` 找到函数，再调用 `PyObject_Call*()`。处理 Python 异常并按引用所有权释放 `PyObject*`。示例里的 `Py_RunMain()` 适合执行单个脚本的程序。长期运行的宿主应在退出时停止脚本任务、清理回调与引用，再由拥有解释器的线程调用 `Py_FinalizeEx()`。
4. **定下线程与部署边界。** 对 GUI 和场景的修改可统一排到主线程。工作线程进入 CPython 时，按解释器的线程规则管理线程状态和 GIL，并把结果投递回主线程。发布时固定运行时版本、标准库和扩展模块的来源，在干净的机器上验证模块导入和应用退出。 [CPython 线程与收尾](https://docs.python.org/3.13/c-api/init.html) · [Blender 退出时清理回调和引用](../source/blender/python/intern/bpy_interface.cc#L662)
