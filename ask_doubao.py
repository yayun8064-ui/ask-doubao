#!/usr/bin/env python3
"""让豆姐来：用豆包网页版（对话模式）发一条消息，等它写完，把回复打印出来并存成文件。

用法：
  python3 ask_doubao.py 消息文件.md                 # 新开一个对话发
  python3 ask_doubao.py - < 消息.md                 # 从标准输入读
  python3 ask_doubao.py 消息.md --chat <对话链接或ID> # 接着某个对话继续聊（追问、让它改稿）
  python3 ask_doubao.py 消息.md --file 图1.jpg --file 图2.jpg   # 带图片/文件一起发
  可选：--out 回复.md（默认存到 ~/Desktop/豆姐回复/时间.md）  --timeout 900（秒）

结果：标准输出先打印一行 CHAT: <对话链接>，再打印豆包的完整回复。
退出码：0 成功；2 没登录；3 不是对话模式；4 发送失败；5 等太久没写完（已写的部分照样存）。
"""
import argparse, json, os, re, subprocess, sys, time
from datetime import datetime

SESSION = 'dbchat'          # 专用浏览器会话，和其它 opencli 会话互不干扰
HOME = 'https://www.doubao.com/chat/'
NOISE = re.compile(r'update avail|Run: npm|Download:', re.I)


def cli(*args, timeout=90):
    r = subprocess.run(['opencli', 'browser', '--session', SESSION, *args], capture_output=True, text=True, timeout=timeout)
    out = '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not NOISE.search(l))
    return out


def js(code, timeout=90):
    out = cli('eval', code, timeout=timeout)
    for line in out.splitlines():
        if line.startswith('{'):
            d = json.loads(line)
            if d.get('ok'):
                return d.get('data')
            raise RuntimeError(d.get('error'))
    raise RuntimeError('eval 没返回：' + out[:300])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('msg', help='消息文件路径，或 - 表示标准输入')
    ap.add_argument('--chat', help='继续这个对话（链接或数字 ID），不传就新开对话')
    ap.add_argument('--out', help='回复存到哪')
    ap.add_argument('--timeout', type=int, default=900)
    ap.add_argument('--file', action='append', default=[], help='附带的图片/文档，可写多次（png/jpg/webp/pdf/docx/xlsx/md 等）')
    a = ap.parse_args()
    text = sys.stdin.read() if a.msg == '-' else open(os.path.expanduser(a.msg), encoding='utf-8').read()
    text = text.strip()
    if not text:
        sys.exit('消息是空的')

    # 1. 打开新对话或指定对话
    url = HOME
    if a.chat:
        cid = re.search(r'(\d{6,})', a.chat)
        url = HOME + cid.group(1) if cid else a.chat
    cli('open', url)
    for _ in range(30):
        time.sleep(1)
        try:
            if js("!!document.querySelector('.tiptap.ProseMirror')"):
                break
        except Exception:
            pass
    else:
        sys.stderr.write('豆包页面没打开输入框，可能没登录。先跑：opencli doubao login --window foreground\n'); sys.exit(2)

    # 2. 必须是「对话」模式（硬要求）；不是就停，别自己乱切
    mode = js("(function(){var c=document.querySelector('[data-testid=chat_input_action_mode]');return c?c.innerText.trim():''})()")
    if mode and mode != '对话':
        sys.stderr.write('现在是「%s」模式，不是「对话」。请在豆包输入框左下角切回「对话」再来。\n' % mode); sys.exit(3)

    # 2.5 附件：base64 分块塞进页面 → 拼回 File → 一次性赋给 input[type=file]，等卡片都传完
    if a.file:
        import base64, mimetypes
        js("window.__dj=[];0")
        for path in a.file:
            path = os.path.expanduser(path)
            data = base64.b64encode(open(path, 'rb').read()).decode()
            mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
            js("window.__dj.push({n:%s,t:%s,d:''});0" % (json.dumps(os.path.basename(path), ensure_ascii=False), json.dumps(mime)))
            for i in range(0, len(data), 150000):
                js("window.__dj[window.__dj.length-1].d+='%s';0" % data[i:i + 150000])
        r = js("(function(){var dt=new DataTransfer();window.__dj.forEach(function(o){var b=atob(o.d);var u=new Uint8Array(b.length);for(var i=0;i<b.length;i++)u[i]=b.charCodeAt(i);dt.items.add(new File([u],o.n,{type:o.t}))});"
               "var inp=document.querySelector('input[type=file]');if(!inp)return 'no input';inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));window.__dj=[];return 'ok '+dt.files.length})()")
        if not str(r).startswith('ok'):
            sys.stderr.write('附件没塞进去：%s\n' % r); sys.exit(4)
        busy = ("(function(){var a=document.querySelector('[data-testid=attachment_area]');if(!a)return -1;"
                "var c=a.querySelectorAll('[data-testid^=attachment-][data-testid$=card]').length;"
                "var b=a.querySelectorAll('[class*=loading],[class*=progress],[class*=spin],[class*=uploading]').length;return b?-c-1000:c})()")
        for _ in range(90):
            time.sleep(1)
            c = js(busy)
            if isinstance(c, int) and c >= len(a.file):
                break
        else:
            sys.stderr.write('附件 90 秒还没传完（%s）\n' % c); sys.exit(4)
        time.sleep(2)

    # 3. 记下发之前已有几条回复，再把整段文字「粘贴」进编辑器（直接打字会把换行当回车发出去）
    before = js("document.querySelectorAll('[data-testid=receive_message]').length")
    # 2026-11 豆包改版：输入框变成 textarea[data-testid=chat_input_input]，有就直接写值；没有再走老的 tiptap 粘贴
    n = js("(function(){var t=%s;var ta=document.querySelector('textarea[data-testid=chat_input_input]');"
           "if(ta&&ta.offsetParent){ta.focus();ta.select();document.execCommand('insertText',false,t);return ta.value.length}"
           "var el=document.querySelector('.tiptap.ProseMirror');el.focus();var dt=new DataTransfer();dt.setData('text/plain',t);"
           "el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));return el.innerText.length})()" % json.dumps(text, ensure_ascii=False))
    if not n or n < min(len(text), 20) * 0.5:
        sys.stderr.write('文字没塞进豆包输入框（%s 字）\n' % n); sys.exit(4)

    # 4. 点发送。2026-11 改版后发送要真实点击，窗口被挡住时 opencli 会拒绝，所以先把豆包标签页切到最前面
    subprocess.run(['osascript', '-e', 'tell application "Google Chrome"\nrepeat with w in windows\nset i to 0\nrepeat with t in tabs of w\nset i to i + 1\nif URL of t starts with "https://www.doubao.com/chat" then\nset active tab index of w to i\nset index of w to 1\nreturn\nend if\nend repeat\nend repeat\nend tell'], capture_output=True, text=True)
    time.sleep(1)
    subprocess.run(['opencli', 'browser', '--session', SESSION, '--window', 'foreground', 'click', '[data-testid=chat_input_send_button]'], capture_output=True, text=True, timeout=90)
    time.sleep(3)
    left = js("(function(){var ta=document.querySelector('textarea[data-testid=chat_input_input]');if(ta&&ta.offsetParent)return ta.value.trim().length;var el=document.querySelector('.tiptap.ProseMirror');return el?el.innerText.trim().length:0})()")
    if left > 5:
        sys.stderr.write('点了发送但输入框里还有字，没发出去\n'); sys.exit(4)

    # 5. 等它写完：最新一条回复的字数连续 3 次（约 15 秒）不变、且没有停止按钮
    probe = ("(function(){var m=document.querySelectorAll('[data-testid=receive_message]');"
             "var stop=!!document.querySelector('[data-testid=chat_input_local_break_button],[aria-label*=停止]');"
             "return JSON.stringify({n:m.length,len:m.length?m[m.length-1].innerText.length:0,stop:stop,url:location.href})})()")
    t0, prev, same, info = time.time(), -1, 0, {}
    while time.time() - t0 < a.timeout:
        time.sleep(5)
        try:
            info = json.loads(js(probe))
        except Exception:
            continue
        if info['n'] > before and info['len'] > 0 and not info['stop'] and info['len'] == prev:
            same += 1
            if same >= 3:
                break
        else:
            same = 0
        prev = info['len']
    done = same >= 3

    # 6. 取回复全文、存文件
    # 只取正文块（message_text_content），避开回复下面的"免费"、时间这类界面字
    reply = js("(function(){var m=document.querySelectorAll('[data-testid=receive_message]');if(!m.length)return '';var e=m[m.length-1];var b=e.querySelectorAll('[data-testid=message_text_content]');return b.length?[].map.call(b,function(x){return x.innerText}).join('\\n\\n'):e.innerText})()")
    reply = '\n'.join(l for l in reply.splitlines() if l.strip() not in ('表格', '复制', '下载'))
    chat = info.get('url') or js('location.href')
    out = a.out or os.path.expanduser('~/Desktop/豆姐回复/%s.md' % datetime.now().strftime('%m%d-%H%M%S'))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('<!-- 豆包对话：%s -->\n\n## 发出去的\n\n%s\n\n## 豆包回复\n\n%s\n' % (chat, text, reply))
    print('CHAT:', chat)
    print('SAVED:', out)
    print(reply)
    if not done:
        sys.stderr.write('等了 %d 秒豆包还没写完，先存了已有的部分\n' % a.timeout); sys.exit(5)


if __name__ == '__main__':
    main()
