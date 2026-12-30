"""Builds the video walls from a public Google Drive folder and the folders inside it.

For each video in the folder it makes three small files, so the wall opens fast on phones:
a still picture, a short silent clip that plays on the wall, and a 720p copy to watch.
Finished files stay in media/ (kept between runs), so only new videos take time.
The result goes to public/, which the workflow publishes.
"""
import hashlib, html, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata, urllib.request
from pathlib import Path

FOLDER = os.environ['FOLDER']
SITE = os.environ.get('SITE', '')
KEY = os.environ.get('DRIVE_KEY', '').strip()   # optional; the pages then show new videos at once
ALWAYS = os.environ.get('ALWAYS') == 'true'
MEDIA, PUBLIC = Path('media'), Path('public')
LONGEST = 15 * 60          # seconds; longer videos are played from Google Drive instead
QUICK = 2 * 60             # seconds; a longer new video is shown first and gets its fast copy in the next update
PATIENCE = 4 * 60          # seconds of work on new videos before the wall is published
STARTED = time.time()
ROOM = 900 * 1024 * 1024   # GitHub Pages allows 1 GB for the whole site

# PRINTED IN THE SOUVENIR BOOK: never change or remove an address (the part on the left).
# Each one has a page for ever, even while its Drive folder is empty or missing.
# On the right is the folder's name in Google Drive, which is also the page's heading.
# Any other folder made inside the Drive folder gets a page by itself: see own_address().
SECTIONS = {
    'udayasthamanam': 'ഉദയസ്തമാനം',
    'bhagavathi': 'എരമം ശ്രീ പുല്ലൂര് മുച്ചിലോട്ട് ഭഗവതി',
    'karthika-pooram': 'കാർത്തിക പൂരം',
    'nattezhunnallath': 'നാട്ടെഴുന്നള്ളത്ത്',
    'day-1': 'പെരുങ്കളിയാട്ടം ഒന്നാം ദിവസം',
    'day-2': 'പെരുങ്കളിയാട്ടം രണ്ടാം ദിവസം',
    'day-3': 'പെരുങ്കളിയാട്ടം മൂന്നാം ദിവസം',
    'day-4': 'പെരുങ്കളിയാട്ടം നാലാം ദിവസം',
    'vadakke-vathil': 'വടക്കേ വാതിൽ',
}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=60)


def caption(name):
    """The file's name without its ending. Names given by phones and WhatsApp say nothing, so they are left out."""
    n = re.sub(r'\.[a-z0-9]{2,4}$', '', name, flags=re.I).replace('_', ' ').strip()
    auto = r'(vid|img|mov|pxl|dji|gopr|mvi|dsc|whatsapp video|video|screen ?record\w*|\d)[\s\d\-.:()at]*(wa\d+|[ap]m|~\d+)?[\s\d()]*'
    return '' if re.fullmatch(auto, n, flags=re.I) else n


def plain(name):
    """A folder's name for comparing: Malayalam can be typed in more than one way that looks the same."""
    n = unicodedata.normalize('NFC', name)
    for old, new in {'ണ്': 'ൺ', 'ന്': 'ൻ', 'ര്': 'ർ', 'ല്': 'ൽ', 'ള്': 'ൾ'}.items():
        n = n.replace(old + '\u200d', new)
    return re.sub(r'[\s\u200b-\u200d.\-_]', '', n).lower()


def folder(fid):
    """The videos and the folders in a Drive folder, each as [(id, name)]."""
    page = get(f'https://drive.google.com/embeddedfolderview?id={fid}').read().decode()
    if 'flip-entries' not in page:
        raise RuntimeError('Could not read the Drive folder. Is it shared as "Anyone with the link"?')
    videos, folders = [], []
    for part in page.split('id="entry-')[1:]:
        fid = re.match(r'[\w-]+', part)[0]
        name = html.unescape(re.search(r'flip-entry-title">(.*?)</div>', part, flags=re.S)[1]).strip()
        if '/drive/folders/' in part or 'vnd.google-apps.folder' in part:
            folders.append((fid, name))
        elif '/type/video/' in part:
            videos.append((fid, name))
    return videos, folders


def own_address(fid):
    """The address of a folder that is not in SECTIONS. It comes from the folder's id, so renaming the folder keeps it."""
    return 'folder-' + hashlib.sha256(fid.encode()).hexdigest()[:8]


def published():
    """What the last run published: {address: {'folder': id, 'videos': [...]}}."""
    try:
        return json.load(get(f'{SITE}state.json?t={int(time.time())}'))
    except Exception:
        return {}


def ffmpeg(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', *map(str, args)], check=True)


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height:format=duration', '-of', 'json', str(path)],
                         check=True, capture_output=True, text=True).stdout
    d = json.loads(out)
    return d['streams'][0]['width'], d['streams'][0]['height'], float(d['format']['duration'])


def prepare(vid, new):
    """Makes the files for one video and returns its {w, h}. Quick when they exist already.
    A new video must be on the wall soon, so its slow work waits; it plays from Google Drive until then."""
    info = MEDIA / f'{vid}.json'
    done = json.loads(info.read_text()) if info.exists() else None
    if done and (new or not done.get('later')):
        return {'w': done['w'], 'h': done['h']}
    if new and time.time() - STARTED > PATIENCE:
        raise RuntimeError('its fast copy is made in the next update')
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
        later = has_full and new and (length > QUICK or time.time() - STARTED > PATIENCE)
        if has_full and not later:
            ffmpeg('-i', src, '-map', '0:v:0', '-map', '0:a:0?', '-vf', small(720), *x264, '-preset', 'fast', '-crf', 25,
                   '-maxrate', '2500k', '-bufsize', '5000k', '-c:a', 'aac', '-b:a', '96k', '-ac', 2, full)
            shutil.move(full, MEDIA / f'{vid}.mp4')
        shutil.move(clip, MEDIA / f'{vid}-clip.mp4')
        shutil.move(still, MEDIA / f'{vid}.jpg')
    info.write_text(json.dumps({'w': w, 'h': h, 'full': has_full, 'later': later}))
    return {'w': w, 'h': h}


def wall(listed, since):
    videos, now = [], int(time.time())
    for vid, name in listed:
        print('  video:', name, flush=True)
        entry = {'id': vid, 'name': caption(name), 'added': since.get(vid, now), 'w': 16, 'h': 9, 'clip': False, 'full': False}
        try:
            entry.update(prepare(vid, vid not in since), clip=True)
        except Exception as e:   # one bad file must not stop the others; it is tried again next time
            print('    not ready:', e, flush=True)
        videos.append(entry)
    return sorted(videos, key=lambda v: -v['added'])   # newest first


def main():
    MEDIA.mkdir(exist_ok=True)
    before = published()
    since = {v['id']: v['added'] for s in before.values() for v in s['videos']}

    listed, inside = folder(FOLDER)          # if this fails the run stops and the site stays as it is
    print('Main wall', flush=True)
    state = {'': {'folder': FOLDER, 'videos': wall(listed, since)}}
    in_drive = dict(inside)
    named = {plain(name): fid for fid, name in inside}
    walls = []                               # (address, folder id, heading), in the order of the headings
    for address, name in SECTIONS.items():
        fid = named.get(plain(name)) or before.get(address, {}).get('folder')   # a renamed folder is still found by its id
        walls.append((address, fid, in_drive.get(fid) or name))
    taken = {fid for _, fid, _ in walls}
    for fid, name in sorted(inside, key=lambda f: f[1]):
        if fid not in taken:
            walls.append((own_address(fid), fid, name))
    listed_now = {a for a, _, _ in walls}
    for address, s in before.items():        # a page that was online once stays, as its address may be printed
        if address and address not in listed_now:
            walls.append((address, s['folder'], s.get('name', '')))
    for address, fid, name in walls:
        last = {'videos': [], **before.get(address, {}), 'folder': fid, 'name': name}
        print(address, name, '' if fid else '(no Drive folder yet)', flush=True)
        try:
            gone = address not in SECTIONS and fid not in in_drive   # deleted, or moved out of the Drive folder
            state[address] = {'folder': fid, 'name': name, 'videos': wall(folder(fid)[0], since) if fid and not gone else []}
        except Exception as e:               # a folder that cannot be read now keeps its last videos
            print('  kept as it was:', e, flush=True)
            state[address] = last
    # The main wall shows every video: those beside the folders and those inside them.
    everything = {v['id']: dict(v, wall=s.get('name', '')) for s in state.values() for v in s['videos']}
    state['']['videos'] = sorted(everything.values(), key=lambda v: -v['added'])

    every = {v['id'] for s in state.values() for v in s['videos']}
    for old in MEDIA.iterdir():              # videos taken out of the folders
        if not any(old.name.startswith(vid) for vid in every):
            old.unlink()

    shutil.rmtree(PUBLIC, ignore_errors=True)
    (PUBLIC / 'media').mkdir(parents=True)
    used = 0

    def add(name):
        nonlocal used
        if (PUBLIC / 'media' / name).exists():
            return True
        size = (MEDIA / name).stat().st_size
        if used + size > ROOM:
            return False
        shutil.copy(MEDIA / name, PUBLIC / 'media')
        used += size
        return True

    entries = sorted((v for s in state.values() for v in s['videos']), key=lambda v: -v['added'])
    for v in entries:
        v['clip'] = (MEDIA / f"{v['id']}-clip.mp4").exists() and add(f"{v['id']}.jpg") and add(f"{v['id']}-clip.mp4")
    for v in entries:                        # without room left, a video plays from Google Drive
        v['full'] = (MEDIA / f"{v['id']}.mp4").exists() and add(f"{v['id']}.mp4")

    dump = lambda x: json.dumps(x, ensure_ascii=False).replace('<', '\\u003c')
    (PUBLIC / 'state.json').write_text(dump(state))
    links = [{'to': a, 'name': n, 'folder': f} for a, f, n in walls if f in in_drive]
    template = Path('index.html').read_text()
    for address, s in state.items():
        page = template.replace('/*VIDEOS*/[]', dump(s['videos']), 1)
        if re.fullmatch(r'[\w-]{30,60}', KEY) and s['folder']:
            page = page.replace('/*LIVE*/null', dump({'key': KEY, 'folder': s['folder']}), 1)
        if address:
            page = page.replace('<base href="./">', '<base href="../">', 1).replace("/*ADDRESS*/''", f"'{address}'", 1)
            page = page.replace('പെരുങ്കളിയാട്ടം വീഡിയോകൾ</span>', html.escape(s['name']) + '</span>', 1)
            page = page.replace('<title>വീഡിയോകൾ', '<title>' + html.escape(s['name']), 1)
        page = page.replace('/*LINKS*/[]', dump(links), 1)
        (PUBLIC / address).mkdir(exist_ok=True)
        (PUBLIC / address / 'index.html').write_text(page)
    for f in ('logo.webp', 'icon.png', 'share.jpg'):
        shutil.copy(f, PUBLIC)

    changed = ALWAYS or state != before
    print('Google key:', 'in use' if re.fullmatch(r'[\w-]{30,60}', KEY) else 'looks wrong, not used' if KEY else 'none')
    print(f'{len(every)} videos, {used / 1e6:.1f} MB,', 'publishing' if changed else 'nothing new')
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f'changed={str(changed).lower()}\n')


main()
