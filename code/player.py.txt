import time
import threading

class AnimationPlayer:
    def __init__(self, ui_controller, encoder, decoder):
        """
        初始化动画播放器
        :param ui_controller: A同学写的UI控制器实例，用于更新界面和高亮
        :param encoder: B同学写的编码器实例
        :param decoder: C同学写的译码器实例
        """
        self.ui = ui_controller
        self.encoder = encoder
        self.decoder = decoder
        
        # 动画状态控制
        self.current_step = 0
        self.max_steps = 0
        self.is_playing = False
        self.play_speed = 1.0  # 自动播放速度（秒）
        
        # 准备动画步骤数据（这里假设B和C会返回步骤列表，或者由你在这里生成）
        self.steps_data = []
        self._build_animation_steps()

    def _build_animation_steps(self):
        """
        构建动画步骤（具体逻辑需根据B和C的代码调整）
        假设我们需要演示：数据位 -> 校验位计算 -> 发送 -> 错误注入 -> 纠错
        """
        self.steps_data = [
            {"step": 1, "action": "输入数据并计算校验位", "highlight": [1, 2, 4]},
            {"step": 2, "action": "数据编码完成，准备发送", "highlight": []},
            {"step": 3, "action": "信道传输，发生干扰", "highlight": [3]}, # 假设错误注入在位置3
            {"step": 4, "action": "接收端开始三组校验", "highlight": [1, 2, 3, 4, 5]},
            {"step": 5, "action": "定位错误位置并纠正", "highlight": [3]}
        ]
        self.max_steps = len(self.steps_data)

    def start_animation(self):
        """重置并开始动画"""
        self.current_step = 0
        self.is_playing = False
        self.ui.reset_view() # 调用A同学的UI方法重置界面
        print("动画已就绪，等待单步或播放...")

    def next_step(self):
        """单步执行"""
        if self.current_step >= self.max_steps:
            print("动画已结束")
            return

        step_info = self.steps_data[self.current_step]
        
        # 1. 执行该步骤的逻辑（比如调用B或C的方法）
        print(f"执行步骤 {step_info['step']}: {step_info['action']}")
        
        # 2. 通知UI更新高亮（调用A同学的代码）
        self.ui.highlight_blocks(step_info['highlight'])
        
        # 3. 更新状态
        self.current_step += 1

    def toggle_auto_play(self):
        """切换自动播放"""
        if self.is_playing:
            self.is_playing = False
            print("暂停自动播放")
        else:
            if self.current_step >= self.max_steps:
                self.start_animation() # 如果结束了，重新开始
            self.is_playing = True
            print("开始自动播放...")
            self._auto_play_loop()

    def _auto_play_loop(self):
        """自动播放的内部循环（使用多线程防止UI卡死）"""
        def run():
            while self.is_playing and self.current_step < self.max_steps:
                self.next_step()
                time.sleep(self.play_speed)
            self.is_playing = False
            print("自动播放结束")
            
        # 开启后台线程执行播放
        thread = threading.Thread(target=run)
        thread.daemon = True
        thread.start()

    def inject_error(self, position):
        """
        错误注入按钮触发的功能
        :param position: 要翻转的位的位置（例如第3位）
        """
        print(f"⚠️ 触发错误注入：在第 {position} 位翻转数据")
        # 调用C同学的译码器，或者直接修改当前数据状态
        # self.decoder.inject_error(position) 
        
        # 在UI上标红显示错误
        self.ui.show_error(position)