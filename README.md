# Go2 连续三次侧撞

在 MuJoCo 仿真中，Go2 经受三次侧撞，**9.59 秒走完 6.4 米**。过线时，机身中心距跑道中线约 7 毫米。

视频是[首个测试场景](traces/course-90031000.npz)的原速回放。三只摆锤的球体质量依次为 4.62、3.83 和 4.14 千克。控制器不使用神经网络，也不接收摆锤位置或碰撞预告。

这是自设跑道上的单局表现，尚未在真机测试。

[控制代码](policy.cpp) · [全部测试记录](results/frozen/final.csv) · [复测说明](REPRODUCE.md)

## 本地复测

在 macOS 或 Linux 上准备好 Python 3.12 和支持 C++17 的 `c++` 编译器，模型已随仓库提供。

```sh
git clone https://github.com/Chorispora/go2-three-hits.git
cd go2-three-hits
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python audit.py
python verify.py
python replay.py --seed 90031000
```

最后一条命令重新运行视频中的场景。安装 FFmpeg 并配置好离屏渲染后，可在命令末尾加 `--mp4 replay.mp4` 导出仿真回放。

[冻结的控制器](https://github.com/Chorispora/go2-three-hits/commit/343ede7a5da836219a7ea45741299cb0e7c4be28) · [评测规则](PROTOCOL.md) · [两次失败与视频场景的轨迹](traces)

本项目自写代码采用 [MIT 许可](LICENSE)。[两套 Go2 模型](SOURCE.md)保留各自的 BSD 3-Clause 许可。
