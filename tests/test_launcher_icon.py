"""Icon-only packaging and launcher contracts, no ROMs or Android SDK needed."""
import json
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ANDROID="{http://schemas.android.com/apk/res/android}"


def png_size(path,size):
    data=(ROOT/path).read_bytes()
    assert data[:8]==b"\x89PNG\r\n\x1a\n"
    assert data[12:16]==b"IHDR"
    assert struct.unpack(">II",data[16:24])==(size,size)


def test_web_launcher_icons():
    manifest=json.loads((ROOT/"app/web/manifest.webmanifest").read_text())
    assert manifest["name"]=="Pokémon Upgrade Project" and manifest["start_url"]=="./"
    assert [(i["src"],i["sizes"],i["purpose"]) for i in manifest["icons"]]==[
        ("icon-192.png","192x192","any"),("icon.png","512x512","any"),
        ("icon-512-maskable.png","512x512","maskable")]
    for name,size in [("icon.png",512),("icon-192.png",192),("icon-512-maskable.png",512),("icon-32.png",32),("icon-180.png",180)]:
        png_size("app/web/"+name,size)
    html=(ROOT/"app/web/index.html").read_text()
    assert 'sizes="32x32" href="icon-32.png"' in html
    assert 'sizes="180x180" href="icon-180.png"' in html


def test_android_launcher_icons():
    root=ET.parse(ROOT/"app/android/AndroidManifest.xml").getroot()
    assert root.attrib["package"]=="au.xbaconator.upgrade"
    assert root.find("application").attrib[ANDROID+"icon"]=="@mipmap/ic_launcher"
    assert root.find("application").attrib[ANDROID+"roundIcon"]=="@mipmap/ic_launcher_round"
    for density,size in [("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)]:
        for name in ["ic_launcher.png","ic_launcher_round.png"]:
            png_size(f"app/android/res/mipmap-{density}/{name}",size)
    for name in ["ic_launcher.xml","ic_launcher_round.xml"]:
        icon=ET.parse(ROOT/"app/android/res/mipmap-anydpi-v26"/name).getroot()
        assert icon.tag=="adaptive-icon"
        assert icon.find("background").attrib[ANDROID+"drawable"]=="@drawable/ic_launcher_background"
        assert icon.find("foreground").attrib[ANDROID+"drawable"]=="@drawable/ic_launcher_foreground"
    png_size("app/android/res/drawable-nodpi/ic_launcher_foreground.png",512)
    png_size("app/android/res/drawable-nodpi/ic_launcher_background.png",512)


def test_packaging_keeps_web_and_native_assets():
    builder=(ROOT/"app/tools/make_app.py").read_text()
    assert 'shutil.copytree(web, out)' in builder
    assert 'out.rglob("*")' in builder and '"files": [p.relative_to(out).as_posix() for p in files]' in builder
    assert 'for (const f of files)' in (ROOT/"app/web/sw.js").read_text()
    assert 'cp -r "$app/res/." "$work/res/"' in (ROOT/"app/android/build.sh").read_text()
    assert (ROOT/"app/branding/Pokemon-Engine-Upgrade.svg").is_file()
    assert (ROOT/"app/branding/Pokemon-Engine-Upgrade-foreground.svg").is_file()
