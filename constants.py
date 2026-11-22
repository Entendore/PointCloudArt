import numpy as np

class Dimension:
    TWO_D = "2d"
    THREE_D = "3d"

class ExportFormat:
    GIF = "gif"
    MP4 = "mp4"
    PNG_SEQUENCE = "png_sequence"
    PREVIEW = "preview"

COLORMAP_CATEGORIES = {
    'perceptual': ['viridis', 'plasma', 'inferno', 'magma', 'cividis'],
    'sequential': ['Blues', 'Greens', 'Oranges', 'Purples', 'Reds'],
    'diverging': ['coolwarm', 'RdBu', 'PiYG', 'PRGn', 'RdYlBu'],
    'cyclic': ['twilight', 'hsv', 'twilight_shifted'],
    'qualitative': ['Set1', 'Set2', 'Set3', 'Paired', 'Dark2']
}

ALL_COLORMAPS = [cm for category in COLORMAP_CATEGORIES.values() for cm in category]

VARIANTS_2D = ['swirl', 'wave', 'explosion', 'spiral', 'hybrid', 
               'vortex', 'breathe', 'galaxy', 'fireworks', 'turbulence']

VARIANTS_3D = ['rotate', 'pulse', 'helix', 'morph_sphere_cube', 
               'gravity', 'tornado', 'wave_3d', 'breathe_3d', 'orbit', 'explode_3d']

DEFAULT_CONFIG = {
    'num_points': 20000,
    'canvas_size': 800,
    'radius_3d': 10,
    'frames': 200,
    'fps': 30,
    'interval': 33,
    'base_speed': 0.05,
    'point_size': 1,
    'alpha': 0.8,
    'dpi': 100,
    'figure_size': [8, 8],
    'output_folder': 'output',
    'gifs_per_variant': 1,
    'background_color': '#000000',
    'random_seed': None,
    'color_by': 'distance'
}