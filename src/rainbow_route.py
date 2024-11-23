# +
# # !pip install jupyter jupytext networkx matplotlib ipympl
# -


import matplotlib
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np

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
        log_file.write("Mouse Release\n")

    # 1. Draw a new circle if there isn't one here already
    if circle is None:
        circle = draw_circle(event.xdata, event.ydata)
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Drawing a new circle\n")

    
    # 2. If the circle isn't new then delete it
    connected = circle in [c[0] for c in connections] or circle in [c[1] for c in connections]
    if not new_circle and last_press.center == circle.center and not connected:
        circles.remove(circle)
        circle.remove()
        fig.canvas.draw()
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Removing a circle\n")
        return

    connection = None
    if (last_press, circle) in connections:
        connection = (last_press, circle)
    if (circle, last_press) in connections:
        connection = (circle, last_press)
    
    # 3. Draw a new line if there isn't one here already
    if connection is None :
        new_line = Line2D([last_press.center[0], circle.center[0]],
                          [last_press.center[1], circle.center[1]], 
                          color='black')
        lines.append(new_line)
        connections.append((last_press, circle))
        ax.add_line(new_line)
        fig.canvas.draw()
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Drawing a new line\n")
        
    # #4. If the line isn't new then delete it    
    else:
        current_line = ([connection[0].center[0], connection[1].center[0]],
                                   [connection[0].center[1], connection[1].center[1]])
        for line in lines:
            if line.get_data() == current_line:
                lines.remove(line)
                line.remove()
                break
        connections.remove(connection)
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Removing a line\n")

    with open("debug_log.txt", "a") as log_file:
        log_file.write(f"Circles {circles}\n")
        log_file.write(f"Connections {lines}\n")
        log_file.write(f"Lines {connections}\n")

def on_key(event):
    if event.key == 'enter':
        calculate_route()

def calculate_route():
    if connections == []:
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Cannot calculate route for an empty network")
        return

    # edges = 
    # double_edges = choose_double_edges(edges)
    # path, colours = euler_path(edges, double_edges)


# Connect events
fig.canvas.mpl_connect('button_press_event', on_click)
fig.canvas.mpl_connect('button_release_event', on_release)
cid = fig.canvas.mpl_connect('key_press_event', on_key)

plt.show()

print("Setup complete")

# -


lines

lines[0].get_data()

connections[0][0].center

edges = [[connection[0].center, connection[1].center] for connection in connections]

edges


