document.addEventListener('DOMContentLoaded', function () {
    const select = document.querySelector('.social-tagged-members-select');
    if (!select) {
        return;
    }

    const picker = document.createElement('div');
    picker.className = 'social-tagged-members-picker';

    const control = document.createElement('div');
    control.className = 'social-tagged-members-picker-control';

    const selectedMembers = document.createElement('div');
    selectedMembers.className = 'd-flex flex-wrap gap-2';

    const search = document.createElement('input');
    search.type = 'search';
    search.className = 'form-control';
    search.placeholder = 'Search and add members';
    search.setAttribute('aria-label', 'Search and add tagged members');
    search.autocomplete = 'off';

    const results = document.createElement('div');
    results.className = 'social-tagged-members-results';
    results.hidden = true;

    select.parentElement.insertBefore(picker, select);
    picker.append(control, results, select);
    control.append(selectedMembers, search);

    select.classList.add('visually-hidden');
    select.tabIndex = -1;
    select.setAttribute('aria-hidden', 'true');

    function render() {
        selectedMembers.replaceChildren();
        Array.from(select.selectedOptions).forEach(function (option) {
            const chip = document.createElement('span');
            chip.className = 'social-tagged-member-chip';
            chip.append(document.createTextNode(option.textContent));

            const removeButton = document.createElement('button');
            removeButton.type = 'button';
            removeButton.textContent = '×';
            removeButton.setAttribute(
                'aria-label',
                `Remove ${option.textContent}`,
            );
            removeButton.addEventListener('click', function () {
                option.selected = false;
                select.dispatchEvent(new Event('change', { bubbles: true }));
                search.focus();
            });

            chip.append(removeButton);
            selectedMembers.append(chip);
        });

        renderResults();
    }

    function renderResults() {
        results.replaceChildren();
        const query = search.value.trim().toLocaleLowerCase();

        Array.from(select.options).forEach(function (option) {
            if (
                option.selected
                || !option.textContent.toLocaleLowerCase().includes(query)
            ) {
                return;
            }

            const result = document.createElement('button');
            result.type = 'button';
            result.className = 'social-tagged-member-option';
            result.textContent = option.textContent;
            result.addEventListener('mousedown', function (event) {
                event.preventDefault();
            });
            result.addEventListener('click', function () {
                option.selected = true;
                select.dispatchEvent(new Event('change', { bubbles: true }));
                search.value = '';
                renderResults();
                search.focus();
            });
            results.append(result);
        });

        results.hidden = document.activeElement !== search || !results.childElementCount;
    }

    search.addEventListener('focus', renderResults);
    search.addEventListener('input', renderResults);
    search.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            results.hidden = true;
        } else if (event.key === 'Enter' && results.firstElementChild) {
            event.preventDefault();
            results.firstElementChild.click();
        }
    });
    picker.addEventListener('focusout', function (event) {
        if (!picker.contains(event.relatedTarget)) {
            results.hidden = true;
        }
    });
    select.addEventListener('change', render);
    select.form.addEventListener('reset', function () {
        window.setTimeout(render, 0);
    });

    render();
});
