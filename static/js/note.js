document.addEventListener("DOMContentLoaded", function () {

    const editor = document.getElementById("note-content");
    const preview = document.getElementById("markdown-preview");
    const saveStatus = document.getElementById("save-status");
    const typedMode = document.getElementById("typed-mode");
    const handwrittenMode = document.getElementById("handwritten-mode");
    const typedView = document.getElementById("typed-note-view");
    const handwrittenView = document.getElementById("handwritten-note-view");
    const canvas = document.getElementById("handwritten-canvas");
    const context = canvas.getContext("2d");
    const penColorButtons = document.querySelectorAll(".pen-color-button");
    const penSize = document.getElementById("pen-size");
    const penSizeValue = document.getElementById("pen-size-value");
    const eraserTool = document.getElementById("eraser-tool");
    const clearCanvas = document.getElementById("clear-canvas");
    const downloadImage = document.getElementById("download-image");
    let strokes = [];
    let activeStroke = null;
    let selectedPenColor = penColorButtons.length
        ? penColorButtons[0].dataset.color
        : "#212529";
    let erasing = false;
    let saveTimer;
    let drawingSavePending = false;
    let saveInProgress = false;
    let lastSavedDrawing = canvas.dataset.drawing;

    try {
        strokes = JSON.parse(lastSavedDrawing || "[]");
        if (!Array.isArray(strokes)) {
            strokes = [];
        }
    } catch (error) {
        saveStatus.innerHTML =
            '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Could not load drawing</span>';
    }

    function resizeCanvas() {
        const bounds = canvas.getBoundingClientRect();
        if (!bounds.width || !bounds.height) {
            return;
        }

        const pixelRatio = window.devicePixelRatio || 1;
        canvas.width = Math.round(bounds.width * pixelRatio);
        canvas.height = Math.round(bounds.height * pixelRatio);
        context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
        redrawCanvas();
    }

    function drawStroke(stroke) {
        if (!stroke.points || !stroke.points.length) {
            return;
        }

        const width = canvas.clientWidth;
        const height = canvas.clientHeight;
        context.save();
        context.globalCompositeOperation = stroke.erase ? "destination-out" : "source-over";
        context.strokeStyle = stroke.color;
        context.fillStyle = stroke.color;
        context.lineWidth = stroke.size;
        context.lineCap = "round";
        context.lineJoin = "round";

        if (stroke.points.length === 1) {
            context.beginPath();
            context.arc(
                stroke.points[0].x * width,
                stroke.points[0].y * height,
                stroke.size / 2,
                0,
                Math.PI * 2
            );
            context.fill();
        } else {
            context.beginPath();
            context.moveTo(stroke.points[0].x * width, stroke.points[0].y * height);
            stroke.points.slice(1).forEach(function (point) {
                context.lineTo(point.x * width, point.y * height);
            });
            context.stroke();
        }
        context.restore();
    }

    function redrawCanvas() {
        context.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
        strokes.forEach(drawStroke);
    }

    function setMode(handwritten) {
        typedView.hidden = handwritten;
        handwrittenView.hidden = !handwritten;
        typedMode.classList.toggle("btn-primary", !handwritten);
        typedMode.classList.toggle("btn-outline-primary", handwritten);
        typedMode.setAttribute("aria-pressed", String(!handwritten));
        handwrittenMode.classList.toggle("btn-primary", handwritten);
        handwrittenMode.classList.toggle("btn-outline-primary", !handwritten);
        handwrittenMode.setAttribute("aria-pressed", String(handwritten));
        if (handwritten) {
            resizeCanvas();
        }
    }

    typedMode.addEventListener("click", function () {
        setMode(false);
    });
    handwrittenMode.addEventListener("click", function () {
        setMode(true);
    });
    window.addEventListener("resize", resizeCanvas);
    penColorButtons.forEach(function (button) {
        button.addEventListener("click", function () {
            selectedPenColor = button.dataset.color;
            penColorButtons.forEach(function (colorButton) {
                colorButton.setAttribute(
                    "aria-pressed",
                    String(colorButton === button)
                );
            });
        });
    });
    penSize.addEventListener("input", function () {
        penSizeValue.textContent = penSize.value + " px";
    });
    eraserTool.addEventListener("click", function () {
        erasing = !erasing;
        eraserTool.setAttribute("aria-pressed", String(erasing));
        eraserTool.classList.toggle("active", erasing);
    });

    function saveDrawing() {
        clearTimeout(saveTimer);
        saveTimer = setTimeout(async function () {
            const drawing = JSON.stringify(strokes);
            if (drawing === lastSavedDrawing) {
                drawingSavePending = false;
                return;
            }
            if (saveInProgress) {
                return;
            }

            saveInProgress = true;
            saveStatus.innerHTML =
                '<span class="text-warning"><i class="bi bi-cloud-arrow-up"></i> Saving...</span>';
            const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]").value;
            const formData = new FormData();
            formData.append("drawing", drawing);
            let saved = false;
            try {
                const response = await fetch(canvas.dataset.saveUrl, {
                    method: "POST",
                    headers: { "X-CSRFToken": csrfToken },
                    body: formData
                });
                if (!response.ok) {
                    throw new Error("Drawing save failed with status " + response.status);
                }
                lastSavedDrawing = drawing;
                canvas.dataset.drawing = drawing;
                saved = true;
                saveStatus.innerHTML =
                    '<span class="text-success"><i class="bi bi-check-circle"></i> Saved</span>';
                drawingSavePending = drawing !== JSON.stringify(strokes);
            } catch (error) {
                saveStatus.innerHTML =
                    '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Save failed</span>';
                console.error(error);
            } finally {
                saveInProgress = false;
                if (saved && drawingSavePending && lastSavedDrawing !== JSON.stringify(strokes)) {
                    saveDrawing();
                }
            }
        }, 800);
    }

    function canvasPoint(event) {
        const bounds = canvas.getBoundingClientRect();
        return {
            x: Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width)),
            y: Math.max(0, Math.min(1, (event.clientY - bounds.top) / bounds.height))
        };
    }

    canvas.addEventListener("pointerdown", function (event) {
        if (event.button !== 0 && event.pointerType !== "touch") {
            return;
        }
        event.preventDefault();
        canvas.setPointerCapture(event.pointerId);
        activeStroke = {
            color: selectedPenColor,
            size: Number(penSize.value),
            erase: erasing,
            points: [canvasPoint(event)]
        };
        drawingSavePending = true;
        strokes.push(activeStroke);
        redrawCanvas();
    });

    canvas.addEventListener("pointermove", function (event) {
        if (!activeStroke) {
            return;
        }
        activeStroke.points.push(canvasPoint(event));
        redrawCanvas();
    });

    function finishStroke() {
        if (activeStroke) {
            activeStroke = null;
            saveDrawing();
        }
    }

    canvas.addEventListener("pointerup", finishStroke);
    canvas.addEventListener("pointercancel", finishStroke);
    clearCanvas.addEventListener("click", function () {
        if (strokes.length && window.confirm("Clear the entire handwritten note?")) {
            strokes = [];
            redrawCanvas();
            drawingSavePending = true;
            saveDrawing();
        }
    });
    downloadImage.addEventListener("click", function () {
        const imageCanvas = document.createElement("canvas");
        imageCanvas.width = canvas.width;
        imageCanvas.height = canvas.height;
        const imageContext = imageCanvas.getContext("2d");
        if (!imageContext) {
            saveStatus.innerHTML =
                '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Could not create image</span>';
            return;
        }

        imageContext.fillStyle = "#fff";
        imageContext.fillRect(0, 0, imageCanvas.width, imageCanvas.height);
        imageContext.drawImage(canvas, 0, 0);
        imageCanvas.toBlob(function (imageBlob) {
            if (!imageBlob) {
                saveStatus.innerHTML =
                    '<span class="text-danger"><i class="bi bi-exclamation-circle"></i> Image download failed</span>';
                return;
            }

            const imageUrl = URL.createObjectURL(imageBlob);
            const link = document.createElement("a");
            link.href = imageUrl;
            link.download = "handwritten-note.png";
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.setTimeout(function () {
                URL.revokeObjectURL(imageUrl);
            }, 1000);
            saveStatus.innerHTML =
                '<span class="text-success"><i class="bi bi-check-circle"></i> Image downloaded</span>';
        }, "image/png");
    });

    setMode(false);
    window.addEventListener("beforeunload", function (event) {
        if (drawingSavePending) {
            event.preventDefault();
            event.returnValue = "";
        }
    });


    /*
     * Render Markdown
     */

    function updatePreview() {

        const markdownText = editor.value;

        if (!markdownText.trim()) {

            preview.innerHTML = `
                <div class="text-muted text-center mt-5">
                    <i class="bi bi-eye-slash fs-2"></i>
                    <p class="mt-2">
                        Preview will appear here...
                    </p>
                </div>
            `;

            return;
        }

        preview.innerHTML = marked.parse(markdownText);
    }


    /*
     * Initial preview
     */

    updatePreview();


    /*
     * Update preview while typing
     */

    editor.addEventListener("input", function () {
        updatePreview();
    });


    /*
     * Export Preview as PDF
     */

    window.exportNotePDF = function () {

        if (!editor.value.trim()) {
            alert("There is no content to export.");
            return;
        }

        const printWindow = window.open("", "_blank");

        if (!printWindow) {
            alert("Please allow pop-ups to export the PDF.");
            return;
        }

        printWindow.document.write(`
            <!DOCTYPE html>

            <html>

            <head>

                <meta charset="UTF-8">

                <title>BhadriNote</title>

                <style>

                    @page {
                        size: A4;
                        margin: 20mm;
                    }

                    body {
                        font-family: Arial, sans-serif;
                        font-size: 14px;
                        line-height: 1.6;
                        color: #333;
                        margin: 0;
                        padding: 0;
                    }

                    h1 {
                        font-size: 28px;
                        margin-top: 0;
                        margin-bottom: 20px;
                    }

                    h2 {
                        font-size: 22px;
                        margin-top: 25px;
                    }

                    h3 {
                        font-size: 18px;
                        margin-top: 20px;
                    }

                    h4,
                    h5,
                    h6 {
                        margin-top: 18px;
                    }

                    p {
                        margin-bottom: 12px;
                    }

                    ul,
                    ol {
                        margin-bottom: 15px;
                    }

                    blockquote {
                        border-left: 4px solid #999;
                        padding-left: 15px;
                        margin-left: 0;
                        color: #666;
                    }

                    code {
                        background-color: #f3f3f3;
                        padding: 2px 5px;
                        border-radius: 3px;
                        font-family: monospace;
                    }

                    pre {
                        background-color: #f5f5f5;
                        padding: 15px;
                        border-radius: 6px;
                        white-space: pre-wrap;
                        overflow-wrap: break-word;
                        font-family: monospace;
                    }

                    table {
                        width: 100%;
                        border-collapse: collapse;
                        margin: 15px 0;
                    }

                    th,
                    td {
                        border: 1px solid #ccc;
                        padding: 8px;
                        text-align: left;
                    }

                    th {
                        background-color: #f2f2f2;
                    }

                    hr {
                        border: none;
                        border-top: 1px solid #ccc;
                        margin: 20px 0;
                    }

                    img {
                        max-width: 100%;
                    }

                    a {
                        color: #333;
                        text-decoration: none;
                    }

                </style>

            </head>

            <body>

                ${preview.innerHTML}

            </body>

            </html>
        `);

        printWindow.document.close();

        printWindow.onload = function () {

            printWindow.focus();

            printWindow.print();

        };

    };


    /*
     * Change status before HTMX request
     */

    document.body.addEventListener(
        "htmx:beforeRequest",
        function (event) {

            if (
                event.detail &&
                event.detail.elt &&
                event.detail.elt.id === "note-content"
            ) {

                saveStatus.innerHTML =
                    '<span class="text-warning">' +
                    '<i class="bi bi-cloud-arrow-up"></i> ' +
                    'Saving...' +
                    '</span>';
            }
        }
    );


    /*
     * Successful save
     */

    document.body.addEventListener(
        "htmx:afterRequest",
        function (event) {

            if (
                event.detail &&
                event.detail.elt &&
                event.detail.elt.id === "note-content"
            ) {

                if (event.detail.successful) {

                    saveStatus.innerHTML =
                        '<span class="text-success">' +
                        '<i class="bi bi-check-circle"></i> ' +
                        'Saved' +
                        '</span>';
                }
            }
        }
    );


    /*
     * Save error
     */

    document.body.addEventListener(
        "htmx:responseError",
        function (event) {

            if (
                event.detail &&
                event.detail.elt &&
                event.detail.elt.id === "note-content"
            ) {

                saveStatus.innerHTML =
                    '<span class="text-danger">' +
                    '<i class="bi bi-exclamation-circle"></i> ' +
                    'Save failed' +
                    '</span>';
            }
        }
    );

});