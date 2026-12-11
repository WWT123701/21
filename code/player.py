# -*- coding: utf-8 -*-
"""
player.py —— 分步演示播放器（D：动画演示）

职责：按顺序推进“演示步骤”，支持单步执行与自动播放。

设计要点：
  1. 只负责“何时推进哪一步”，具体画什么由回调函数决定，与界面解耦；
  2. 自动播放使用 Tkinter 的 root.after 定时器驱动，不使用线程
     —— Tkinter 不是线程安全的，后台线程直接改界面会随机崩溃或卡死；
  3. 步骤数据由 app.py 依据 encoder / decoder 的真实结果生成，不写死。

用法（app.py 中）：
    self._player = StepPlayer(self.root, self._on_player_step, interval_ms=700)
    self._player.load(steps)        # steps 为 list[dict]
    self._player.next_step()        # 单步
    self._player.toggle()           # 自动播放 / 暂停
"""

from __future__ import annotations

from typing import Callable, Optional


class StepPlayer:
    """步骤播放器：单步推进 + 定时自动播放。"""

    def __init__(
        self,
        root,
        on_step: Callable[[dict, int, int], None],
        interval_ms: int = 800,
        on_state: Optional[Callable[[bool], None]] = None,
    ) -> None:
        """
        参数:
            root:        Tkinter 根窗口（或任意支持 after/after_cancel 的组件）
            on_step:     每推进一步时回调，签名 on_step(step, index, total)
            interval_ms: 自动播放时相邻两步的间隔（毫秒）
            on_state:    播放状态变化时回调，签名 on_state(is_playing)
        """
        self._root = root
        self._on_step = on_step
        self._on_state = on_state
        self._interval_ms = interval_ms

        self._steps: list[dict] = []
        self._index = -1
        self._job: Optional[str] = None
        self._playing = False

    # ---------------- 只读属性 ----------------

    @property
    def total(self) -> int:
        """已装载的步骤总数。"""
        return len(self._steps)

    @property
    def is_playing(self) -> bool:
        """当前是否处于自动播放状态。"""
        return self._playing

    @property
    def current_index(self) -> int:
        """当前步骤下标（未开始为 -1）。"""
        return self._index

    # ---------------- 步骤装载 ----------------

    def load(self, steps: list[dict]) -> None:
        """装载一组新步骤并回到起点。"""
        self.stop()
        self._steps = list(steps)
        self._index = -1

    def reset(self) -> None:
        """清空进度，回到起点（保留已装载的步骤）。"""
        self.stop()
        self._index = -1

    # ---------------- 推进控制 ----------------

    def next_step(self) -> Optional[dict]:
        """推进到下一步并触发回调；已到末尾时返回 None。"""
        if self._index + 1 >= len(self._steps):
            self.stop()
            return None

        self._index += 1
        step = self._steps[self._index]
        self._on_step(step, self._index + 1, len(self._steps))
        return step

    def start(self) -> None:
        """开始自动播放；已到末尾时从头重播。"""
        if not self._steps:
            return
        if self._index + 1 >= len(self._steps):
            self._index = -1

        self._playing = True
        self._notify()
        self._schedule(0)

    def stop(self) -> None:
        """停止自动播放（不影响当前进度）。"""
        if self._job is not None:
            try:
                self._root.after_cancel(self._job)
            except Exception:  # 窗口已销毁时 after_cancel 可能抛错，忽略即可
                pass
            self._job = None

        if self._playing:
            self._playing = False
            self._notify()

    def toggle(self) -> None:
        """自动播放与暂停之间切换。"""
        if self._playing:
            self.stop()
        else:
            self.start()

    # ---------------- 内部实现 ----------------

    def _schedule(self, delay_ms: int) -> None:
        """安排下一次定时回调。"""
        self._job = self._root.after(delay_ms, self._tick)

    def _tick(self) -> None:
        """定时回调：推进一步，未到末尾则继续排程。"""
        self._job = None
        if not self._playing:
            return

        step = self.next_step()
        if step is None or self._index + 1 >= len(self._steps):
            self.stop()
            return

        self._schedule(self._interval_ms)

    def _notify(self) -> None:
        """通知外部播放状态已变化。"""
        if self._on_state is not None:
            self._on_state(self._playing)
