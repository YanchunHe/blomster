#!/usr/bin/env python

import calendar
import copy
import os
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

from ruamel.yaml import YAML

try:
    from pyprojroot import here
except ImportError:
    def here():
        return Path(__file__).resolve().parent


FREQUENCY = {
    "hy": "yearly",
    "hm": "monthly",
    "hbgcy": "yearly",
    "hbgcm": "monthly",
    "h": "monthly",
    "h1": "daily",
}
REALM = {
    "blom": "ocn",
    "cice": "ice",
    "micom": "ocn",
}
SEASONS = {
    "ANN": ("01", "12"),
    "DJF": ("01", "12"),
    "MAM": ("03", "05"),
    "JJA": ("06", "08"),
    "SON": ("09", "11"),
}


def load_yaml(path):
    yaml = YAML(typ="rt")
    with path.open("r", encoding="utf-8") as stream:
        return yaml, yaml.load(stream)


def atomic_dump_yaml(yaml, path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            yaml.dump(data, stream)
            stream.flush()
            os.fsync(stream.fileno())
            temporary_path = Path(stream.name)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def integer_year(value, field, caseid):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"Experiment '{caseid}' has invalid {field}: {value!r}"
        ) from None


def main():
    root_path = Path(here())
    recipe_path = root_path / "recipe.yml"
    diagnostics_path = root_path / "notebooks" / "diagnostics.yml"
    yaml, cfg = load_yaml(recipe_path)

    cache_root = Path(cfg["cache"]["root"])
    overwrite = cfg["cache"]["overwrite"] is True
    num_of_threads = cfg["cache"]["num_of_threads"]
    if isinstance(num_of_threads, bool):
        raise ValueError("cache.num_of_threads must be a positive integer")
    try:
        num_of_threads = int(num_of_threads)
    except (TypeError, ValueError):
        raise ValueError(
            "cache.num_of_threads must be a positive integer"
        ) from None
    if num_of_threads < 1:
        raise ValueError("cache.num_of_threads must be a positive integer")
    variables = cfg["variables"]
    experiments = cfg["experiments"]

    _, diagnostics = load_yaml(diagnostics_path)
    diagnostics["diagnostics"] = {}

    for caseid in experiments:
        diagnostics["diagnostics"][caseid] = {
            "climos": {
                model: {
                    tag: {}
                    for tag in tags
                }
                for model, tags in variables.items()
            },
            "timeseries": {},
        }
        diagnostics["diagnostics"][caseid]["timeseries"] = copy.deepcopy(
            diagnostics["diagnostics"][caseid]["climos"]
        )

    ncclimo = root_path / "utils" / "ncclimo"
    if not ncclimo.is_file():
        raise FileNotFoundError(f"ncclimo executable not found: {ncclimo}")

    env = os.environ.copy()
    env["NCO_PATH_OVERRIDE"] = "No"

    for model, tags in variables.items():
        if model not in REALM:
            raise ValueError(f"Unknown model/realm: '{model}'")

        for tag, varlist in tags.items():
            climo = varlist["climo"]
            if not climo:
                continue
            if tag not in FREQUENCY:
                raise ValueError(f"No climatology frequency configured for tag '{tag}'")

            print("----------------------------------")
            print(f"Process: {model}, {tag}, {climo}")

            for caseid, experiment in experiments.items():
                input_root = Path(experiment["input_root"])
                year_start = integer_year(
                    experiment["year_start"], "year_start", caseid
                )
                year_end = integer_year(
                    experiment["year_end"], "year_end", caseid
                )
                if year_start > year_end:
                    raise ValueError(
                        f"Experiment '{caseid}' has year_start after year_end"
                    )

                yyyy1 = f"{year_start:04d}"
                yyyy2 = f"{year_end:04d}"
                model_name = model
                data_path = input_root / caseid / REALM[model] / "hist"

                if model == "blom":
                    file_pattern = f"{caseid}.blom.{tag}.{yyyy1}*.nc"
                    if not any(data_path.glob(file_pattern)):
                        print(f"No files {file_pattern} found under {data_path}")
                        model_name = "micom"
                        file_pattern = f"{caseid}.{model_name}.{tag}.{yyyy1}*.nc"
                        print(f"Try {file_pattern}")
                        if not any(data_path.glob(file_pattern)):
                            print(
                                f"No files {file_pattern} found under {data_path}"
                            )
                            continue

                output_path = (
                    cache_root / caseid / "climo" / f"{model}.{tag}"
                )
                args = [
                    str(ncclimo),
                    "-m",
                    model_name,
                    "-h",
                    tag,
                    f"--clm_md={FREQUENCY[tag]}",
                    "-c",
                    caseid,
                    "-i",
                    str(data_path),
                    "-o",
                    str(output_path),
                    "-s",
                    str(year_start),
                    "-e",
                    str(year_end),
                    "-v",
                    ",".join(climo),
                    "-p",
                    "background",
                    "-j",
                    str(num_of_threads),
                ]

                if overwrite:
                    print(" ".join(args))
                    process = subprocess.run(
                        args,
                        check=False,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        env=env,
                        text=True,
                    )
                    if process.returncode != 0:
                        raise RuntimeError(
                            f"Climatology generation failed for "
                            f"{caseid}, {model}.{tag} "
                            f"(exit {process.returncode}):\n{process.stdout}"
                        )
                    print("Climatology generated successfully.")
                else:
                    print("Skip computing existing climatologies.")

                climo_entries = diagnostics["diagnostics"][caseid]["climos"][
                    model
                ][tag]

                for month_number in range(1, 13):
                    month = f"{month_number:02d}"
                    month_name = calendar.month_abbr[month_number].upper()
                    filename = (
                        f"{caseid}_{month}_{yyyy1}{month}_"
                        f"{yyyy2}{month}_climo.nc"
                    )
                    climo_entries[month_name] = str(output_path / filename)

                for period, (start_month, end_month) in SEASONS.items():
                    filename = (
                        f"{caseid}_{period}_{yyyy1}{start_month}_"
                        f"{yyyy2}{end_month}_climo.nc"
                    )
                    climo_entries[period] = str(output_path / filename)

    atomic_dump_yaml(yaml, diagnostics_path, diagnostics)


if __name__ == "__main__":
    main()
