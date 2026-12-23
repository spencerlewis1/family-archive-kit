"""Prepare a photograph for the archive: make it small enough, and remove hidden data.

Phone photographs carry hidden details, often including the exact place they were taken (a home address,
in effect). Everything hidden is removed; only the "which way up" marker is kept.

Large photographs are made smaller with whatever the computer already has: Pillow if installed, `sips` on
a Mac, PowerShell on Windows, or ImageMagick. Nothing is installed. Originals are never changed.
"""
import hashlib, os, shutil, struct, subprocess, sys, tempfile

EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
KEEP_BELOW = 500_000     # bytes: a web-ready photograph this small is used as it is
MAX_AS_IS = 1_500_000    # bytes: the most we accept when nothing on this computer can shrink it
SIDE = 1600              # pixels on the longest side after shrinking


def sniff(data):
    """The real type of the file, whatever its name says."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def _orientation(app1):
    """Orientation (1-8) from an Exif APP1 payload, or 1."""
    try:
        t = app1[6:]
        e = "<" if t[:2] == b"II" else ">"
        ifd = struct.unpack(e + "I", t[4:8])[0]
        for i in range(struct.unpack(e + "H", t[ifd:ifd + 2])[0]):
            p = ifd + 2 + 12 * i
            if struct.unpack(e + "H", t[p:p + 2])[0] == 0x0112:
                v = struct.unpack(e + "H", t[p + 8:p + 10])[0]
                return v if 1 <= v <= 8 else 1
    except Exception:
        pass
    return 1


def _clean_jpeg(b):
    out, i, orient = [b"\xff\xd8"], 2, 1
    while i + 4 <= len(b):
        if b[i] != 0xFF:
            return None
        m = b[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m == 0xDA:                       # the picture itself starts here
            # Some phones append a second picture or a video after the end marker: drop it.
            end = b.find(b"\xff\xd9", i)
            # A progressive file has several scans but still only one end marker.
            out.append(b[i:end + 2] if end > 0 else b[i:])
            if orient != 1:
                exif = b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01" + struct.pack(">H", orient) + b"\0\0\0\0\0\0"
                out.insert(1, b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif)
            return b"".join(out)
        n = struct.unpack(">H", b[i + 2:i + 4])[0]
        seg = b[i:i + 2 + n]
        if m == 0xE1 and seg[4:10] == b"Exif\0\0":
            orient = _orientation(seg[4:])
        # Keep JFIF (E0), colour profile (E2 ICC_PROFILE) and Adobe colour (EE); drop other APPn and comments.
        keep = not (0xE0 <= m <= 0xEF or m == 0xFE) or m in (0xE0, 0xEE) or (m == 0xE2 and seg[4:15] == b"ICC_PROFILE")
        if keep:
            out.append(seg)
        i += 2 + n
    return None


def _clean_png(b):
    out, i = [b[:8]], 8
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        t = b[i + 4:i + 8]
        if t not in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"):
            out.append(b[i:i + 12 + n])
        i += 12 + n
        if t == b"IEND":
            break
    return b"".join(out)


def _clean_webp(b):
    out, i = [], 12
    while i + 8 <= len(b):
        t, n = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        c = b[i:i + 8 + n + (n & 1)]
        if t == b"VP8X":
            c = c[:8] + bytes([c[8] & ~0x0C]) + c[9:]
        if t not in (b"EXIF", b"XMP "):
            out.append(c)
        i += 8 + n + (n & 1)
    body = b"WEBP" + b"".join(out)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def clean(data):
    """Remove hidden details (location, camera, comments) without touching the picture. None if unreadable."""
    kind = sniff(data)
    try:
        if kind == "image/jpeg":
            return _clean_jpeg(data)
        if kind == "image/png":
            return _clean_png(data)
        if kind == "image/webp":
            return _clean_webp(data)
        return data if kind else None
    except Exception:
        return None


_PS = r"""
$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing
$i=[System.Drawing.Image]::FromFile($env:FA_IN)
if ($i.PropertyIdList -contains 274) {
  switch ([BitConverter]::ToUInt16($i.GetPropertyItem(274).Value,0)) {
    2 {$i.RotateFlip('RotateNoneFlipX')} 3 {$i.RotateFlip('Rotate180FlipNone')} 4 {$i.RotateFlip('Rotate180FlipX')}
    5 {$i.RotateFlip('Rotate90FlipX')} 6 {$i.RotateFlip('Rotate90FlipNone')} 7 {$i.RotateFlip('Rotate270FlipX')} 8 {$i.RotateFlip('Rotate270FlipNone')} } }
$k=[Math]::Min(1.0,[double]$env:FA_SIDE/[Math]::Max($i.Width,$i.Height))
$w=[int][Math]::Max(1,[Math]::Round($i.Width*$k)); $h=[int][Math]::Max(1,[Math]::Round($i.Height*$k))
$b=New-Object System.Drawing.Bitmap $w,$h; $g=[System.Drawing.Graphics]::FromImage($b)
$g.InterpolationMode='HighQualityBicubic'; $g.PixelOffsetMode='HighQuality'; $g.Clear([System.Drawing.Color]::White); $g.DrawImage($i,0,0,$w,$h)
$c=[System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object {$_.MimeType -eq 'image/jpeg'}
$p=New-Object System.Drawing.Imaging.EncoderParameters 1
$p.Param[0]=New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality),([long]82)
$b.Save($env:FA_OUT,$c,$p); $g.Dispose(); $b.Dispose(); $i.Dispose()
"""


def _by_pillow(src, out):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src))
    im.thumbnail((SIDE, SIDE))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    im.convert("RGB").save(out, "JPEG", quality=82, optimize=True)


def _run(cmd, **kw):
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, **kw)


def _by_sips(src, out):
    if sys.platform != "darwin":
        raise OSError
    _run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", "--resampleHeightWidthMax", str(SIDE), src, "--out", out])


def _by_powershell(src, out):
    if os.name != "nt":
        raise OSError
    _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS], env=dict(os.environ, FA_IN=os.path.abspath(src), FA_OUT=os.path.abspath(out), FA_SIDE=str(SIDE)))


def _by_magick(src, out):
    exe = shutil.which("magick") or (shutil.which("convert") if os.name != "nt" else None)
    if not exe:
        raise OSError
    _run([exe, src, "-auto-orient", "-resize", "%dx%d>" % (SIDE, SIDE), "-background", "white", "-flatten", "-quality", "82", "jpg:" + out])


SHRINKERS = [_by_pillow, _by_sips, _by_powershell, _by_magick]


def shrink(path):
    """A smaller JPEG of the photograph, or None if nothing on this computer can make one."""
    for way in SHRINKERS:
        fd, out = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
        try:
            way(path, out)
            with open(out, "rb") as f:
                data = f.read()
            if sniff(data) == "image/jpeg":
                return data
        except Exception:
            pass
        finally:
            try:
                os.remove(out)
            except OSError:
                pass
    return None


def prepare(path, cache=None):
    """Returns (bytes, mime, None) ready for the archive, or (None, None, reason in plain words)."""
    with open(path, "rb") as f:
        data = f.read()
    kind = sniff(data)
    if kind and len(data) <= KEEP_BELOW:
        c = clean(data)
        if c:
            return c, kind, None
    saved = os.path.join(cache, hashlib.sha256(data).hexdigest()[:24] + "-%d.jpg" % SIDE) if cache else None
    if saved and os.path.isfile(saved):
        os.utime(saved)
        with open(saved, "rb") as f:
            return f.read(), "image/jpeg", None
    small = shrink(path)
    small = clean(small) if small else None
    if small:
        if saved:
            os.makedirs(cache, exist_ok=True)
            with open(saved, "wb") as f:
                f.write(small)
        return small, "image/jpeg", None
    if not kind:
        return None, None, "it is not a JPG, PNG, WebP or GIF picture. Open it on the computer and save a copy as JPG"
    c = clean(data)
    if not c:
        return None, None, "the picture is damaged. Save a fresh copy as JPG"
    if len(data) > MAX_AS_IS:
        return None, None, "it is too large (over 1.5 MB) and this computer has nothing to shrink it with. Save a smaller copy as JPG"
    return c, kind, None
