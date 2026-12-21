# 动画演示模块 (Animation Module) - `player.py`

## 1. 模块负责人
- **角色**：D (动画演示)
- **分支**：`feature/anim`
- **文件**：`code/player.py`

## 2. 模块职责
本模块负责把编码（`encoder.py`）与译码纠错（`decoder.py`）的底层逻辑，按步骤推进展示给用户。
模块只管“何时推进哪一步”，具体画什么由界面回调决定，与 `app.py` 解耦。

## 3. 核心功能
1. **单步执行**：调用 `next_step()` 推进一步，并触发回调通知界面重绘。
2. **自动播放**：`start()` / `stop()` / `toggle()`，以固定间隔自动推进，到末尾自动停止。
3. **逐步高亮**：每一步的数据里带 `highlight` 字段（需要高亮的码位下标），由界面负责绘制。
4. **播放状态同步**：`on_state` 回调在播放 / 停止时触发，界面据此切换按钮文字。

## 4. 接口设计（供 app.py 调用）

```python
from player import StepPlayer

self._player = StepPlayer(
    self.root,              # Tkinter 根窗口，用于 after / after_cancel
    self._on_player_step,   # 每推进一步回调：on_step(step, index, total)
    interval_ms=700,        # 自动播放间隔
    on_state=self._on_player_state,  # 播放状态变化回调：on_state(is_playing)
)

self._player.load(steps)   # 装载步骤列表（list[dict]），回到起点
self._player.next_step()   # 单步推进；已到末尾返回 None
self._player.toggle()      # 自动播放 / 暂停
self._player.reset()       # 回到起点
self._player.total         # 步骤总数
self._player.is_playing    # 是否正在自动播放
```

### 步骤数据结构

```python
{
    "title": "校验组 S4",              # 步骤标题，写入日志
    "detail": "检查位置 4、5、6、7：…",  # 步骤说明，写入日志
    "highlight": 3,                    # 需要高亮的码位下标（0 起），None 表示不高亮
    "apply_fix": True,                 # 可选：为 True 时界面应用纠错结果
}
```

步骤数据由 `app.py` 的 `_build_demo_steps()` 依据 `decoder.decode()` 的真实结果生成，
不再写死示例数据。

## 5. 设计约束（重要）

- **不使用线程**：Tkinter 不是线程安全的，后台线程直接改界面会随机崩溃或卡死。
  自动播放一律使用 `root.after` 定时器驱动。
- **错误注入不在本模块**：由 `app.py` 通过 Canvas 点击事件实现（点击码位翻转），
  注入结果通过 `decoder.decode()` 进入演示流程。
