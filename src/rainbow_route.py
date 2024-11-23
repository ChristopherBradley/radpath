# +
# # !pip install jupyter jupytext networkx matplotlib ipympl scipy
# -


import matplotlib
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np

from double_edges import choose_double_edges
from euler_path import euler_path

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
route_lines = []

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
    if connection is None and last_press.center != circle.center:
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
        try:
            calculate_route()
        except Exception as e:
            with open("debug_log.txt", "a") as log_file:
                log_file.write(f"An error occurred: {str(e)}\n")

def calculate_route():
    with open("debug_log.txt", "a") as log_file:
        log_file.write("Calculating route\n")

    if connections == []:
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Cannot calculate route for an empty network\n")
        return

    edges = [[connection[0].center, connection[1].center] for connection in connections]
    double_edges = choose_double_edges(edges)
    path, colours = euler_path(edges, double_edges)
    
    with open("debug_log.txt", "a") as log_file:
        log_file.write(f"Colours {colours}\n")

    if path is None:
        with open("debug_log.txt", "a") as log_file:
            log_file.write("Disjoint Graph\n")
        return

    colour_map = plt.get_cmap('tab20').colors * 10
    rainbow = colour_map[6:8] + colour_map[2:6] + colour_map[0:2] + colour_map[8:]
    colour_ints = [[int(c*255) for c in colour] for colour in rainbow]
    colour_hex = ["#" + ''.join('%02x'%i for i in colour) for colour in colour_ints]


    with open("debug_log.txt", "a") as log_file:
        log_file.write(f"About to draw edges\n")
    # Draw each edge with it's given colours
    used_edges = set()
    for i, edge in enumerate(path):
        
        with open("debug_log.txt", "a") as log_file:
            log_file.write(f"Working on {i+1}/{len(path)}\n")
        gradient = np.array(edge[1]) - np.array(edge[0])
        unit_vector = gradient / np.linalg.norm(gradient)
        rotation_matrix = [[0, 1], [-1, 0]]
        if tuple(edge) in used_edges:
            rotation_matrix = [[0, -1], [1, 0]]
        new_vector = np.dot(rotation_matrix, unit_vector)
        dist = 3
        x_change = dist * new_vector[0]
        y_change = dist * new_vector[1]
        with open("debug_log.txt", "a") as log_file:
            log_file.write(f"Adding a line\n")
        new_line = Line2D([edge[0][0] + x_change, edge[1][0] + x_change],
                          [edge[0][1] + y_change, edge[1][1] + y_change], 
                          color=colour_hex[colours[i]])
        with open("debug_log.txt", "a") as log_file:
            log_file.write(f"Added a line {new_line}\n")
        route_lines.append(new_line)
        ax.add_line(new_line)
        used_edges.add(edge)
        
    fig.canvas.draw()
    with open("debug_log.txt", "a") as log_file:
        log_file.write(f"Finished drawing {colour_hex}\n")
    
# Connect events
fig.canvas.mpl_connect('button_press_event', on_click)
fig.canvas.mpl_connect('button_release_event', on_release)
cid = fig.canvas.mpl_connect('key_press_event', on_key)

plt.show()

print("Setup complete")

# -


edges

tuple(edge)  in used_edges

used_edges = set()
edge = edges[0]
gradient = np.array(edge[1]) - np.array(edge[0])
unit_vector = gradient / np.linalg.norm(gradient)
rotation_matrix = [[0, 1], [-1, 0]]
if tuple(edge) in used_edges:
    rotation_matrix = [[0, -1], [1, 0]]
new_vector = np.dot(rotation_matrix, unit_vector)
dist = 3
x_change = dist * new_vector[0]
y_change = dist * new_vector[1]

y_change
