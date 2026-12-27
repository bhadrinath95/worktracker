document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.social-post-image-frame').forEach(function (frame) {
        const taggedMembers = frame.querySelector('.social-tagged-members');
        if (!taggedMembers) {
            return;
        }

        const memberLinks = Array.from(
            taggedMembers.querySelectorAll('.social-tagged-member-link'),
        );
        if (!memberLinks.length) {
            return;
        }

        let highestZIndex = memberLinks.length;
        const overlap = 8;
        const avatarSize = memberLinks[0].offsetWidth;
        const totalWidth = memberLinks.length * avatarSize
            - (memberLinks.length - 1) * overlap;
        const initialLeft = Math.max(
            0,
            frame.clientWidth - 8 - totalWidth,
        );
        const initialTop = Math.max(0, frame.clientHeight - avatarSize - 8);

        memberLinks.forEach(function (memberLink, index) {
            memberLink.style.left = `${Math.min(
                initialLeft + index * (avatarSize - overlap),
                Math.max(0, frame.clientWidth - memberLink.offsetWidth),
            )}px`;
            memberLink.style.top = `${initialTop}px`;

            let dragState = null;
            let suppressClick = false;

            memberLink.addEventListener('click', function (event) {
                if (!suppressClick) {
                    return;
                }

                suppressClick = false;
                event.preventDefault();
                event.stopPropagation();
            }, true);

            memberLink.addEventListener('pointerdown', function (event) {
                if (event.button !== 0) {
                    return;
                }

                const frameRect = frame.getBoundingClientRect();
                const memberRect = memberLink.getBoundingClientRect();
                dragState = {
                    pointerId: event.pointerId,
                    pointerX: event.clientX,
                    pointerY: event.clientY,
                    left: memberRect.left - frameRect.left - frame.clientLeft,
                    top: memberRect.top - frameRect.top - frame.clientTop,
                    moved: false,
                };

                memberLink.style.zIndex = String(++highestZIndex);
                memberLink.setPointerCapture(event.pointerId);
                memberLink.classList.add('is-dragging');
            });

            memberLink.addEventListener('pointermove', function (event) {
                if (!dragState || event.pointerId !== dragState.pointerId) {
                    return;
                }

                const deltaX = event.clientX - dragState.pointerX;
                const deltaY = event.clientY - dragState.pointerY;
                if (Math.abs(deltaX) > 3 || Math.abs(deltaY) > 3) {
                    dragState.moved = true;
                }
                if (!dragState.moved) {
                    return;
                }

                const maxLeft = Math.max(0, frame.clientWidth - memberLink.offsetWidth);
                const maxTop = Math.max(0, frame.clientHeight - memberLink.offsetHeight);
                const left = Math.max(0, Math.min(maxLeft, dragState.left + deltaX));
                const top = Math.max(0, Math.min(maxTop, dragState.top + deltaY));

                memberLink.style.left = `${left}px`;
                memberLink.style.top = `${top}px`;
                event.preventDefault();
            });

            function stopDragging(event) {
                if (!dragState || event.pointerId !== dragState.pointerId) {
                    return;
                }

                if (dragState.moved) {
                    suppressClick = true;
                    window.setTimeout(function () {
                        suppressClick = false;
                    }, 0);
                    event.preventDefault();
                }
                dragState = null;
                memberLink.classList.remove('is-dragging');
            }

            memberLink.addEventListener('pointerup', stopDragging);
            memberLink.addEventListener('pointercancel', stopDragging);
        });
    });
});
