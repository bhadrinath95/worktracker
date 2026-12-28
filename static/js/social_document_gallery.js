document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-document-gallery]').forEach(function (gallery) {
        const track = gallery.querySelector('.social-document-track');
        const previousButton = gallery.querySelector('[data-gallery-previous]');
        const nextButton = gallery.querySelector('[data-gallery-next]');

        if (!track || !previousButton || !nextButton) {
            return;
        }

        function updateControls() {
            const hasOverflow = track.scrollWidth > track.clientWidth + 1;
            previousButton.hidden = !hasOverflow;
            nextButton.hidden = !hasOverflow;
            previousButton.disabled = track.scrollLeft <= 1;
            nextButton.disabled = (
                track.scrollLeft + track.clientWidth >= track.scrollWidth - 1
            );
        }

        previousButton.addEventListener('click', function () {
            track.scrollBy({ left: -track.clientWidth, behavior: 'smooth' });
        });
        nextButton.addEventListener('click', function () {
            track.scrollBy({ left: track.clientWidth, behavior: 'smooth' });
        });
        track.addEventListener('scroll', updateControls, { passive: true });
        window.addEventListener('resize', updateControls);
        updateControls();
    });
});
