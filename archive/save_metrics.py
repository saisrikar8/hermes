import pandas as pd
import spiceypy as spice
import math
import sys
from pathlib import Path
import re
import requests
from bs4 import BeautifulSoup
import urllib.parse
import ssl

ssl._create_default_https_context = ssl._create_unverified_context

CACHE = Path("kernels")
CACHE.mkdir(exist_ok=True)

GENERIC = {
    "naif0012.tls"             : "generic_kernels/lsk/naif0012.tls",
    "pck00011.tpc"             : "generic_kernels/pck/pck00011.tpc",
    "de440s.bsp"               : "generic_kernels/spk/planets/de440s.bsp",
    "mer1_v05.tf"              : "MER/kernels/fk/mer1_v05.tf",
    "mer2_v05.tf"              : "MER/kernels/fk/mer2_v05.tf",
}

ROVER_RX = {
    "Spirit": [
        (r"mer2_ls_.*\.bsp$",                   0),
        (r"mer2_surf_rover_prim_.*\.bsp$",      1),
        (r"mer2_surf_rover_ext(\d+)_.*\.bsp$",  2),
        (r"mer2_surf_roverrl_(?:cs|all).*\.bsp$", 3),
    ],
    "Opportunity": [
        (r"mer1_ls_.*\.bsp$",                   0),
        (r"mer1_surf_rover_prim_.*\.bsp$",      1),
        (r"mer1_surf_rover_ext(\d+)_.*\.bsp$",  2),
        (r"mer1_surf_roverrl_(?:cs|all).*\.bsp$", 3),
    ],
}

ROVERS = {
    "Spirit" : {"id": -254},
    "Opportunity": {'id': -253}
}

MARS_RMEAN_KM = 3389.5

def list_dir(url: str):
    html = requests.get(url, timeout=20); html.raise_for_status()
    soup = BeautifulSoup(html.text, "html.parser")
    return [urllib.parse.urljoin(url, a["href"])
            for a in soup.find_all("a", href=True)
            if a["href"] not in ("../", "./")]

def ensure_file(name: str, rel_url: str) -> Path:
    local = CACHE / name
    if local.exists():
        return local
    print(f"Downloading {name}...")
    url = urllib.parse.urljoin("https://naif.jpl.nasa.gov/pub/naif/", rel_url)
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(local, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return local

def gather_surface_names(rover: str):
    base = urllib.parse.urljoin("https://naif.jpl.nasa.gov/pub/naif/", "MER/kernels/spk/")
    found = []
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
            print(f"Downloading {fn}...")
            with requests.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(local, "wb") as f:
                    for c in r.iter_content(1 << 20): f.write(c)
        local_files.append(local)
    return local_files

def load_all_kernels(target_rovers):
    for name, rel in GENERIC.items():
        spice.furnsh(str(ensure_file(name, rel)))
    for rover in target_rovers:
        for f in gather_surface_names(rover):
            spice.furnsh(str(f))

def clamp(et, bsp, obj):
    cov = spice.stypes.SPICEDOUBLE_CELL(2000)
    spice.spkcov(bsp, obj, cov)
    for i in range(spice.wncard(cov)):
        s, e = spice.wnfetd(cov, i)
        if s <= et <= e:
            return et
        if et < s:
            return s
    raise RuntimeError("epoch outside coverage")

def rover_latlon(rover: str, utc: str):
    rid = ROVERS[rover]["id"]
    et = spice.str2et(utc)
    for i in range(spice.ktotal("SPK")):
        file = spice.kdata(i, "SPK")[0]
        if rid in spice.spkobj(file):
            et = clamp(et, file, rid)
            pos,_ = spice.spkpos(str(rid), et, "IAU_MARS", "NONE", "MARS")
            r, lon_r, lat_r = spice.reclat(pos)
            return math.degrees(lat_r), math.degrees(lon_r) % 360, r - MARS_RMEAN_KM
    raise RuntimeError("rover SPK not loaded")

def main(input_csv: str, output_csv: str):
    load_all_kernels(["Spirit", 'Opportunity'])

    df = pd.read_csv(input_csv)
    df['timestamp'] = pd.to_datetime(df['timestamp'], format='mixed')  # auto infer format

    lat_list, lon_list, alt_list = [], [], []

    print("Calculating lat/lon for each timestamp...")

    print(df.columns)
    for ts in df['timestamp']:
        utc = ts.strftime("%Y-%m-%d %H:%M:%S")
        try:
            if df['instrument_host_name'].endswith('1'):
                lat, lon, alt = rover_latlon("Opportunity", utc)
            else:
                lat, lon, alt = rover_latlon("Spirit", utc)
        except Exception as e:
            #print(f"Error for {utc}: {e}")
            lat, lon, alt = (None, None, None)
        lat_list.append(lat)
        lon_list.append(lon)
        alt_list.append(alt)

    df['latitude_of_rover'] = lat_list
    df['longitude_of_rover'] = lon_list
    df['altitude_of_rover_km'] = alt_list

    df.to_csv(output_csv, index=False)
    print(f"Saved output with lat/lon to {output_csv}")

    spice.kclear()

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python rover_latlon_from_csv.py input.csv output.csv")
        sys.exit(1)

    input_csv_path = sys.argv[1]
    output_csv_path = sys.argv[2]
    main(input_csv_path, output_csv_path)
