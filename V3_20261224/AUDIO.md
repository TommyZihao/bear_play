# 表演音频清单

将有权使用的素材按下表放在 X5 的剧场目录。格式为 WAV，单声道，24 kHz，16 位有符号 PCM。影视原声应与编排时长对齐。日常语音启用 SDK 合成时不需要备用轨。静默反应不需要文件。

| 动作 | 相对路径 | 时长（毫秒） |
|---|---|---:|
| 双峰波浪眉 | `tracks/wave.wav` | 8270 |
| 臣妾做不到啊 | `original/queen.wav` | 6850 |
| 二营长！ | `original/cannon.wav` | 7540 |
| 朕的心要碎了 | `original/throne.wav` | 6700 |
| 争，还是不争 | `original/tao.wav` | 6810 |
| 满朝都是忠臣 | `original/court.wav` | 7180 |
| 眉浪过桥 | `tracks/ripple.wav` | 5760 |
| 嗯？左眉一挑 | `tracks/brow.wav` | 2680 |
| 你叫我吗？ | `tracks/curious.wav` | 5080 |
| 嗨，见到你啦 | `tracks/hello.wav` | 3880 |
| 左边有动静 | `tracks/left.wav` | 4850 |
| 右边有动静 | `tracks/right.wav` | 4850 |
| 嗯嗯，好呀 | `tracks/yes.wav` | 3990 |
| 才不要呢 | `tracks/no.wav` | 5090 |
| 憋不住笑 | `tracks/giggle.wav` | 4720 |
| 再睡五分钟 | `tracks/sleepy.wav` | 6350 |
| 哇，给我的？ | `tracks/surprise.wav` | 5340 |
| 甩辫亮相 | `original/ma_tom.wav` | 2508 |
| 当堂发难 | `original/ma_call.wav` | 27045 |
| 容他说完 | `original/kx_ask.wav` | 6670 |
| 护住弘历 | `original/kx_stop.wav` | 5990 |
| 考考皇孙 | `original/kx_hunt.wav` | 9570 |
| 追问是非 | `original/kx_right.wav` | 7810 |
| 再设一问 | `original/kx_why.wav` | 7524 |
| 第一巴图鲁 | `original/kx_hero.wav` | 17170 |

## V3 展会精选

需要预录配音时，把以下 12 个文件放在板端剧场的 `expo_voice/` 目录。每段为 24 kHz、单声道、16 位 PCM WAV。文件名由去除首尾空白的台词经 UTF-8 编码后取 SHA-256，再加 `.wav` 得到。没有匹配配音时可使用 Q1 实时合成。

| 台词 | WAV 文件名 |
|---|---|
| 看好喽，一，二，再来一次！ | `525729ad91b1fa16e5449380ef24d693b86b01a6d7bb3e6cd20c6bcbe6505c4c.wav` |
| 从这边，滑到那边！ | `64278b203e880183a955bf0dc2f98413c260482f45e6eff22ae9317a6600f1fb.wav` |
| 嗯？ | `8af85ce981d9ec89ad4d75b1bd062ebe03e9f22dc5edb7cd9b8099f05574c6c4.wav` |
| 咦，你叫我吗？ | `fefd781cb79ae33f5c63a2acc2172ef23efca4b564e1fc772b5e2e05006ecd5c.wav` |
| 嗨，见到你啦！ | `761499ebe3df4d206556d7caed0555d4846e55fc6b81b482c29c69548a351994.wav` |
| 这边有声音。 | `c4296392f12d21702768352abd403b09a70abea98e28f8ff462c11227d045597.wav` |
| 那边有声音。 | `6193453b792cb72f68c17e3fa7bb36824288b538ca698ec2aaf531402dd94448.wav` |
| 嗯，好呀！ | `79a936826adb71ebfb5fd337646355125b208333b6dec6f5cce0eecd7db2adda.wav` |
| 我才不要呢！ | `07a56ae1db71a67a956ed0d44c1210ad06caf1121c180eb600bfb063edc98e5d.wav` |
| 嘿嘿，哈哈！ | `b96a19ecc186c85c69a801f68555fa90c19570935c7ed6bfc42c3625ce28aa2f.wav` |
| 啊，再睡五分钟。 | `9afa0160d60d91efc51510e964c0c1601b94c4a24f523259beacb260fcbdd18f.wav` |
| 哇，给我的？ | `741a6d73cf11545e677197e5c8d559f9a748dbe71f91576bb77849ea7a532b73.wav` |
