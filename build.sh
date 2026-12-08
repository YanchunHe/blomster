#!/usr/bin/env -S -i bash
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$SCRIPT_DIR"

user=${USER:-$(whoami)}
recipe_file="$SCRIPT_DIR/recipe.yml"

if [[ ! -f "$recipe_file" ]]; then
  echo "ERROR: recipe not found: $recipe_file" >&2
  exit 1
fi

# activate conda
set +u
activated=false
for conda_sh in \
  "/conda/miniconda3/etc/profile.d/conda.sh" \
  "/cluster/software/Miniforge3/24.1.2-0/etc/profile.d/conda.sh"
do
  if [ -f "${conda_sh}" ]; then
    . "${conda_sh}"
    activated=true
    break
  fi
done
if [[ "$activated" != true ]] || ! command -v conda >/dev/null 2>&1; then
  echo "ERROR: could not find or initialize conda." >&2
  exit 1
fi

conda_env=/nird/datalake/NS16000B/blomster-env
if [[ ! -d "$conda_env" ]]; then
  echo "ERROR: conda environment not found: $conda_env" >&2
  exit 1
fi
conda activate "$conda_env"
set -u

# sanity check for command availability
for required_command in yq python jupyter-book rsync; do
  if ! command -v "$required_command" >/dev/null 2>&1; then
    echo "ERROR: required command not found: $required_command" >&2
    exit 1
  fi
done

# parse experiments info
caseid=$(yq -r '.experiments | keys | .[0]' "$recipe_file")
if [[ -z "$caseid" || "$caseid" == "null" ]]; then
  echo "ERROR: no experiment found in $recipe_file" >&2
  exit 1
fi

year_start=$(yq -r --arg case "$caseid" '.experiments[$case].year_start' "$recipe_file")
year_end=$(yq -r --arg case "$caseid" '.experiments[$case].year_end' "$recipe_file")
www_root=$(yq -r '.jupyterbook.www_root' "$recipe_file")

if [[ -z "$year_start" || "$year_start" == "null" ]] ||
   [[ -z "$year_end" || "$year_end" == "null" ]]; then
  echo "ERROR: experiment '$caseid' is missing year_start or year_end" >&2
  exit 1
fi
if [[ ! "$year_start" =~ ^[0-9]+$ || ! "$year_end" =~ ^[0-9]+$ ]]; then
  echo "ERROR: experiment '$caseid' year_start/year_end must be integers" >&2
  exit 1
fi
if ((10#$year_start > 10#$year_end)); then
  echo "ERROR: experiment '$caseid' has year_start after year_end" >&2
  exit 1
fi
if [[ -z "$www_root" || "$www_root" == "null" || "$www_root" != /* ]]; then
  echo "ERROR: jupyterbook.www_root must be an absolute path" >&2
  exit 1
fi

project=$(printf '%s\n' "$www_root" | grep -oP 'NS[0-9]+K' | tr '[:upper:]' '[:lower:]')
if [[ -z "$project" ]]; then
  echo "ERROR: could not determine project storage ID from $www_root" >&2
  exit 1
fi

if echo $www_root | grep 'datalake' >/dev/null 2>&1 ; then
  dataservice='datalake'
else
  dataservice='datapeak'
fi

# set permission
umask 002

# generate TOC and inject parameters to notebooks
python configure.py
python compute_climo.py

# build the book
jupyter-book clean notebooks --all
jupyter-book build --config ./_config.yml -qq -n notebooks

# Backup configs
execute_dir=_build/jupyter_execute
mkdir -p "$execute_dir"
cp "$recipe_file" _config.yml notebooks/_toc.yml notebooks/diagnostics.yml "$execute_dir/"

# Publish
html_dir=_build/html
if [[ ! -d "$html_dir" ]]; then
  echo "ERROR: Jupyter Book output not found: $html_dir" >&2
  exit 1
fi

chmod -R g+w "$html_dir"
www_sub="$caseid/yrs${year_start}to${year_end}"
publish_dir="$www_root/$www_sub"

if mkdir -p "$publish_dir" 2>/dev/null && [[ -w "$publish_dir" ]]; then
  rsync -au --delete --remove-source-files "$html_dir/" "$publish_dir/"
  echo 'Generated diagnostics are at:'
  echo "https://${project}.web.sigma2.no/${dataservice}/diagnostics/blomster/$user/$www_sub"
else
  echo "You do not have write permission to $publish_dir."
  echo "Generated diagnostics is under:"
  echo "$SCRIPT_DIR/$html_dir"
fi

