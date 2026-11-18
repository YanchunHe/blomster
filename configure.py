#import sys
from pathlib import Path

from pyprojroot import here

#import papermill as pm
from ruamel.yaml import YAML

# Get project root
root_path = Path(here())

# load recipe
yaml=YAML()
with open(root_path.joinpath('recipe.yml'), 'r') as f:
    cfg = yaml.load(f)

# generate TOC
toc = {}
toc = {
    'format': 'jb-book',
    'root': cfg['notebooks']['root'],
    'chapters': cfg['notebooks']['chapters']
}
with open(root_path.joinpath('notebooks/_toc.yml'), 'w') as f:
    yaml.dump(toc, f)

# prepare notebooks (inject to all ipynb)
#notebooks = Path("notebooks")
#pynbs = sorted([notebooks / "index.ipynb", *notebooks.glob("*/*.ipynb")])
#pynbs = [
#    p for p in pynbs
#    if not p.name.startswith("intro")
#    and not any(part.startswith(".") for part in p.parts)
#]

#for pynb in pynbs:
#    out = pynb.relative_to(notebooks)
#    out.parent.mkdir(parents=True, exist_ok=True)
#    pm.execute_notebook(
#        str(pynb),
#        str(out),
#        parameters=cfg['experiments'],
#        prepare_only=True,
#        log_level="ERROR",
#    )

# save part of the info in recipe.yml to diagnostics.yml (exclude notebooks)
diagnostics = {}
diagnostics = {
    "blomster": cfg["blomster"],
    "cache": cfg["cache"],
    "jupyterbook": cfg["jupyterbook"],
    "experiments": cfg["experiments"],
    "grids": cfg["grids"],
    "datasets": cfg["datasets"],
    "diagnostics": cfg["diagnostics"]
}

with open(root_path.joinpath('notebooks/diagnostics.yml'), "w") as f:
    yaml.dump(diagnostics, f)
