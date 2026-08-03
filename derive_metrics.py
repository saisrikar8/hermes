import math, re, ssl, sys, urllib.parse
from pathlib import Path
from typing import Dict, List, Tuple

import requests
from bs4 import BeautifulSoup
import spiceypy as spice

ssl._create_default_https_context = ssl._create_unverified_context

# ─────────────────────────────────────────────────────────────────────────────
ROOT = "https://naif.jpl.nasa.gov/pub/naif/"
CACHE = Path("kernels"); CACHE.mkdir(exist_ok=True)

GENERIC: Dict[str, str] = {
    "naif0012.tls"             : "generic_kernels/lsk/naif0012.tls",
    "pck00011.tpc"             : "generic_kernels/pck/pck00011.tpc",
    "de440s.bsp"               : "generic_kernels/spk/planets/de440s.bsp",
    "mer1_v05.tf"              : "MER/kernels/fk/mer1_v05.tf",
    "mer2_v05.tf"              : "MER/kernels/fk/mer2_v05.tf",
}

ROVER_RX: Dict[str, List[Tuple[str,int]]] = {
    "Spirit": [
        (r"mer1_ls_.*\.bsp$",                   0),
        (r"mer1_surf_rover_prim_.*\.bsp$",      1),
        (r"mer1_surf_rover_ext(\d+)_.*\.bsp$",  2),
        (r"mer1_surf_roverrl_(?:cs|all).*\.bsp$", 3),
    ],
    "Opportunity": [
        (r"mer2_ls_.*\.bsp$",                   0),
        (r"mer2_surf_rover_prim_.*\.bsp$",      1),
        (r"mer2_surf_rover_ext(\d+)_.*\.bsp$",  2),
        (r"mer2_surf_roverrl_(?:cs|all).*\.bsp$", 3),
    ],
}

ROVERS = {
    "Spirit"     : {"id": -253, "default_utc": "2004-01-04 09:30"},
    "Opportunity": {"id": -254, "default_utc": "2004-02-19 09:30"},
}

MARS_RMEAN_KM = 3389.5

# ─────────────────────────────────────────────────────────────────────────────
def list_dir(url: str) -> List[str]:
    html = requests.get(url, timeout=20); html.raise_for_status()
    soup = BeautifulSoup(html.text, "html.parser")
    return [urllib.parse.urljoin(url, a["href"])
            for a in soup.find_all("a", href=True)
            if a["href"] not in ("../", "./")]

def ensure_file(name: str, rel_url: str) -> Path:
    local = CACHE / name
    if local.exists(): return local
    print(f"↯  downloading {name}")
    url = urllib.parse.urljoin(ROOT, rel_url)
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(local, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return local

def gather_surface_names(rover: str) -> List[str]:
    base = urllib.parse.urljoin(ROOT, "MER/kernels/spk/")
    found: List[Tuple[str,int,str]] = []   # (remote, prio, local_name)
    for url in list_dir(base):
        fn = Path(url).name
        for rx, pr in ROVER_RX[rover]:
            m = re.match(rx, fn, re.I)
            if m:
                ext = int(m.group(1)) if m.lastindex else -1
                found.append((url, pr*100+ext, fn))
                break
    found.sort(key=lambda t: t[1])
    local_files = []
    for url, _, fn in found:
        local = CACHE / fn
        if not local.exists():
            print(f"↯  downloading {fn}")
            with requests.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(local, "wb") as f:
                    for c in r.iter_content(1 << 20): f.write(c)
        local_files.append(local)
    return local_files

def load_all_kernels(target_rovers: List[str]) -> None:
    for name, rel in GENERIC.items():
        spice.furnsh(str(ensure_file(name, rel)))
    for rover in target_rovers:
        for f in gather_surface_names(rover):
            spice.furnsh(str(f))

def clamp(et: float, bsp: str, obj: int) -> float:
    cov = spice.stypes.SPICEDOUBLE_CELL(2000)
    spice.spkcov(bsp, obj, cov)
    for i in range(spice.wncard(cov)):
        s, e = spice.wnfetd(cov, i)
        if s <= et <= e: return et
        if et < s: return s
    raise RuntimeError("epoch outside coverage")

def rover_latlon(rover: str, utc: str) -> Tuple[float,float,float]:
    rid = ROVERS[rover]["id"]; et = spice.str2et(utc)
    for i in range(spice.ktotal("SPK")):
        file = spice.kdata(i, "SPK")[0]
        if rid in spice.spkobj(file):
            et = clamp(et, file, rid)
            pos,_ = spice.spkpos(str(rid), et, "IAU_MARS", "NONE", "MARS")
            r, lon_r, lat_r = spice.reclat(pos)
            return math.degrees(lat_r), math.degrees(lon_r)%360, r - MARS_RMEAN_KM
    raise RuntimeError("rover SPK not loaded")

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) not in (1,2,3):
        print("Usage: python rover_latlon_cached.py [Rover] [UTC]")
        sys.exit(1)

    rovers = list(ROVERS) if len(sys.argv)==1 else [sys.argv[1]]
    when   = sys.argv[2] if len(sys.argv)==3 else None

    load_all_kernels(rovers)

    for r in rovers:
        t = when or ROVERS[r]["default_utc"]
        lat, lon, alt = rover_latlon(r, t)
        print(f"\n— {r} @ {t} UTC —")
        print(f"latitude : {lat:10.6f} °")
        print(f"longitude: {lon:10.6f} °")
        print(f"altitude : {alt:10.3f} km")

    spice.kclear()