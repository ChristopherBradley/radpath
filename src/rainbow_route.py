# +
# # !pip install jupyter jupytext networkx matplotlib ipympl
# -


import matplotlib
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np

# %matplotlib widget
print(matplotlib.get_backend())

# Load the background image
background_image = mpimg.imread('../data/map.png')

# +
fig, ax = plt.subplots()
ax.plot(np.random.rand(10))

def onclick(event):
    print('%s click: button=%d, x=%d, y=%d, xdata=%f, ydata=%f' %
          ('double' if event.dblclick else 'single', event.button,
           event.x, event.y, event.xdata, event.ydata))

cid = fig.canvas.mpl_connect('button_press_event', onclick)

# +
# Load the background image
background_image = mpimg.imread('..data/map.png')

# Create the figure and axes
fig, ax = plt.subplots(figsize=(10, 8))
ax.imshow(background_image)
ax.axis('off')

# Data structures to store circles and lines
circles = []
lines = []
connections = []

# Interactive variables
start_circle = None
end_circle = None

def find_closest_circle(x, y):
    """Find the closest circle to a point (x, y)."""
    for circle in circles:
        cx, cy = circle.center
        distance = np.sqrt((cx - x) ** 2 + (cy - y) ** 2)
        if distance < 10:  # Radius threshold
            return circle
    return None

def on_click(event):
    """Handle mouse click events."""
    global start_circle

    if event.inaxes != ax:
        return

    # Check if clicking on an existing circle
    circle = find_closest_circle(event.xdata, event.ydata)
    if circle:
        # Remove circle if it exists
        circles.remove(circle)
        circle.remove()
    else:
        # Add new circle
        new_circle = Circle((event.xdata, event.ydata), 10, color='blue', alpha=0.7)
        circles.append(new_circle)
        ax.add_patch(new_circle)
    
    start_circle = circle
    fig.canvas.draw()

def on_release(event):
    """Handle mouse release events."""
    global start_circle, end_circle

    if event.inaxes != ax:
        return

    end_circle = find_closest_circle(event.xdata, event.ydata)

    if start_circle and end_circle and start_circle != end_circle:
        # Check if the line already exists
        connection = (start_circle, end_circle)
        if connection in connections or (end_circle, start_circle) in connections:
            # Remove existing line
            for line in lines:
                if line.get_data() == ([start_circle.center[0], end_circle.center[0]],
                                       [start_circle.center[1], end_circle.center[1]]):
                    lines.remove(line)
                    line.remove()
                    break
            connections.remove(connection)
        else:
            # Add a new line
            new_line = Line2D([start_circle.center[0], end_circle.center[0]],
                              [start_circle.center[1], end_circle.center[1]], color='red')
            lines.append(new_line)
            connections.append(connection)
            ax.add_line(new_line)
    
    start_circle = None
    end_circle = None
    fig.canvas.draw()

# Connect events
fig.canvas.mpl_connect('button_press_event', on_click)
fig.canvas.mpl_connect('button_release_event', on_release)

plt.show()

# -


# !ls ..
