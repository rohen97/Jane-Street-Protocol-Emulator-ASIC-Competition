"""Extract just the routed placement, critical path and metadata from the pinned build."""

import hashlib
import pathlib
import sys
import zipfile


def extract(source, folder):
    out = pathlib.Path(folder)
    out.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(source) as z:
        names = sorted(z.namelist())
        (out / "inventory.txt").write_text("\n".join(names))
        for suffix in (
            "/final/def/tt_um_rohen_engine.def",
            "56-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt",
        ):
            options = [n for n in names if n.endswith(suffix)]
            if len(options) != 1:
                raise ValueError(suffix)
            name = max(options, key=lambda n: ("/final/" in n, n))
            data = z.read(name)
            print(name, len(data), hashlib.sha256(data).hexdigest())
            (out / pathlib.Path(name).name).write_bytes(data)


if __name__ == "__main__":
    extract(*sys.argv[1:])
