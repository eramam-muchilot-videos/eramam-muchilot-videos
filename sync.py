"""Builds the video wall from a public Google Drive folder.

For each video in the folder it makes three small files, so the wall opens fast on phones:
a still picture, a short silent clip that plays on the wall, and a 720p copy to watch.
Finished files stay in media/ (kept between runs), so only new videos take time.
The result goes to public/, which the workflow publishes.
"""
import html, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

FOLDER = os.environ['FOLDER']
SITE = os.environ.get('SITE', '')
ALWAYS = os.environ.get('ALWAYS') == 'true'
MEDIA, PUBLIC = Path('media'), Path('public')
LONGEST = 15 * 60          # seconds; longer videos are played from Google Drive instead
ROOM = 900 * 1024 * 1024   # GitHub Pages allows 1 GB for the whole site


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=60)


def caption(name):
    """The file's name without its ending. Names given by phones and WhatsApp say nothing, so they are left out."""
    n = re.sub(r'\.[a-z0-9]{2,4}$', '', name, flags=re.I).replace('_', ' ').strip()
    auto = r'(vid|img|mov|pxl|dji|gopr|mvi|dsc|whatsapp video|video|screen ?record\w*|\d)[\s\d\-.:()at]*(wa\d+|[ap]m|~\d+)?[\s\d()]*'
    return '' if re.fullmatch(auto, n, flags=re.I) else n


def folder():
    page = get(f'https://drive.google.com/embeddedfolderview?id={FOLDER}').read().decode()
    if 'flip-entries' not in page:
        sys.exit('Could not read the Drive folder. Is it shared as "Anyone with the link"?')
    found = re.findall(r'id="entry-([\w-]+)".*?/type/([\w./+-]+)".*?flip-entry-title">(.*?)</div>', page, flags=re.S)
    return [(i, html.unescape(name)) for i, kind, name in found if kind.startswith('video/')]


def published():
    try:
        return json.load(get(f'{SITE}videos.json?t={int(time.time())}'))
    except Exception:
        return []


def ffmpeg(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', *map(str, args)], check=True)


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height:format=duration', '-of', 'json', str(path)],
                         check=True, capture_output=True, text=True).stdout
    d = json.loads(out)
    return d['streams'][0]['width'], d['streams'][0]['height'], float(d['format']['duration'])


def prepare(vid):
    """Makes the files for one video and returns its {w, h, full}. Quick when they exist already."""
    info = MEDIA / f'{vid}.json'
    if info.exists():
        return json.loads(info.read_text())
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'source'
        with get(f'https://drive.usercontent.google.com/download?id={vid}&export=download&confirm=t') as r, open(src, 'wb') as f:
            if 'text/html' in r.headers.get('Content-Type', ''):
                raise RuntimeError('Google Drive did not give the file')
            shutil.copyfileobj(r, f)
        length = probe(src)[2]
        small = lambda px: f"scale='if(gt(iw,ih),-2,min({px},iw))':'if(gt(iw,ih),min({px},ih),-2)',format=yuv420p"
        x264 = ['-c:v', 'libx264', '-movflags', '+faststart', '-map_metadata', '-1']
        clip, still, full = (Path(tmp) / n for n in ('clip.mp4', 'still.jpg', 'full.mp4'))
        start = min(length * .15, 20)
        ffmpeg('-ss', start, '-t', 6, '-i', src, '-an', '-vf', small(360) + ',fps=24', *x264, '-preset', 'slow', '-crf', 30, clip)
        ffmpeg('-i', clip, '-frames:v', 1, '-q:v', 5, still)
        w, h, _ = probe(clip)
        has_full = length <= LONGEST
        if has_full:
            ffmpeg('-i', src, '-map', '0:v:0', '-map', '0:a:0?', '-vf', small(720), *x264, '-preset', 'fast', '-crf', 25,
                   '-maxrate', '2500k', '-bufsize', '5000k', '-c:a', 'aac', '-b:a', '96k', '-ac', 2, full)
            shutil.move(full, MEDIA / f'{vid}.mp4')
        shutil.move(clip, MEDIA / f'{vid}-clip.mp4')
        shutil.move(still, MEDIA / f'{vid}.jpg')
    result = {'w': w, 'h': h, 'full': has_full}
    info.write_text(json.dumps(result))
    return result


def main():
    MEDIA.mkdir(exist_ok=True)
    before = published()
    since = {v['id']: v['added'] for v in before}
    listed = folder()
    videos, now = [], int(time.time())
    for vid, name in listed:
        print('Video:', name, flush=True)
        entry = {'id': vid, 'name': caption(name), 'added': since.get(vid, now), 'w': 16, 'h': 9, 'clip': False, 'full': False}
        try:
            entry.update(prepare(vid), clip=True)
        except Exception as e:   # one bad file must not stop the others; it is tried again next time
            print('  not ready:', e, flush=True)
        videos.append(entry)
    videos.sort(key=lambda v: -v['added'])   # newest first

    for old in MEDIA.iterdir():              # videos taken out of the folder
        if not any(old.name.startswith(v['id']) for v in videos):
            old.unlink()

    shutil.rmtree(PUBLIC, ignore_errors=True)
    (PUBLIC / 'media').mkdir(parents=True)
    used = 0
    for v in videos:
        for f in ([f"{v['id']}.jpg", f"{v['id']}-clip.mp4"] if v['clip'] else []):
            shutil.copy(MEDIA / f, PUBLIC / 'media'); used += (MEDIA / f).stat().st_size
    for v in videos:
        if v['full']:
            f = MEDIA / f"{v['id']}.mp4"
            if used + f.stat().st_size > ROOM:
                v['full'] = False            # no room left: plays from Google Drive
            else:
                shutil.copy(f, PUBLIC / 'media'); used += f.stat().st_size

    data = json.dumps(videos, ensure_ascii=False).replace('<', '\\u003c')
    (PUBLIC / 'videos.json').write_text(data)
    page = Path('index.html').read_text()
    (PUBLIC / 'index.html').write_text(page.replace('/*VIDEOS*/[]', data, 1))
    for f in ('logo.webp', 'icon.png', 'share.jpg'):
        shutil.copy(f, PUBLIC)

    changed = ALWAYS or videos != before
    print(f'{len(videos)} videos, {used / 1e6:.1f} MB,', 'publishing' if changed else 'nothing new')
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f'changed={str(changed).lower()}\n')


main()
