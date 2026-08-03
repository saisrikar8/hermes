import os
import requests

BASE_URL = "https://naif.jpl.nasa.gov/pub/naif/MER/kernels/sclk/"
FILES = [
    "MER_253_SCLKSCET.00001.tsc",
    "MER_253_SCLKSCET.00002.tsc",
    "MER_253_SCLKSCET.00003.tsc",
    "MER_253_SCLKSCET.00004.tsc",
    "MER_253_SCLKSCET.00005.tsc",
    "MER_253_SCLKSCET.00006.tsc",
    "MER_253_SCLKSCET.00007.tsc",
    "MER_253_SCLKSCET.00008.tsc",
    "MER_253_SCLKSCET.00009.tsc",
    "MER_253_SCLKSCET.00010.tsc",
    "MER_253_SCLKSCET.00011.tsc",
    "MER_253_SCLKSCET.00012.tsc",
    "MER_253_SCLKSCET.00013.tsc",
    "MER_253_SCLKSCET.00014.tsc",
    "MER_253_SCLKSCET.00015.tsc",
    "MER_253_SCLKSCET.00016.tsc",
    "MER_253_SCLKSCET.00017.tsc",
    "MER_253_SCLKSCET.00018.tsc",
    "MER_253_SCLKSCET.00019.tsc",
    "MER_253_SCLKSCET.00020.tsc",
    "MER_253_SCLKSCET.00021.tsc",
    "MER_253_SCLKSCET.00022.tsc",
    "MER_253_SCLKSCET.00023.tsc",
    "MER_253_SCLKSCET.00024.tsc",
    "MER_253_SCLKSCET.00025.tsc",
    "MER_253_SCLKSCET.00026.tsc",
    "MER_253_SCLKSCET.00027.tsc",
    "MER_253_SCLKSCET.00028.tsc",
    "MER_253_SCLKSCET.00029.tsc",
    "MER_253_SCLKSCET.00030.tsc",
    "MER_253_SCLKSCET.00031.tsc",
    "MER_253_SCLKSCET.00032.tsc",
    "MER_253_SCLKSCET.00033.tsc",
    "MER_253_SCLKSCET.00034.tsc",
    "MER_253_SCLKSCET.00035.tsc",
    "MER_253_SCLKSCET.00036.tsc",
    "MER_253_SCLKSCET.00037.tsc",
    "MER_253_SCLKSCET.00038.tsc",
    "MER_253_SCLKSCET.00039.tsc",
    "MER_253_SCLKSCET.00040.tsc",
    "MER_253_SCLKSCET.00041.tsc",
    "MER_253_SCLKSCET.00042.tsc",
    "MER_253_SCLKSCET.00043.tsc",
    "MER_253_SCLKSCET.00044.tsc",
    "MER_253_SCLKSCET.00045.tsc",
    "MER_253_SCLKSCET.00046.tsc",
    "MER_253_SCLKSCET.00047.tsc",
    "MER_253_SCLKSCET.00048.tsc",
    "MER_253_SCLKSCET.00049.tsc",
    "MER_253_SCLKSCET.00050.tsc",
    "MER_253_SCLKSCET.00051.tsc",
    "MER_253_SCLKSCET.00052.tsc",
    "MER_253_SCLKSCET.00053.tsc",
    "MER_254_SCLKSCET.00001.tsc",
    "MER_254_SCLKSCET.00002.tsc",
    "MER_254_SCLKSCET.00003.tsc",
    "MER_254_SCLKSCET.00004.tsc",
    "MER_254_SCLKSCET.00005.tsc",
    "MER_254_SCLKSCET.00006.tsc",
    "MER_254_SCLKSCET.00007.tsc",
    "MER_254_SCLKSCET.00008.tsc",
    "MER_254_SCLKSCET.00009.tsc",
    "MER_254_SCLKSCET.00010.tsc",
    "MER_254_SCLKSCET.00011.tsc",
    "MER_254_SCLKSCET.00012.tsc",
    "MER_254_SCLKSCET.00013.tsc",
    "MER_254_SCLKSCET.00014.tsc",
    "MER_254_SCLKSCET.00015.tsc",
    "MER_254_SCLKSCET.00016.tsc",
    "MER_254_SCLKSCET.00017.tsc",
    "MER_254_SCLKSCET.00018.tsc",
    "MER_254_SCLKSCET.00019.tsc",
    "MER_254_SCLKSCET.00020.tsc",
    "MER_254_SCLKSCET.00021.tsc",
    "MER_254_SCLKSCET.00022.tsc",
    "MER_254_SCLKSCET.00023.tsc",
    "MER_254_SCLKSCET.00024.tsc",
    "MER_254_SCLKSCET.00025.tsc",
    "MER_254_SCLKSCET.00026.tsc",
    "MER_254_SCLKSCET.00027.tsc",
    "MER_254_SCLKSCET.00028.tsc",
    "MER_254_SCLKSCET.00029.tsc",
    "MER_254_SCLKSCET.00030.tsc",
    "MER_254_SCLKSCET.00031.tsc",
    "MER_254_SCLKSCET.00032.tsc",
    "aareadme.txt",
    "mer.tsc.history",
    "mer1.tsc",
    "mer1_hlst_tm20b3_v2.tsc",
    "mer2.tsc",
    "mer2_hlst_ep55a3_v2.tsc",
    "mer2_hlst_ep78a3p_v2.tsc",
]

DOWNLOAD_DIR = "kernels/sclk"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

for filename in FILES:
    # Skip non-.tsc files except for those explicitly in list
    if not (filename.endswith(".tsc") or filename in ["aareadme.txt", "mer.tsc.history", "mer1.tsc", "mer1_hlst_tm20b3_v2.tsc", "mer2.tsc", "mer2_hlst_ep55a3_v2.tsc", "mer2_hlst_ep78a3p_v2.tsc"]):
        print(f"Skipping unsupported file: {filename}")
        continue
    url = BASE_URL + filename
    dest_path = os.path.join(DOWNLOAD_DIR, filename)
    if os.path.exists(dest_path):
        print(f"✔ Already downloaded: {filename}")
        continue
    print(f"⬇ Downloading {filename} ...")
    try:
        r = requests.get(url)
        r.raise_for_status()
        with open(dest_path, "wb") as f:
            f.write(r.content)
        print(f"✅ Downloaded {filename}")
    except Exception as e:
        print(f"❌ Failed to download {filename}: {e}")
