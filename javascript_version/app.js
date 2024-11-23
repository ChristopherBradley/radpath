const canvas = document.getElementById('drawingCanvas');
const ctx = canvas.getContext('2d');

const backgroundImg = new Image();
backgroundImg.src = 'map.png'; // Ensure this file is in the same directory or adjust the path accordingly

const circles = [];
const connections = [];
let lastPressedCircle = null;
let circleRadius = 15;

// Resize canvas to fit the background image
backgroundImg.onload = () => {
    canvas.width = backgroundImg.width;
    canvas.height = backgroundImg.height;
    ctx.drawImage(backgroundImg, 0, 0);
};

function drawCircle(x, y) {
    ctx.beginPath();
    ctx.arc(x, y, circleRadius, 0, 2 * Math.PI);
    ctx.fillStyle = 'rgba(0, 0, 0, 0.1)';
    ctx.fill();
    ctx.strokeStyle = 'black';
    ctx.lineWidth = 1;
    ctx.stroke();
    circles.push({ x, y });
}

function findClosestCircle(x, y) {
    return circles.find(circle => {
        const dx = circle.x - x;
        const dy = circle.y - y;
        return Math.sqrt(dx * dx + dy * dy) < circleRadius;
    });
}

function drawLine(x1, y1, x2, y2) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.strokeStyle = 'black';
    ctx.lineWidth = 1;
    ctx.stroke();
    connections.push([{ x: x1, y: y1 }, { x: x2, y: y2 }]);
}

function redraw() {
    ctx.drawImage(backgroundImg, 0, 0);
    connections.forEach(([p1, p2]) => drawLine(p1.x, p1.y, p2.x, p2.y));
    circles.forEach(circle => drawCircle(circle.x, circle.y));
}

canvas.addEventListener('mousedown', (event) => {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    const clickedCircle = findClosestCircle(x, y);

    if (!clickedCircle) {
        // Create a new circle
        drawCircle(x, y);
    }
    lastPressedCircle = clickedCircle || { x, y };
});

canvas.addEventListener('mouseup', (event) => {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    const releasedCircle = findClosestCircle(x, y);

    if (lastPressedCircle && releasedCircle && lastPressedCircle !== releasedCircle) {
        // Connect circles
        drawLine(lastPressedCircle.x, lastPressedCircle.y, releasedCircle.x, releasedCircle.y);
    } else if (releasedCircle && lastPressedCircle === releasedCircle) {
        // Remove circle if clicked twice
        const index = circles.indexOf(releasedCircle);
        if (index > -1) circles.splice(index, 1);
        connections = connections.filter(conn => !conn.includes(releasedCircle));
    }

    redraw();
    lastPressedCircle = null;
});
