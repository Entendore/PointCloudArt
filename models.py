from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional

@dataclass
class AnimationParams:
    """Parameters for a single animation"""
    variant: str
    dimension: str
    num_points: int = 20000
    canvas_size: int = 800
    radius_3d: float = 10
    frames: int = 200
    fps: int = 30
    interval: int = 33
    base_speed: float = 0.05
    point_size: float = 1
    alpha: float = 0.8
    dpi: int = 100
    figure_size: List[float] = field(default_factory=lambda: [8, 8])
    background_color: str = '#000000'
    colormap: str = 'viridis'
    color_by: str = 'distance'
    seed: Optional[int] = None

@dataclass
class AnimationMetadata:
    """Metadata for a generated animation"""
    filename: str
    variant: str
    dimension: str
    colormap: str
    num_points: int
    frames: int
    fps: int
    generation_time: float
    file_size: int = 0
    parameters: Dict = field(default_factory=dict)