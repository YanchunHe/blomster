def load(grid_file='grid.nc', grid_name='pmask'):
    import xarray as xr
    """
    Load grid data of BLOM.

    Args:
        grid_file (str): Path to the grid file.
        grid_name (str): Grid name (e.g., grid_name='plat').

    Returns:
        grid: grid data as an xarray DataArray.
    """
    with xr.open_dataset(grid_file) as ds:
        grid = ds[grid_name]

    return grid

def corners_to_vertices(c):
        """
    Convert cell corners to grid vertices.

    The input stores the four corners of every grid cell, while many
    operations (e.g. plotting, interpolation) need values at the grid
    vertices. This function reconstructs the (y+1, x+1) vertex array by
    taking the SW corner of each cell plus the last row and last column
    of corners so that the full vertex grid is covered.

    Parameters
    ----------
    c : numpy.ndarray
        Cell corners with shape ``(4, ny, nx)``, ordered as
        ``[SW, SE, NE, NW]`` (counter-clockwise starting at the
        south-west corner).

    Returns
    -------
    v : numpy.ndarray
        Grid vertices with shape ``(ny + 1, nx + 1)`` and the same dtype
        as ``c``.

    Notes
    -----
    Mapping of corners to vertices:

    - ``v[:-1, :-1]`` <- SW corner of each cell
    - ``v[:-1, -1]``  <- SE corner of the easternmost column
    - ``v[-1, :-1]``  <- NW corner of the northernmost row
    - ``v[-1, -1]``   <- NE corner of the north-east cell
    """
    import numpy as np
    ny, nx = c.shape[1:]
    v = np.empty((ny + 1, nx + 1), dtype=c.dtype)
    v[:-1, :-1] = c[0, :, :]
    v[:-1, -1] = c[1, :, -1]
    v[-1, :-1] = c[3, -1, :]
    v[-1, -1] = c[2, -1, -1]
    return v

def read_strait_indices(filename, strait_name):
    """
    Read a text data file and return indices/flags for a given strait section.

    Parameters
    ----------
    filename : str
        Path to the text data file.
    strait_name : str
        Name of the strait section (e.g. "florida_bahamas_strait").

    Returns
    -------
    i_index : list[int]
        First column (i-index).
    j_index : list[int]
        Second column (j-index).
    uflag : list[int]
        Third column.
    vflag : list[int]
        Fourth column.
    """
    i_index, j_index, uflag, vflag = [], [], [], []
    current = None

    with open(filename, "r") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue

            # Section header
            if stripped.lower().startswith("name:"):
                current = stripped.split(":", 1)[1].strip()
                continue

            # Data lines only for the requested strait
            if current == strait_name:
                parts = stripped.split()
                if len(parts) != 4:
                    raise ValueError(
                        f"Expected 4 columns, got {len(parts)} in line: {stripped!r}"
                    )
                try:
                    a, b, c, d = (int(p) for p in parts)
                except ValueError:
                    raise ValueError(f"Non-integer value in line: {stripped!r}")
                i_index.append(a)
                j_index.append(b)
                uflag.append(c)
                vflag.append(d)

    if not i_index:
        raise ValueError(f"Strait section {strait_name!r} not found in {filename!r}")

    return i_index, j_index, uflag, vflag
