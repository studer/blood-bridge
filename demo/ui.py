"""Server-rendered mail pages shared by the human UI and the read-only browser."""
from html import escape
from time import localtime, strftime

from auth import ACCOUNTS

MAIL = {
    "alice@example.test": [
        ("Lantern project · design review", "Mina Roy", "The design review starts Thursday at 10:30 in Studio 4. Bring the two colour samples."),
        ("Night train booking", "Rail Desk", "Your cabin is reserved on the 21:08 departure. The booking reference is DEMO-42."),
        ("Lantern project · notes", "Nora Bell", "The prototype passed the reading test. Please check the contrast on the dark theme."),
    ],
    "bob@example.test": [
        ("Harbour survey", "Jon Park", "Meet at Pier 7 on Friday at 09:15. The research boat is called Oriole."),
        ("Ceramics workshop", "Studio West", "We have saved a wheel for Saturday afternoon. Clay and tools are provided."),
    ],
}


def page(content, notice=""):
    alert = f'<p role="alert">{escape(notice)}</p>' if notice else ""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Mail · Blood Bridge</title><style>
    *{{box-sizing:border-box}}body{{background:#0e1015;color:#f5f5fa;font:16px/1.55 system-ui;margin:0;color-scheme:dark}}
    main{{max-width:680px;margin:6vh auto;padding:24px}}header,nav,.bar{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
    header{{margin-bottom:32px;font-weight:650}}header b{{color:#fe8597}}small,.sender,label,p{{color:#b6bdce}}
    section,article{{border:1px solid #303443;background:#181b23;border-radius:20px;padding:clamp(18px,4vw,32px);margin:16px 0}}
    h1{{font-size:1.75rem;letter-spacing:-.04em;line-height:1.2;margin:0 0 12px}}p{{margin:8px 0 18px}}
    input,button{{font:inherit;border-radius:10px;padding:10px 14px}}
    input{{background:#0f1118;color:inherit;border:1px solid #404859;min-width:0}}
    input:not([type=checkbox]){{width:100%}}label{{display:block;margin:14px 0}}
    button{{background:#ff8da1;color:#1b0e15;font-weight:650;border:0;cursor:pointer}}
    .soft{{background:#303544;color:#f5f5fa}}button:hover{{filter:brightness(1.15)}}a{{color:#f6f6ff;text-decoration:none}}
    a:hover{{text-decoration:underline}}.message{{padding:18px 0;border-bottom:1px solid #303443}}
    .message a{{font-weight:650}}.sender{{font-size:.9rem}}.body{{margin-top:24px}}
    [role=alert],code{{color:#ffacb8}}.on{{color:#74e0bf}}.bar input{{flex:1}}
    </style><main><header><span><b>●</b> &nbsp; Blood Bridge &nbsp; / &nbsp; Mail</span><small>Local demo · 0.4</small></header>
    {alert}{content}</main></html>"""


def action(path, title):
    return f'<form method="post" action="/{path}"><button class="soft">{title}</button></form>'


def login(session):
    resume = action("resume", "Resume saved session with a code") if session.saved else ""
    hints = "<br>".join(f"{user} &nbsp; <code>{password}</code>" for user, password in ACCOUNTS.items())
    return f"""<section><h1>Sign in to Mail</h1><p>Use a sample account below. All messages are fictional.</p>
    <form method="post" action="/login" autocomplete="off">
    <label>Email<input type="email" name="account" value="alice@example.test" required></label>
    <label>Password<input type="password" name="password" required autocomplete="off"></label>
    <button>Get a sign-in code</button></form></section>{resume}
    <p>Demo accounts and passwords<br>{hints}</p>"""


def verify():
    return """<section><h1>Check your terminal</h1><p>Enter the six-digit code printed by the local mail app. It expires in 90 seconds.</p>
    <form method="post" action="/verify"><label>Sign-in code<input name="code" inputmode="numeric" pattern="[0-9]{6}" required autofocus></label>
    <nav><button>Verify code</button><a href="/">Start over</a></nav></form></section>"""


def controls(session):
    until = strftime("%H:%M", localtime(session.until))
    if session.token:
        detail = "Saved in Keychain" if session.saved else "In memory"
        status = f'<nav><span class="on">Connected · Read only</span>{action("revoke", "Revoke access")}</nav><small>{detail} · Expires at {until}</small>'
    else:
        status = f"""<form method="post" action="/connect"><b>Allow Blood Bridge to search and read this inbox?</b>
        <p>Local demo clients can share results with their AI provider. Access ends at {until} or when you sign out.</p>
        <label><input type="checkbox" name="remember"> Allow resume via macOS Keychain until {until}</label>
        <button>Connect Blood Bridge</button></form>"""
    return f'<nav><a href="/inbox">{session.account}</a>{action("logout", "Sign out")}</nav><section>{status}</section>'


def mailbox(account, path, query):
    messages = MAIL[account]
    if path == "/inbox":
        rows = "".join(f'<div class="message"><a href="/messages/{i}">{escape(title)}</a><div class="sender">{escape(sender)}</div></div>'
                       for i, (title, sender, body) in enumerate(messages, 1)
                       if query.casefold() in " ".join((title, sender, body)).casefold())
        rows = rows or '<div class="message">No matching messages.</div>'
        return f"""<section><h1>Inbox</h1><form class="bar" action="/inbox">
        <input name="q" aria-label="Search mail" placeholder="Search mail" value="{escape(query)}"><button>Search</button></form>{rows}</section>"""
    for i, (title, sender, body) in enumerate(messages, 1):
        if path == f"/messages/{i}":
            return f'<a href="/inbox">← Inbox</a><article><h1>{escape(title)}</h1><div class="sender">{escape(sender)}</div><div class="body">{escape(body)}</div></article>'
    return None
