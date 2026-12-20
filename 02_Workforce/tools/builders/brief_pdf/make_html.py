"""Make the one-page HTML of the lawyer brief from its Markdown.

Usage: python3 -I make_html.py <brief.md> <out.html>
Only the part after the first '---' line is the page; the HQ header above it stays out.
"""
import base64
import html
import re
import sys

import os
# The HQ's own fonts: this file lives in <HQ>/02_Workforce/tools/builders/brief_pdf/ (since Thu Dec 17, 2026, for the
# follow-through after a Change on a decision card; restored from the Dec 14 brief's build).
FONTS = os.path.join(os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', '..', '..')), 'Interface', 'fonts') + '/'


def font(name):
    with open(FONTS + name, 'rb') as f:
        return base64.b64encode(f.read()).decode('ascii')


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    # keep dates and amounts on one line
    s = re.sub(r'\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d)', '\\1\u00a0\\2', s)
    s = re.sub(r'\b(\d+) (days|hours|weeks)\b', '\\1\u00a0\\2', s)
    return s


def nowidow(t):
    """Join the last two words, so no line holds a single word."""
    return re.sub(r' ([^ <>]+)$', '\u00a0\\1', t)


def convert(md):
    out, lst = [], None
    after_h1 = False

    def close():
        nonlocal lst
        if lst:
            out.append('</%s>' % lst)
            lst = None

    for line in md.split('\n'):
        if not line.strip():
            close()
            continue
        if line.startswith('# '):
            close()
            out.append('<h1>%s</h1>' % inline(line[2:]))
            after_h1 = True
            continue
        if line.startswith('## '):
            close()
            out.append('<h2>%s</h2>' % inline(line[3:]))
            after_h1 = False
            continue
        m = re.match(r'(\d+)\. (.*)', line)
        if line.startswith('- ') or m:
            kind = 'ol' if m else 'ul'
            if lst != kind:
                close()
                out.append('<%s>' % kind)
                lst = kind
            out.append('<li>%s</li>' % nowidow(inline(m.group(2) if m else line[2:])))
            continue
        close()
        if after_h1 and line.startswith('**') and line.endswith('**'):
            out.append('<p class="meta">%s</p>' % inline(line[2:-2]))
        else:
            out.append('<p>%s</p>' % nowidow(inline(line)))
        after_h1 = False
    close()
    return '\n'.join(out)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    md = open(src, encoding='utf-8').read()
    page = md.split('\n---\n', 1)[1].strip('\n')
    body = convert(page)
    title = re.search(r'^# (.+)$', page, re.M).group(1)
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
@font-face {{ font-family: 'Archivo'; src: url(data:font/woff2;base64,{font('archivo-variable.woff2')}) format('woff2'); font-weight: 100 900; }}
@font-face {{ font-family: 'Newsreader'; src: url(data:font/woff2;base64,{font('newsreader-variable.woff2')}) format('woff2'); font-weight: 200 800; }}
@page {{ size: 612px 792px; margin: 0; }}
html, body {{ margin: 0; padding: 0; background: #fff; }}
body {{ width: 612px; color: #17191c; font-family: 'Newsreader', Georgia, serif; font-size: 10.8px; line-height: 1.37; -webkit-font-smoothing: antialiased; }}
.page {{ box-sizing: border-box; width: 612px; padding: 38px 50px 30px; }}
h1 {{ font-family: 'Archivo', 'Helvetica Neue', sans-serif; font-weight: 700; font-size: 18px; letter-spacing: -0.01em; margin: 0 0 4px; }}
p.meta {{ font-family: 'Archivo', 'Helvetica Neue', sans-serif; font-size: 8.6px; color: #4a4f55; margin: 0 0 8px; padding-bottom: 8px; border-bottom: 1px solid #c9ccd0; }}
p.meta strong {{ font-weight: 500; }}
h2 {{ font-family: 'Archivo', 'Helvetica Neue', sans-serif; font-weight: 700; font-size: 9.2px; letter-spacing: 0.07em; text-transform: uppercase; color: #2b3036; margin: 9px 0 3px; }}
p {{ margin: 0 0 4px; }}
ul, ol {{ margin: 0 0 4px; padding-left: 15px; }}
li {{ margin: 0 0 3px; padding-left: 1px; }}
strong {{ font-weight: 650; }}
</style>
</head>
<body>
<div class="page">
{body}
</div>
</body>
</html>
"""
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(doc)
    print('wrote', dst, len(doc), 'bytes;', len(re.findall(r'\w+', re.sub('<[^>]+>', ' ', body))), 'words on the page')


main()
