# load tile folders into one array; returns (array, west E, north N, pixel)
import numpy as np, tifffile, glob, os
def mosaic(folder, tp, px, E0=-756647.335, N0=-1044345.051, half=None):
    fs = glob.glob(folder + '/*.tif'); ij = [tuple(map(int, os.path.basename(f)[:-4].split('_'))) for f in fs]
    ni = max(i for i, j in ij) + 1; nj = max(j for i, j in ij) + 1
    A = np.full((nj*tp, ni*tp), np.nan, np.float32)
    for f, (i, j) in zip(fs, ij):
        a = tifffile.imread(f).astype(np.float32); a[a < -1000] = np.nan; A[j*tp:(j+1)*tp, i*tp:(i+1)*tp] = a
    return A, E0 - half, N0 + half, px
