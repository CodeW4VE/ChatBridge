import hashlib
import os
import re
import tempfile
from io import BytesIO
from typing import Optional

from PIL import Image
import requests

try:
    import imgbbpy
except ImportError:  # imgbb is optional now, see get_avatar_url
    imgbbpy = None

BODY_URL = "https://mc-heads.net/body/{}"
HEAD_URL = "https://mc-heads.net/head/{}/128"
MOJANG_UUID_URL = "https://api.mojang.com/users/profiles/minecraft/{}"
# any name nobody can own (over 16 chars), used to learn what the default skin looks like
_DEFAULT_SKIN_PROBE = "aaaaaaaaaaaaaaaaaa"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9_.-]")
_uuid_cache = {}
_default_skin_digest = None


def _fetch(url) -> bytes:
    return requests.get(url, timeout=15).content


def _resolve_uuid(mc_name: str) -> Optional[str]:
    """
    mc-heads keeps its own name -> uuid cache, and when it fails to fill it (Mojang
    rate limits it) it quietly serves the default skin instead of an error. Asking
    it by uuid skips that lookup entirely.
    """
    if mc_name not in _uuid_cache:
        uuid = None
        try:
            response = requests.get(MOJANG_UUID_URL.format(mc_name), timeout=10)
            if response.status_code == 200:
                uuid = response.json().get('id')
        except Exception:
            pass
        _uuid_cache[mc_name] = uuid
    return _uuid_cache[mc_name]


def _is_default_skin(img_data: bytes) -> bool:
    global _default_skin_digest
    if _default_skin_digest is None:
        try:
            _default_skin_digest = hashlib.md5(_fetch(BODY_URL.format(_DEFAULT_SKIN_PROBE))).hexdigest()
        except Exception:
            return False
    return hashlib.md5(img_data).hexdigest() == _default_skin_digest


def create_image(skin_url) -> Image:
    return crop_bust(_fetch(skin_url))


def crop_bust(img_data: bytes) -> Image:
    image = Image.open(BytesIO(img_data)) # should be size 180x432

    background_image = Image.new('RGBA', (240, 492), color=(0,0,0,0))

    # Calculate the position to paste the overlay image in the center of the background image
    x_position = (background_image.width - image.width) // 2
    y_position = (background_image.height - image.height) // 2

    # Paste the overlay image on the center of the background image
    background_image.paste(image, (x_position, y_position))

    # Crop the top part to get a 200x200 image
    cropped_image = background_image.crop((0, 0, 240, 240))
    return cropped_image


def _save_locally(img, mc_name: str, avatar_dir: str, avatar_base_url: str) -> str:
    safe = _SAFE_NAME.sub('_', mc_name)
    os.makedirs(avatar_dir, exist_ok=True)
    path = os.path.join(avatar_dir, safe + '.png')
    fd, tmp = tempfile.mkstemp(suffix='.png', dir=avatar_dir)  # same fs, so replace is atomic
    os.close(fd)
    img.save(tmp)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)  # a web server never gets to serve a half written file
    # the query string makes Discord pick up a new skin instead of its cached copy
    return '{}/{}.png?v={}'.format(avatar_base_url.rstrip('/'), safe, int(os.path.getmtime(path)))


def _upload_to_imgbb(img, mc_name: str, imgbb_key: str) -> str:
    fd, path = tempfile.mkstemp(suffix='.png')  # unique name, this may run in worker threads
    os.close(fd)
    try:
        img.save(path)
        client = imgbbpy.SyncClient(imgbb_key)
        return client.upload(file=path, name=mc_name).url
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def get_avatar_url(mc_name, imgbb_key=None, avatar_dir=None, avatar_base_url=None) -> Optional[str]:
    """
    Return an url with the bust shot of mc_name, or None if it could not be produced.

    Two ways to host it:
      * avatar_dir + avatar_base_url: write the png yourself and let your own web server
        serve it. Preferred, there is no upload quota to run into.
      * imgbb_key: upload it to imgbb. The free key is rate limited, and once it starts
        answering "Rate limit reached" no new player gets an avatar until it resets.

    Returns None instead of raising, so the caller can fall back without dropping the
    message and without caching a broken url. It also returns None when the render came
    back as the default skin without us knowing the player's uuid, since that means
    mc-heads failed the name lookup rather than the player really using Steve.
    """
    try:
        uuid = _resolve_uuid(mc_name)
        img_data = _fetch(BODY_URL.format(uuid or mc_name))
        if uuid is None and _is_default_skin(img_data):
            return None
        img = crop_bust(img_data)
        if avatar_dir and avatar_base_url:
            return _save_locally(img, mc_name, avatar_dir, avatar_base_url)
        if imgbb_key and imgbbpy is not None:
            return _upload_to_imgbb(img, mc_name, imgbb_key)
    except Exception:
        pass
    return None


def get_fallback_avatar_url(mc_name) -> str:
    """Plain head render. Not the bust shot, but still a head and not a whole body."""
    return HEAD_URL.format(_resolve_uuid(mc_name) or mc_name)
