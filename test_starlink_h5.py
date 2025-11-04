import h5py
with h5py.File("data/XML_constellation/Starlink.h5", "r") as f:
    print(list(f["delay"]["shell1"].keys()))  # 替换为实际壳层名