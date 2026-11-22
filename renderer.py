import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import logging
import time
from pathlib import Path
from models import AnimationParams, AnimationMetadata
from generator import PointCloudGenerator

class AnimationRenderer:
    def __init__(self, params: AnimationParams, logger: logging.Logger = None):
        self.params = params
        self.logger = logger or logging.getLogger(__name__)
        self.generator = PointCloudGenerator(params, logger)
        self.fig = self.ax = self.scat = None

    def _setup_figure(self):
        p = self.params
        if p.dimension == "2d":
            self.fig, self.ax = plt.subplots(figsize=p.figure_size, dpi=p.dpi, facecolor=p.background_color)
            self.ax.set_facecolor(p.background_color)
            self.ax.axis('off')
            self.ax.set_xlim(0, p.canvas_size)
            self.ax.set_ylim(0, p.canvas_size)
            self.ax.set_aspect('equal')
            self.scat = self.ax.scatter(
                self.generator.x, self.generator.y, 
                s=p.point_size, c=self.generator.colors, 
                alpha=p.alpha, edgecolors='none'
            )
        else:
            self.fig = plt.figure(figsize=p.figure_size, dpi=p.dpi, facecolor=p.background_color)
            self.ax = self.fig.add_subplot(111, projection='3d')
            self.ax.set_facecolor(p.background_color)
            R = p.radius_3d
            self.ax.set_xlim(-R, R)
            self.ax.set_ylim(-R, R)
            self.ax.set_zlim(-R, R)
            self.ax.axis('off')
            self.ax.grid(False)
            self.ax.xaxis.pane.fill = False
            self.ax.yaxis.pane.fill = False
            self.ax.zaxis.pane.fill = False
            self.scat = self.ax.scatter(
                self.generator.x, self.generator.y, self.generator.z,
                s=p.point_size, c=self.generator.colors,
                alpha=p.alpha, edgecolors='none'
            )
        plt.tight_layout(pad=0)

    def _update_frame(self, frame):
        coords = self.generator.update(frame)
        if self.params.dimension == "2d":
            self.scat.set_offsets(np.c_[coords[0], coords[1]])
        else:
            self.scat._offsets3d = coords
        return self.scat,

    def render(self, output_path: Path, fmt: str) -> AnimationMetadata:
        start_time = time.time()
        self._setup_figure()
        blit = self.params.dimension == "2d"
        ani = FuncAnimation(
            self.fig, self._update_frame, 
            frames=self.params.frames, 
            interval=self.params.interval, 
            blit=blit
        )
        file_size = 0

        if fmt == "preview":
            plt.show()
        elif fmt == "gif":
            ani.save(str(output_path), writer=PillowWriter(fps=self.params.fps), dpi=self.params.dpi)
            file_size = output_path.stat().st_size if output_path.exists() else 0
        elif fmt == "mp4":
            try:
                ani.save(str(output_path), writer='ffmpeg', fps=self.params.fps, dpi=self.params.dpi)
                file_size = output_path.stat().st_size if output_path.exists() else 0
            except Exception as e:
                self.logger.warning(f"MP4 failed, falling back to GIF: {e}")
                output_path = output_path.with_suffix('.gif')
                ani.save(str(output_path), writer=PillowWriter(fps=self.params.fps), dpi=self.params.dpi)
                file_size = output_path.stat().st_size if output_path.exists() else 0
        elif fmt == "png_sequence":
            out_dir = output_path.parent / output_path.stem
            out_dir.mkdir(parents=True, exist_ok=True)
            for i, _ in enumerate(ani):
                self.fig.savefig(
                    str(out_dir / f"frame_{i:04d}.png"), 
                    dpi=self.params.dpi, 
                    facecolor=self.params.background_color
                )
            file_size = sum(f.stat().st_size for f in out_dir.glob('*.png'))

        plt.close(self.fig)
        return AnimationMetadata(
            filename=output_path.name if fmt != "png_sequence" else f"{output_path.stem}/",
            variant=self.params.variant,
            dimension=self.params.dimension,
            colormap=self.params.colormap,
            num_points=self.params.num_points,
            frames=self.params.frames,
            fps=self.params.fps,
            generation_time=time.time() - start_time,
            file_size=file_size,
            parameters=vars(self.params)
        )