# +
# # !pip install jupyter jupytext networkx matplotlib ipympl
# -


import matplotlib
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np
import sys

# +
# %matplotlib widget

print(matplotlib.get_backend())
# -

# Load the background image
background_image = mpimg.imread('../data/map.png')

# +
# Image 
image_width = background_image.shape[1]
image_height = background_image.shape[0]

# 11x8 is the largest figure size that fits fully inside my screen
max_figure_width = 11
max_figure_height = 8

image_width, image_height

# +
if image_width/image_height < max_figure_width/max_figure_height:
    print("height is the limiting factor")
    figure_height = max_figure_height
    figure_width = max_figure_height * image_width/image_height
else:  
    print("width is the limiting factor")
    figure_width = max_figure_width
    figure_height = max_figure_width * image_height/image_width
    
figure_width, figure_height

# +
# Create the figure and axes
print("Starting up")

matplotlib.pyplot.close()
fig, ax = plt.subplots(figsize=(figure_width, figure_height))  
ax.imshow(background_image)
ax.axis('off')

# Adjustable variables
circle_size = 15

# Data structures to store circles and lines
circles = []
lines = []
connections = []

# Interactive variables
last_press = None
last_line = None
new_circle = True

def find_closest_circle(x, y):
    """Find the closest circle to a point (x, y)."""
    for circle in circles:
        cx, cy = circle.center
        distance = np.sqrt((cx - x) ** 2 + (cy - y) ** 2)
        if distance < circle_size:  # Radius threshold
            return circle
    return None

def draw_circle(x, y):
    """Draw a new circle and add it to the list"""
    new_circle = Circle(
        (x, y), 
        circle_size, 
        facecolor='none', 
        edgecolor='black',
        linewidth=1 
    )
    circles.append(new_circle)
    ax.add_patch(new_circle)    
    fig.canvas.draw()
    return new_circle

def on_click(event):
    """Handle mouse click events."""
    global new_circle, last_press
    
    # 0. Draw a new circle if there isn't one here already
    circle = find_closest_circle(event.xdata, event.ydata)
    new_circle = circle is None
    if new_circle:
        circle = draw_circle(event.xdata, event.ydata)
    last_press = circle

def on_release(event):
    """Handle mouse release events."""
    global last_press 
    circle = find_closest_circle(event.xdata, event.ydata)

    with open("debug_log.txt", "a") as log_file:
        log_file.write(f"Release: {circle}")

    # 1. If the circle isn't new then delete it
    if circle is not None and last_press.center == circle.center:
        if new_circle:
            return
        else:
            circles.remove(circle)
            circle.remove()
            fig.canvas.draw()
            return

    # 2. Draw a new circle if there isn't one here already
    if circle is None:
        circle = draw_circle(event.xdata, event.ydata)



# Connect events
fig.canvas.mpl_connect('button_press_event', on_click)
fig.canvas.mpl_connect('button_release_event', on_release)

plt.show()

print("Setup complete")

# -











new_circle = Circle(
    (5, 5), 
    circle_size, 
    facecolor='none', 
    edgecolor='black',
    linewidth=1 
)


new_circle.center
