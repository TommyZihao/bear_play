# 毛没齐日常唤醒口型

这是 X5 上原有 mouth-talk.service 的适配层，单独运行，不需要打开 Mac 网页。唤醒词、问答模型及语音播放仍由 Q1 负责。实机动捕或剧场演出取得头部控制权时，原来的控制程序会暂停本服务，释放控制权后恢复。预览不占用头部。

- reply_source.py 只读 ROS 的 /interaction/tts_status 和 /aima/agent/tts_result，并读取 Q1 的 Communication 和 Music 两路数字输出，兼容对话与 SDK 播报。不会开麦克风，不保存声音、原始消息或回答文本。ROS 订阅使用 volatile，重启不会重放旧回答。
- speech.py 只有收到播报开始或有效的中文回复文本才激活。独立的背景声和人说话不会触发。识别到文字时按问句、欢快、安慰、讲述挑选眉形，未获得文字时采用讲述节奏。声音强度调节开口，停顿合嘴，结束回位。SDK 未提供 TtsResult 字段定义，中文字符串按原始帧尝试提取，无法解读时退回播报状态。
- wake_reply.py 复用板端 mouth_talk.py 的服务和预设，向原 8080 接口发送前检查范围和占用，发送后检查 HTTP 回执。只使用 S1、S21、S13 和四个眉部通道。原始 8080 接口 S13 为 135 合嘴、85 常规开口，不能照搬剧场的逻辑角度。没有关节位置反馈。

- coordinate.py 让抬手触发的好奇张望在回答期间让位。如果动作已经在进行，会在下一帧前执行原脚本的收尾姿势并释放控制权。未改变自带手臂运动或行走接口。

## 部署与回退

将这个目录下文件放到 X5 的 ~/mmq_reply_ws，运行 bash build_reply.sh。只生成单独的原始消息接收环境，不改厂家 SDK。确认原环境 ~/doc/4-robot/custom/mouth_talk 和 ~/tts_msgs_ws 存在。运行 bash install.sh 测试并安装，保留原 mouth_talk.py 与启动脚本备份。确认不在演出或实机动捕，且当前没有说话，再执行 sudo systemctl try-restart mouth-talk。约 10 秒后检查 curl -s http://127.0.0.1:8083/status。reply_sources 数组按顺序显示两个发布者数量和音量监听进程数，正常为 [1, 1, 2]。

回退时在 ~/doc/4-robot/custom/mouth_talk 目录执行以下命令，确保没有动捕、演出或播报在进行。

```sh
cp -p start.sh.before-wake-v2 start.sh
cp -p ../arm_look/curious_look.sh.before-wake-v2 ../arm_look/curious_look.sh
sudo systemctl try-restart mouth-talk
```
