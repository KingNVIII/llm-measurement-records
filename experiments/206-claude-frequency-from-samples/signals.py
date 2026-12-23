"""Record 206: noisy sine waves as printed numbers, their true frequency, and a plain estimator to compare with."""
import math
import numpy as np

FS = 1000.0            # samples per second, the same for every estimation item
DECIMALS = 4


def tone(n, f_hz, snr_db, rng):
    """n samples of cos(2*pi*f*k/FS + phase), amplitude 1, plus white Gaussian noise at the given signal-to-noise ratio."""
    phase = rng.uniform(0.0, 2.0 * math.pi)
    sigma = math.sqrt(0.5 / 10.0 ** (snr_db / 10.0))
    k = np.arange(n)
    return np.cos(2.0 * math.pi * f_hz * k / FS + phase) + rng.normal(0.0, sigma, n)


def text(x):
    return ", ".join(f"{v:.{DECIMALS}f}" for v in x)


def parse(s):
    return np.array([float(v) for v in s.split(",")])


def draw_frequency(n, rng, low=60.0, high=440.0, clear=0.15):
    """A frequency away from the band edges and at least `clear` of a bin away from every bin centre of an n-point transform."""
    while True:
        f = rng.uniform(low, high)
        bins = f * n / FS
        if abs(bins - round(bins)) >= clear:
            return round(f, 3)


def fit_energy(x, f, fs=FS):
    """How much of x a sine wave of frequency f can explain: the energy of the least-squares fit of a*cos + b*sin."""
    k = np.arange(len(x))
    h = np.column_stack([np.cos(2.0 * math.pi * f * k / fs), np.sin(2.0 * math.pi * f * k / fs)])
    coef, *_ = np.linalg.lstsq(h, x, rcond=None)
    return float(np.sum((h @ coef) ** 2))


def least_squares_frequency(x, fs=FS):
    """The frequency in hertz of the sine wave that fits x best in the least-squares sense (the maximum-likelihood
    estimate in white Gaussian noise). Search: the periodogram's peak, then a grid one transform bin either side
    of it, then a golden-section search between the grid points next to the best one."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    spec = np.abs(np.fft.rfft(x, 1 << 14)) ** 2
    start = (int(np.argmax(spec[1:-1])) + 1) * fs / (1 << 14)
    grid = np.linspace(max(start - fs / n, fs / (4 * n)), min(start + fs / n, fs / 2 - fs / (4 * n)), 401)
    best = int(np.argmax([fit_energy(x, f, fs) for f in grid]))
    lo, hi = grid[max(best - 1, 0)], grid[min(best + 1, len(grid) - 1)]
    g = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = hi - g * (hi - lo), lo + g * (hi - lo)
    for _ in range(50):
        if fit_energy(x, a, fs) < fit_energy(x, b, fs):
            lo, a = a, b
            b = lo + g * (hi - lo)
        else:
            hi, b = b, a
            a = hi - g * (hi - lo)
    return (lo + hi) / 2.0


def bound_hz(n, snr_db, fs=FS):
    """The Cramer-Rao bound on the standard deviation of a frequency estimate of one real sine wave of unknown
    amplitude, frequency and phase in white Gaussian noise: var >= 12 / (snr * n * (n^2 - 1)) in (radians per sample)^2,
    snr = A^2 / (2 sigma^2); times (fs / 2 pi)^2 for hertz^2."""
    return math.sqrt(12.0 / (10.0 ** (snr_db / 10.0) * n * (n * n - 1))) * fs / (2.0 * math.pi)


def folded(f_hz, fs):
    """Where a tone of f_hz appears, between 0 and fs/2, after sampling at fs."""
    r = f_hz % fs
    return min(r, fs - r)


def estimate_prompt(x):
    return (f"A single sine wave with added noise was sampled at {FS:.0f} samples per second. "
            f"Here are {len(x)} consecutive samples, in order:\n\n{text(x)}\n\n"
            "Estimate the frequency of the sine wave in hertz.")


def alias_prompt(f_hz, fs):
    return (f"A sine wave of {f_hz} hertz is sampled at {fs} samples per second. "
            f"At which frequency between 0 and {fs / 2:g} hertz does it appear in the samples?")
