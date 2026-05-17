import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation

size = 200

# A smooth "field universe" with tiny random differences
U = np.random.rand(size, size) * 0.1

# Add one disturbance in the centre
U[size//2-5:size//2+5, size//2-5:size//2+5] = 1.0

a = 0.2   # neighbour influence
b = 0.03  # internal reaction

def laplacian(U):
    return (
        np.roll(U, 1, axis=0) +
        np.roll(U, -1, axis=0) +
        np.roll(U, 1, axis=1) +
        np.roll(U, -1, axis=1) -
        4 * U
    )

def step(U):
    U = U + a * laplacian(U) + b * U * (1 - U)
    return np.clip(U, 0, 1)

fig, ax = plt.subplots()
img = ax.imshow(U, interpolation="nearest")
ax.axis("off")

def update(frame):
    global U
    U = step(U)
    img.set_data(U)
    return [img]

ani = animation.FuncAnimation(fig, update, frames=1000, interval=40)
plt.show()
