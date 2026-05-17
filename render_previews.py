"""Render a still 2D heatmap and an animated GIF of the simulation."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import animation

size = 200
np.random.seed(0)
U = np.random.rand(size, size) * 0.1
U[size // 2 - 5:size // 2 + 5, size // 2 - 5:size // 2 + 5] = 1.0
a, b = 0.2, 0.03


def laplacian(U):
    return (np.roll(U, 1, 0) + np.roll(U, -1, 0)
            + np.roll(U, 1, 1) + np.roll(U, -1, 1) - 4 * U)


def step(U):
    U = U + a * laplacian(U) + b * U * (1 - U)
    return np.clip(U, 0, 1)


# Animation: 100 frames, 2 substeps each.
fig, ax = plt.subplots(figsize=(5, 5), dpi=100)
ax.axis("off")
im = ax.imshow(U, interpolation="nearest", cmap="viridis", vmin=0, vmax=1)


def update(_):
    global U
    for _ in range(2):
        U = step(U)
    im.set_data(U)
    return [im]


ani = animation.FuncAnimation(fig, update, frames=100, interval=40, blit=True)
ani.save("reaction_diffusion.gif", writer="pillow", fps=25)
print("Wrote reaction_diffusion.gif")

# Final still.
fig2, ax2 = plt.subplots(figsize=(5, 5), dpi=120)
ax2.axis("off")
ax2.imshow(U, interpolation="nearest", cmap="viridis", vmin=0, vmax=1)
fig2.savefig("reaction_diffusion_final.png", bbox_inches="tight", pad_inches=0)
print("Wrote reaction_diffusion_final.png")
