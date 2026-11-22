import json
import logging
import time
import numpy as np
from pathlib import Path
from models import AnimationParams
from constants import DEFAULT_CONFIG, VARIANTS_2D, VARIANTS_3D, ALL_COLORMAPS
from renderer import AnimationRenderer

class PointCloudStudio:
    def __init__(self, config: dict = None, logger: logging.Logger = None):
        self.config = {**DEFAULT_CONFIG, **(config or {})}
        self.logger = logger or self._setup_logger()
        self.metadata = []
        self.output_folder = Path(self.config['output_folder'])

    def _setup_logger(self):
        logger = logging.getLogger('PointCloudStudio')
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
            logger.addHandler(handler)
        return logger

    def _get_variants(self, dim: str) -> list:
        return VARIANTS_2D if dim == "2d" else VARIANTS_3D

    def generate_single(self, variant: str, dimension: str, output_name: str = None,
                        colormap: str = None, fmt: str = "gif", seed: int = None) -> dict:
        self.output_folder.mkdir(parents=True, exist_ok=True)
        if output_name is None:
            ext = 'gif' if fmt == "gif" else 'mp4' if fmt == "mp4" else ''
            output_name = f"{dimension}_{variant}_{int(time.time())}.{ext}"

        params = AnimationParams(
            variant=variant, dimension=dimension,
            colormap=colormap or np.random.choice(ALL_COLORMAPS),
            seed=seed or self.config.get('random_seed'),
            color_by=self.config.get('color_by', 'distance'),
            num_points=self.config['num_points'],
            canvas_size=self.config['canvas_size'],
            radius_3d=self.config['radius_3d'],
            frames=self.config['frames'],
            fps=self.config['fps'],
            interval=self.config['interval'],
            base_speed=self.config['base_speed'],
            point_size=self.config['point_size'],
            alpha=self.config['alpha'],
            dpi=self.config['dpi'],
            figure_size=self.config['figure_size'],
            background_color=self.config['background_color']
        )

        self.logger.info(f"Generating {dimension} {variant} [{fmt.upper()}]...")
        renderer = AnimationRenderer(params, self.logger)
        meta = renderer.render(self.output_folder / output_name, fmt)
        self.metadata.append(meta)
        self.logger.info(f"  -> Saved: {meta.filename} in {meta.generation_time:.2f}s")
        return meta

    def generate_collection(self, dimensions: list = None, variants: list = None,
                            num_per_variant: int = None, fmt: str = "gif") -> list:
        dimensions = dimensions or ["2d", "3d"]
        num_per_variant = num_per_variant or self.config['gifs_per_variant']
        total = sum(len(variants or self._get_variants(d)) for d in dimensions) * num_per_variant

        self.logger.info(f"Starting batch: {total} animations")
        count = 0
        for dim in dimensions:
            for var in (variants or self._get_variants(dim)):
                for i in range(num_per_variant):
                    count += 1
                    ext = 'gif' if fmt == "gif" else 'mp4' if fmt == "mp4" else ''
                    self.generate_single(var, dim, f"{dim}_{var}_{i+1}.{ext}", fmt=fmt)
                    self.logger.info(f"  Progress: {count/total*100:.1f}%")
        return self.metadata

    def save_metadata(self, filename: str = 'collection_metadata.json'):
        with open(self.output_folder / filename, 'w') as f:
            json.dump([vars(m) for m in self.metadata], f, indent=4)

    def save_config(self, filename: str = 'config.json'):
        with open(self.output_folder / filename, 'w') as f:
            json.dump(self.config, f, indent=4)

    def load_config(self, path: str):
        with open(path, 'r') as f:
            self.config = {**DEFAULT_CONFIG, **json.load(f)}

    def print_summary(self):
        print("\n" + "=" * 60 + "\nGENERATION SUMMARY\n" + "=" * 60)
        if not self.metadata:
            return print("No animations generated.")
        stats = {}
        for m in self.metadata:
            k = f"{m.dimension}_{m.variant}"
            stats.setdefault(k, {'count': 0, 'time': 0, 'size': 0})
            stats[k]['count'] += 1
            stats[k]['time'] += m.generation_time
            stats[k]['size'] += m.file_size

        print(f"{'Dim':<6} {'Variant':<18} {'Count':<8} {'Avg Time':<12} {'Size':<10}")
        print("-" * 60)
        for k, d in stats.items():
            dim, var = k.split('_', 1)
            print(f"{dim:<6} {var:<18} {d['count']:<8} {d['time']/d['count']:.2f}s{'':<5} {d['size']/(1024**2):.2f}MB")
        print("=" * 60 + "\n")