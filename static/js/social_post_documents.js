document.addEventListener('DOMContentLoaded', function () {
    const entries = document.querySelector('#social-document-entries');
    const template = document.querySelector('#social-document-form-template');
    const addButton = document.querySelector('#social-add-document');
    const totalForms = document.querySelector('#id_documents-TOTAL_FORMS');

    function bindDraftSelect(select) {
        const row = select.closest('[data-document-entry]');
        const urlInput = row
            ? row.querySelector('.social-document-url')
            : document.querySelector('#id_document_url');
        const selectedOption = select.options[select.selectedIndex];

        if (urlInput && selectedOption && selectedOption.dataset.url) {
            urlInput.value = selectedOption.dataset.url;
        }
    }

    document.querySelectorAll('.social-document-draft').forEach(bindDraftSelect);
    document.addEventListener('change', function (event) {
        if (event.target.matches('.social-document-draft')) {
            bindDraftSelect(event.target);
        }
    });

    if (!entries || !template || !addButton || !totalForms) {
        return;
    }

    addButton.addEventListener('click', function () {
        const index = Number(totalForms.value);
        const markup = template.innerHTML.replace(/__prefix__/g, String(index));
        entries.insertAdjacentHTML('beforeend', markup);
        totalForms.value = String(index + 1);
    });

    entries.addEventListener('click', function (event) {
        const removeButton = event.target.closest('.social-document-remove');
        if (!removeButton) {
            return;
        }

        const row = removeButton.closest('[data-document-entry]');
        const deleteInput = row.querySelector('input[name$="-DELETE"]');
        if (deleteInput) {
            deleteInput.checked = true;
            row.hidden = true;
        }
    });
});
