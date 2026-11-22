import numpy as np
import matplotlib.pyplot as plt
import logging
from models import AnimationParams

class PointCloudGenerator:
    def __init__(self, params: AnimationParams, logger: logging.Logger = None):
        self.params = params
        self.logger = logger or logging.getLogger(__name__)
        self.theta = self.phi = self.r = self.x = self.y = self.z = self.colors = None
        self._init_points()

    def _init_points(self):
        if self.params.seed is not None:
            np.random.seed(self.params.seed)
        
        n = self.params.num_points
        if self.params.dimension == "2d":
            self.theta = np.random.rand(n) * 2 * np.pi
            self.r = np.sqrt(np.random.rand(n)) * self.params.canvas_size / 2
            self._calc_2d()
        else:
            self.phi = np.random.rand(n) * np.pi
            self.theta = np.random.rand(n) * 2 * np.pi
            self.r = self.params.radius_3d * np.random.rand(n) ** (1/3)
            self._calc_3d()
        self._calc_colors()

    def _calc_2d(self):
        c = self.params.canvas_size / 2
        self.x = c + self.r * np.cos(self.theta)
        self.y = c + self.r * np.sin(self.theta)

    def _calc_3d(self):
        self.x = self.r * np.sin(self.phi) * np.cos(self.theta)
        self.y = self.r * np.sin(self.phi) * np.sin(self.theta)
        self.z = self.r * np.cos(self.phi)

    def _calc_colors(self):
        cmap = plt.get_cmap(self.params.colormap)
        if self.params.color_by == 'angle':
            norm = self.theta / (2 * np.pi)
        elif self.params.color_by == 'height' and self.params.dimension == "3d":
            norm = (self.z + self.params.radius_3d) / (2 * self.params.radius_3d)
        elif self.params.color_by == 'random':
            norm = np.random.rand(len(self.r))
        else:  # distance
            norm = self.r / (np.max(self.r) if np.max(self.r) > 0 else 1)
        self.colors = cmap(np.clip(norm, 0, 1))

    def _update_2d(self, frame):
        s = self.params.base_speed
        r_max = np.max(self.r) if np.max(self.r) > 0 else 1
        v = self.params.variant

        if v == 'swirl': 
            self.theta += s * (1 + self.r / r_max)
        elif v == 'wave': 
            self.r += np.sin(frame / 5 + self.r * 0.01) * s * 2
        elif v == 'explosion': 
            self.r += s * 3
        elif v == 'spiral': 
            self.theta += s * 2
            self.r += np.sin(frame / 10) * 0.5
        elif v == 'hybrid': 
            self.theta += s * (1 + self.r / r_max)
            self.r += np.sin(frame / 5 + self.r * 0.01) * s * 2
        elif v == 'vortex': 
            self.theta += s * 3 / (1 + self.r / r_max)
            self.r -= s * 0.1
        elif v == 'breathe':
            b = 1 + 0.3 * np.sin(frame / 10)
            self.r = np.sqrt(np.random.rand(self.params.num_points)) * (self.params.canvas_size / 2) * b
        elif v == 'galaxy':
            af = 3 + np.sin(self.theta * 3 + frame * s) * 2
            self.theta += s * af / (1 + self.r / r_max)
            self.r += np.sin(self.theta * 2 + frame * 0.05) * 0.3
        elif v == 'fireworks':
            if frame < 10: 
                self.r = np.random.rand(self.params.num_points) * frame * 10
            else: 
                self.r += s * 2
                self.r *= 0.98
        elif v == 'turbulence':
            nx = np.sin(frame * 0.1 + self.theta * 5) * s * 3
            ny = np.cos(frame * 0.1 + self.r * 0.1) * s * 3
            c = self.params.canvas_size / 2
            self.x += nx
            self.y += ny
            dx, dy = self.x - c, self.y - c
            self.r = np.sqrt(dx**2 + dy**2)
            self.theta = np.arctan2(dy, dx)
        self._calc_2d()
        return self.x, self.y

    def _update_3d(self, frame):
        s = self.params.base_speed
        r_max = np.max(self.r) if np.max(self.r) > 0 else 1
        v = self.params.variant

        if v == 'rotate': 
            self.theta += s
        elif v == 'pulse':
            p = 1 + 0.3 * np.sin(frame / 10)
            self.r *= p if frame == 0 else (p / (1 + 0.3 * np.sin((frame-1) / 10)))
        elif v == 'helix': 
            self.theta += s
            self.phi += s * 0.5
            self.z += s * 2
        elif v == 'morph_sphere_cube':
            t = (np.sin(frame / 20) + 1) / 2
            n = self.params.num_points
            R = self.params.radius_3d
            cx = np.random.choice([-1, 1], n) * R * np.random.rand(n) ** (1/3)
            cy = np.random.choice([-1, 1], n) * R * np.random.rand(n) ** (1/3)
            cz = np.random.choice([-1, 1], n) * R * np.random.rand(n) ** (1/3)
            self.x = self.x*(1-t) + cx*t
            self.y = self.y*(1-t) + cy*t
            self.z = self.z*(1-t) + cz*t
        elif v == 'gravity':
            self.z -= s * 5
            mask = self.z < -self.params.radius_3d
            self.z[mask] = -2 * self.params.radius_3d - self.z[mask]
            self.z = np.clip(self.z, -self.params.radius_3d, self.params.radius_3d)
        elif v == 'tornado':
            self.theta += s * (1 + 2 * (self.z + self.params.radius_3d) / (2 * self.params.radius_3d))
            self.z += s
            self.z = np.where(self.z > self.params.radius_3d, -self.params.radius_3d, self.z)
        elif v == 'wave_3d': 
            self.z += np.sin(frame / 10 + self.theta * 2) * s * 5
            self.theta += s * 0.5
        elif v == 'breathe_3d':
            b = 1 + 0.2 * np.sin(frame / 10)
            self.r = self.params.radius_3d * np.random.rand(self.params.num_points) ** (1/3) * b
        elif v == 'orbit': 
            self.theta += s * (1 + np.sin(self.phi * 3) * 0.5)
            self.phi += s * 0.2
        elif v == 'explode_3d':
            self.r += s * 3
            self.theta += np.random.randn(self.params.num_points) * s * 0.1
            self.phi += np.random.randn(self.params.num_points) * s * 0.1
        self._calc_3d()
        return self.x, self.y, self.z

    def update(self, frame):
        if self.params.dimension == "2d":
            return self._update_2d(frame)
        else:
            return self._update_3d(frame)