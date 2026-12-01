function chartValues(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;
    return {
        labels: JSON.parse(canvas.dataset.labels || "[]"),
        values: JSON.parse(canvas.dataset.values || "[]"),
    };
}

function createChart(canvasId, label, color, type = "bar") {
    const canvas = document.getElementById(canvasId);
    const data = chartValues(canvasId);
    if (!canvas || !data) return;

    new Chart(canvas, {
        type,
        data: {
            labels: data.labels,
            datasets: [{
                label,
                data: data.values,
                backgroundColor: color,
                borderColor: color,
                borderWidth: 1,
                tension: 0.35,
                fill: type === "line",
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: type === "bar" ? { y: { beginAtZero: true } } : {},
        },
    });
}

createChart("stockChart", "Stock units", "rgba(36, 107, 253, 0.75)");
createChart("salesChart", "Sales (GHS)", "rgba(25, 135, 84, 0.75)", "line");
