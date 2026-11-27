// File: static/js/main.js
document.addEventListener('DOMContentLoaded', function () {
    const VOID_ELEMENTS = new Set([
        'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
        'link', 'meta', 'param', 'source', 'track', 'wbr'
    ]);

    // --- Tab switching -----------------------------------------------------
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.getAttribute('data-tab');
            tabBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            tabContents.forEach(content => {
                content.classList.toggle('active', content.id === tabId);
            });
        });
    });

    // --- File upload -------------------------------------------------------
    const fileInput = document.getElementById('html-file');
    const fileNameDisplay = document.getElementById('file-name');

    fileInput.addEventListener('change', () => {
        fileNameDisplay.textContent = fileInput.files.length > 0
            ? fileInput.files[0].name
            : 'No file selected';
    });

    // --- Shared elements ---------------------------------------------------
    const uploadForm = document.getElementById('upload-form');
    const pasteForm = document.getElementById('paste-form');
    const loadingIndicator = document.getElementById('loading');
    const resultsSection = document.getElementById('results-section');
    const suggestionsBody = document.getElementById('suggestions-body');
    const applyButton = document.getElementById('apply-ids');
    const downloadButton = document.getElementById('download-html');
    const previewCode = document.querySelector('#html-preview code');

    uploadForm.addEventListener('submit', handleSubmit);
    pasteForm.addEventListener('submit', handleSubmit);

    function setLoading(isLoading) {
        loadingIndicator.classList.toggle('hidden', !isLoading);
    }

    function readJson(response) {
        return response.json().catch(() => ({}));
    }

    async function handleSubmit(event) {
        event.preventDefault();
        setLoading(true);

        const isFileUpload = event.target === uploadForm;
        const formData = new FormData();

        if (isFileUpload) {
            if (fileInput.files.length === 0) {
                alert('Please select a file first');
                setLoading(false);
                return;
            }
            formData.append('file', fileInput.files[0]);
        } else {
            const htmlContent = document.getElementById('html-textarea').value.trim();
            if (!htmlContent) {
                alert('Please paste some HTML content');
                setLoading(false);
                return;
            }
            formData.append('html_content', htmlContent);
        }

        try {
            const response = await fetch('/analyze', { method: 'POST', body: formData });
            const data = await readJson(response);

            if (!response.ok) {
                throw new Error(data.error || 'The server could not analyse this file.');
            }

            displayResults(data);
            resultsSection.classList.remove('hidden');
        } catch (error) {
            console.error('Error:', error);
            alert(error.message || 'An error occurred while analyzing the HTML');
        } finally {
            setLoading(false);
        }
    }

    // --- Results -----------------------------------------------------------
    function displayResults(data) {
        const suggestions = Array.isArray(data.suggestions) ? data.suggestions : [];

        suggestionsBody.innerHTML = '';
        window.originalHtml = data.original_html || '';
        window.updatedHtml = null;

        downloadButton.disabled = true;
        previewCode.textContent = formatHtml(window.originalHtml);

        if (suggestions.length === 0) {
            const row = document.createElement('tr');
            const cell = document.createElement('td');
            cell.colSpan = 5;
            cell.className = 'empty-state';
            cell.textContent = 'No elements need an ID — everything is already covered.';
            row.appendChild(cell);
            suggestionsBody.appendChild(row);
            applyButton.disabled = true;
            return;
        }

        const fragment = document.createDocumentFragment();

        suggestions.forEach(suggestion => {
            const row = document.createElement('tr');

            const selectCell = document.createElement('td');
            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.checked = true;
            checkbox.dataset.elementKey = suggestion.element_key || suggestion.original_html || '';
            selectCell.appendChild(checkbox);

            const elementCell = document.createElement('td');
            elementCell.textContent = suggestion.element_type;

            const contentCell = document.createElement('td');
            contentCell.className = 'element-content';
            contentCell.textContent = suggestion.content || '(No content)';
            contentCell.title = suggestion.content || '';

            const idCell = document.createElement('td');
            const idInput = document.createElement('input');
            idInput.type = 'text';
            idInput.className = 'editable-id';
            idInput.value = suggestion.suggested_id || '';
            idCell.appendChild(idInput);

            const pathCell = document.createElement('td');
            pathCell.className = 'element-path';
            pathCell.textContent = suggestion.path || '';
            pathCell.title = suggestion.path || '';

            row.append(selectCell, elementCell, contentCell, idCell, pathCell);
            fragment.appendChild(row);
        });

        suggestionsBody.appendChild(fragment);
        applyButton.disabled = false;
    }

    // --- HTML preview formatter -------------------------------------------
    // Splits on tags so text nodes are never wrapped in angle brackets.
    function formatHtml(html) {
        if (!html) return '';

        const tokens = html.replace(/\r\n/g, '\n').split(/(<[^>]*>)/g).filter(Boolean);
        const lines = [];
        let depth = 0;

        tokens.forEach(token => {
            if (token.startsWith('<')) {
                const isClosing = /^<\//.test(token);
                const isDeclaration = /^<(!|\?)/.test(token);
                const tagMatch = token.match(/^<\/?\s*([a-zA-Z0-9-]+)/);
                const tagName = tagMatch ? tagMatch[1].toLowerCase() : '';
                const isSelfClosing = /\/>$/.test(token) || VOID_ELEMENTS.has(tagName);

                if (isClosing && depth > 0) depth -= 1;
                lines.push('  '.repeat(depth) + token.trim());
                if (!isClosing && !isSelfClosing && !isDeclaration) depth += 1;
            } else {
                const text = token.trim();
                if (text) lines.push('  '.repeat(depth) + text);
            }
        });

        return lines.join('\n');
    }

    // --- Selection helpers -------------------------------------------------
    document.getElementById('select-all').addEventListener('click', () => {
        document.querySelectorAll('#suggestions-body input[type="checkbox"]')
            .forEach(checkbox => { checkbox.checked = true; });
    });

    document.getElementById('deselect-all').addEventListener('click', () => {
        document.querySelectorAll('#suggestions-body input[type="checkbox"]')
            .forEach(checkbox => { checkbox.checked = false; });
    });

    // --- Search ------------------------------------------------------------
    document.getElementById('search-suggestions').addEventListener('input', function () {
        const searchText = this.value.toLowerCase();
        document.querySelectorAll('#suggestions-body tr').forEach(row => {
            row.style.display = row.textContent.toLowerCase().includes(searchText) ? '' : 'none';
        });
    });

    // --- Apply -------------------------------------------------------------
    applyButton.addEventListener('click', async () => {
        const idMapping = {};
        let selected = 0;

        document.querySelectorAll('#suggestions-body input[type="checkbox"]:checked')
            .forEach(checkbox => {
                const row = checkbox.closest('tr');
                const idInput = row.querySelector('.editable-id');
                const key = checkbox.dataset.elementKey;
                if (!key || !idInput) return;
                const value = idInput.value.trim();
                if (!value) return;
                idMapping[key] = value;
                selected += 1;
            });

        if (selected === 0) {
            alert('Select at least one suggestion to apply.');
            return;
        }

        setLoading(true);
        try {
            const response = await fetch('/apply', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    html_content: window.originalHtml,
                    id_mapping: idMapping
                })
            });
            const data = await readJson(response);

            if (!response.ok) {
                throw new Error(data.error || 'The server could not apply these IDs.');
            }

            window.updatedHtml = data.updated_html;
            previewCode.textContent = formatHtml(data.updated_html);
            downloadButton.disabled = false;
        } catch (error) {
            console.error('Error:', error);
            alert(error.message || 'An error occurred while applying IDs');
        } finally {
            setLoading(false);
        }
    });

    // --- Download ----------------------------------------------------------
    downloadButton.addEventListener('click', () => {
        if (!window.updatedHtml) return;

        const blob = new Blob([window.updatedHtml], { type: 'text/html' });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');

        anchor.href = url;
        anchor.download = 'modified-with-ids.html';
        document.body.appendChild(anchor);
        anchor.click();

        setTimeout(() => {
            document.body.removeChild(anchor);
            URL.revokeObjectURL(url);
        }, 0);
    });
});
