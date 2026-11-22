import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from mpl_toolkits.mplot3d import Axes3D

# Parameters
num_points = 15000
radius = 10
speed = 0.02

# Generate spherical coordinates
phi = np.random.rand(num_points) * np.pi      # angle from z-axis
theta = np.random.rand(num_points) * 2 * np.pi  # angle in xy-plane
r = radius * np.random.rand(num_points) ** (1/3)  # cube root for uniform density

# Convert to Cartesian coordinates
x = r * np.sin(phi) * np.cos(theta)
y = r * np.sin(phi) * np.sin(theta)
z = r * np.cos(phi)

# Color based on distance from center
colors = plt.cm.viridis(r / max(r))

# Setup 3D plot
fig = plt.figure(figsize=(8,8))
ax = fig.add_subplot(111, projection='3d')
scat = ax.scatter(x, y, z, c=colors, s=1, alpha=0.8)
ax.set_xlim([-radius, radius])
ax.set_ylim([-radius, radius])
ax.set_zlim([-radius, radius])
ax.axis('off')

# Animation function: rotate points around z-axis
def update(frame):
    global theta
    theta += speed
    x = r * np.sin(phi) * np.cos(theta)
    y = r * np.sin(phi) * np.sin(theta)
    scat._offsets3d = (x, y, z)
    return scat,

# Animate
ani = FuncAnimation(fig, update, frames=360, interval=30, blit=False)

# To save as GIF or MP4:
# ani.save("3D_point_cloud_art.mp4", writer='ffmpeg', fps=30)

plt.show()
