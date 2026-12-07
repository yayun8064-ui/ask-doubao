# 让豆姐来 · Claude Code Skill

让 Claude Code 替你操作**豆包网页版**：把需求、文案清单、草稿发给豆包，等它写完，把回复原文抓回来存成文件。

网页版和你手机/电脑上的豆包 App 是同一个账号，对话记录互通——Claude 发完你可以直接在豆包里接着聊。

## 为什么要这个

写小红书文案、起名、改种草稿这类活儿，豆包的中文网感往常比通用模型好。但来回复制粘贴很烦，而且长文、带图的需求手动贴容易出错（换行会被当回车提前发出去）。

这个 skill 把这条路打通了：

- 长需求整段粘贴进去，不会被换行截断
- 可以带图片、PDF、docx、xlsx 一起发（base64 分块塞进页面拼回 File）
- 自动等它写完（字数连续 15 秒不变 + 没有停止按钮才算完）
- 只抓正文，不抓界面上的"免费""复制""下载"这些杂字
- 回复存成 md，同时打印对话链接，方便你自己接着聊
- 支持 `--chat` 接着上一轮追问、让它改稿

## 装之前要有

1. **Claude Code**
2. **opencli** — 驱动 Chrome 的命令行工具，这个 skill 靠它操作浏览器：
   ```bash
   npm install -g @jackwener/opencli
   ```
   还要把它带的 Chrome 扩展（`extension/`）在 `chrome://extensions` 里以「加载已解压的扩展程序」装上。本 skill 在 opencli 2.0.2 上验证过。
3. **Chrome**，并且用 opencli 登录过豆包：
   ```bash
   opencli doubao login --timeout 600 --window foreground
   ```
   扫码登录一次就行，会话名 `dbchat`，和你其他 opencli 会话互不干扰。

## 安装

```bash
git clone https://github.com/yayun8064-ui/ask-doubao.git ~/.claude/skills/让豆姐来
```

或者下载后放到 `~/.claude/skills/让豆姐来/`。Claude Code 下次启动就能看到。

## 用法

对 Claude 说「让豆姐来，帮我写三版小红书文案」这类话，它自己会调。

也可以直接跑脚本：

```bash
# 新开一个对话发
python3 ~/.claude/skills/让豆姐来/ask_doubao.py 消息.md --out 回复.md

# 从标准输入读
python3 ask_doubao.py - < 消息.md

# 接着某个对话继续聊（追问、让它改稿）
python3 ask_doubao.py 追问.md --chat https://www.doubao.com/chat/123456789

# 带图片/文件一起发
python3 ask_doubao.py 消息.md --file 参考图1.jpg --file 参考图2.jpg
```

输出：先打印一行 `CHAT: <对话链接>`，再打印 `SAVED: <存档路径>`，然后是豆包的完整回复。

| 参数 | 说明 |
|---|---|
| `--chat` | 继续这个对话（链接或数字 ID），不传就新开 |
| `--out` | 回复存到哪，默认 `~/Desktop/豆姐回复/时间.md` |
| `--file` | 附带的图片/文档，可写多次 |
| `--timeout` | 最多等多少秒，默认 900 |

## 退出码

| 码 | 意思 | 怎么办 |
|---|---|---|
| 0 | 成功 | — |
| 2 | 没登录 | `opencli doubao login --window foreground` 扫码 |
| 3 | 不是「对话」模式 | 在豆包输入框左下角切回「对话」 |
| 4 | 没发出去 | 重跑；还不行看 `opencli browser --session dbchat state` |
| 5 | 超时没写完 | 已写部分照样存了；加大 `--timeout`，或用 `--chat` 让它"继续" |

## 几条设计上的规矩

- **只用「对话」模式。** 脚本检测到是「工作」「图像生成」「帮我写作」等模式会直接停下报错，不会自己去切。
- **不读你的私人对话。** 只操作新开的或你点名的那一个，侧栏不碰。
- **发出去的内容等于给了字节。** 提示词、实现细节、成本、服务器配置、用户数据这类别发。

## 已知坑

- `opencli doubao ask` 遇到长文会报 *Failed to insert text into Doubao composer*，所以脚本改用粘贴事件（`ClipboardEvent`）整段塞进编辑器。
- 2026-11 豆包改版后输入框从 tiptap 换成了 `textarea[data-testid=chat_input_input]`，脚本两种都兼容。
- 同期改版后发送必须真实点击，窗口被挡住 opencli 会拒绝，所以脚本会先用 AppleScript 把豆包标签页切到最前面（仅限 macOS）。
- 豆包前端改版会打破选择器。页面结构变了就看 `ask_doubao.py` 里那几个 `data-testid`。

## License

MIT
