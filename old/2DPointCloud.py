import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import os
import random
import json

# ---------- Config ----------
num_points = 20000
canvas_size = 800
frames = 200
speed = 0.05
gifs_per_variant = 5
output_folder = "point_cloud_gifs"
os.makedirs(output_folder, exist_ok=True)

# Colormap options
colormaps = ['plasma', 'viridis', 'inferno', 'magma', 'cividis', 'cool']

# Variants
variants = ['swirl', 'wave', 'explosion', 'spiral', 'hybrid']

# ---------- Helper Functions ----------
def init_points():
    theta = np.random.rand(num_points) * 2 * np.pi
    r = np.sqrt(np.random.rand(num_points)) * canvas_size / 2
    return theta, r

def get_colors(r):
    cmap_name = random.choice(colormaps)
    cmap = plt.get_cmap(cmap_name)
    return cmap(r / max(r))

def create_animation(variant, save_path):
    theta, r = init_points()
    colors = get_colors(r)

    x = canvas_size / 2 + r * np.cos(theta)
    y = canvas_size / 2 + r * np.sin(theta)

    fig, ax = plt.subplots(figsize=(8, 8), dpi=100)
    scat = ax.scatter(x, y, s=1, c=colors, alpha=0.8)  # <-- fixed here
    ax.axis('off')
    ax.set_xlim(0, canvas_size)
    ax.set_ylim(0, canvas_size)

    swirl_speed = speed * random.uniform(0.5, 1.5)
    wave_speed = speed * random.uniform(0.3, 0.7)
    explosion_speed = speed * random.uniform(3, 6)

    def update(frame):
        nonlocal theta, r
        if variant == 'swirl':
            theta += swirl_speed * (1 + r / max(r))
        elif variant == 'wave':
            r += np.sin(frame / 5 + r) * wave_speed
        elif variant == 'explosion':
            r += explosion_speed
        elif variant == 'spiral':
            theta += swirl_speed * 2
            r += np.sin(frame / 10) * 0.5
        elif variant == 'hybrid':
            theta += swirl_speed * (1 + r / max(r))
            r += np.sin(frame / 5 + r) * wave_speed
            r += np.sin(frame / 10) * 0.5

        x = canvas_size / 2 + r * np.cos(theta)
        y = canvas_size / 2 + r * np.sin(theta)
        scat.set_offsets(np.c_[x, y])
        return scat,

    ani = FuncAnimation(fig, update, frames=frames, interval=30, blit=True)
    ani.save(save_path, writer='pillow', fps=30)
    plt.close(fig)
    return save_path, variant, colors

# ---------- Generate Collection ----------
collection_metadata = []

for variant in variants:
    for i in range(gifs_per_variant):
        filename = f"{variant}_{i+1}.gif"
        path = os.path.join(output_folder, filename)
        print(f"Generating {filename} ...")
        gif_path, var_name, cmap_name = create_animation(variant, path)
        collection_metadata.append({
            'filename': filename,
            'variant': var_name,
            'colormap': cmap_name
        })

# Save metadata
with open(os.path.join(output_folder, 'collection_metadata.json'), 'w') as f:
    json.dump(collection_metadata, f, indent=4)

print("All GIFs generated in:", output_folder)
