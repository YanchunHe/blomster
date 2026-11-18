#!/usr/bin/env python

import calendar
import copy
import os
import subprocess
import sys

#import sys
from pathlib import Path

from ruamel.yaml import YAML
from pyprojroot import here
# Get project root
root_path = Path(here())

# read recipe.yml
yaml=YAML()
with open(root_path.joinpath('recipe.yml')) as f:
    cfg = yaml.load(f)

    cache_root = cfg["cache"]["root"]
    overwrite = cfg["cache"]["overwrite"]
    variables = cfg["variables"]

    # read test caseid
#   try:
#       test = cfg["experiments"]["test"]
#       caseid_test = test["caseid"]
#       input_root_test = test["input_root"]
#       year_start_test = test["year_start"]
#       year_end_test = test["year_end"]
#   except KeyError:
#       print("Test case name not defined, CHECK!")
#       sys.exit(1)

    # read ctrl caseid
#   try:
#       ctrl = cfg["experiments"]["ctrl2"]
#       caseid_ctrl = ctrl["caseid"]
#       input_root_ctrl = ctrl["input_root"]
#       year_start_ctrl = ctrl["year_start"]
#       year_end_ctrl = ctrl["year_end"]
#   except KeyError:
#       ctrl = None
#       print("Ctrl case name not defined.")
#       print("Compare test case with observations.")


#if ctrl is not None:
    #exps = [test, ctrl]
#else:
    #exps = test
    
#print(test)
#print(exps)
for expid in cfg["experiments"]:
   expinfo = cfg["experiments"][expid]
   caseid = expinfo["caseid"]
   input_root = expinfo["input_root"]
   year_start = expinfo["year_start"]
   year_end = expinfo["year_end"]
   print(caseid)
   #print(exp["caseid"])

#sys.exit()

# define the frequency mapping for each tag
freq={"hy": "yearly", "hm": "monthly",
      "hbgcy": "yearly", "hbgcm": "monthly",
      "h":"monthly", "h1":"daily"}
realm = {
    "blom": "ocn",
    "cice": "ice",
    "micom": "ocn",
}

# Save generated climatology information to a YAML file
diagnostics_file = "notebooks/diagnostics.yml"
with open(root_path.joinpath(diagnostics_file), "r") as f:
    diagnostics = yaml.load(f)
    diagnostics["diagnostics"] = {}

# Common configuration based on your ncclimo output
suffix = "climo.nc"

# Define seasons with their respective start and end months (ncclimo standard)
seasons_meta = {
    "ANN": ("01", "12"),
    "DJF": ("01", "12"),  # ncclimo typically sets DJF to the full year span
    "MAM": ("03", "05"),
    "JJA": ("06", "08"),
    "SON": ("09", "11"),
}


# Optional: ensure system NCO is used, not a user-overridden version
env = os.environ.copy()
env['NCO_PATH_OVERRIDE'] = 'No'

for model, tags in variables.items():       # model: [blom, cice]
    for tag, varlist in tags.items():       # tag: [hy, hm, hbgcy, hbgcm]
        climo = varlist["climo"]
        if not climo:
            continue
        print("----------------------------------")
        print(f"Process: {model}, {tag}, {climo}")

        for expid in cfg["experiments"]:
            expinfo = cfg["experiments"][expid]
            caseid = expinfo["caseid"]
            input_root = expinfo["input_root"]
            year_start = expinfo["year_start"]
            year_end = expinfo["year_end"]
            print(caseid)
        
            # make leading zeros
            yyyy1 = f"{year_start:04d}"
            yyyy2 = f"{year_end:04d}"
    
            # test model tag, blom or micom
            mdl_nm = model
            if model == 'blom':
                data_path = Path(input_root).joinpath(f"{caseid}/{realm[model]}/hist")
                file_pattern = f"{caseid}.blom.{tag}.{yyyy1}*.nc"
                if not any(data_path.glob(file_pattern)):
                    print(f"No files {file_pattern} found under {data_path}")
                    mdl_nm = 'micom'
                    file_pattern = f"{caseid}.{mdl_nm}.{tag}.{yyyy1}*.nc"
                    print(f"Try {file_pattern}")
                    if not any(data_path.glob(file_pattern)):
                        print(f"No files {file_pattern} found under {data_path}")
                        continue

            # ncclimo arguments
            args = [
                "utils/ncclimo",
                "-m", mdl_nm,
                "-h", tag,
                f"--clm_md={freq[tag]}",
                "-c", f"{caseid}",
                "-i", f"{input_root}/{caseid}/{realm[model]}/hist",
                "-o", f"{cache_root}/{caseid}/climo/{model}.{tag}",
                "-s", str(year_start),
                "-e", str(year_end),
                "-v", ",".join(climo),
                "-p", "background",
                "-j", "6"              
            ]

            if overwrite is True:
                # Execute ncclimo
                print(" ".join(args))
                process = subprocess.run(
                    args,
                    check=False,
                   #capture_output=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    env=env,
                    text=True
                )
                # Check for success
                if process.returncode == 0:
                    print("Climatology generated successfully.")
                else:
                    print("\nERROR: Climatology generation failed.")
                    print(process.stdout)
            else:
                print("Skip computing existing climotologies..")

            diagnostics["diagnostics"][expid]={"climos":{}, "timeseries":{}}
            diagnostics["diagnostics"][expid]["climos"] = {
                "blom": {
                    "hy": {},
                    "hm": {},
                    "hbgcy": {},
                    "hbgcm": {},
                },
                "cice": {
                    "h": {},
                    "h1": {},
                }
            }
            diagnostics["diagnostics"][expid]["timeseries"] = copy.deepcopy(diagnostics["diagnostics"][expid]["climos"])

            # Monthly files (01 to 12)
            for i in range(1, 13):
                mm = f"{i:02d}"
                mth = calendar.month_abbr[i].upper()
                fname = f"{caseid}_{mm}_{yyyy1}{mm}_{yyyy2}{mm}_{suffix}"
                diagnostics["diagnostics"][expid]['climos'][model][tag][mth] = f"{cache_root}/{caseid}/climo/{model}.{tag}/{fname}"
            
            # Seasonal files
            for climo_period, (start_m, end_m) in seasons_meta.items():
                fname = f"{caseid}_{climo_period}_{yyyy1}{start_m}_{yyyy2}{end_m}_{suffix}"
                diagnostics["diagnostics"][expid]['climos'][model][tag][climo_period] = f"{cache_root}/{caseid}/climo/{model}.{tag}/{fname}"

            # ANN files
            start_m, end_m = seasons_meta["ANN"]
            fname = f"{caseid}_ANN_{yyyy1}{start_m}_{yyyy2}{end_m}_{suffix}"
            diagnostics["diagnostics"][expid]['climos'][model][tag]['ANN'] = f"{cache_root}/{caseid}/climo/{model}.{tag}/{fname}"

# Write the structure to a YAML file
with open(root_path.joinpath(diagnostics_file), "w") as f:
    yaml.dump(diagnostics, f)
