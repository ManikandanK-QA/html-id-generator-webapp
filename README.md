# HTML ID Generator for Test Automation

A small Flask app that reads an HTML file (or pasted markup), suggests a readable `id` for every element that needs one, lets you edit and select the suggestions, and gives the modified HTML back.

It is the browser companion to the [React & HTML ID Generator for VS Code](https://github.com/ManikandanK-QA/vscode-react-html-id-generator).

## Features

- Upload a `.html` file or paste markup.
- Suggestions prioritise interactive elements (`a`, `button`, `input`, `select`, `textarea`, `form`), then structural/content elements.
- Ids are built from the element's own signals: text, `href`, `class`, `name`, `type`, `placeholder`, `value`, `title`.
- Existing ids are never touched, and generated ids are guaranteed unique.
- Containers defer to their interactive children, so you get `button-save` instead of a noisy wrapper id.
- Edit any suggestion inline, filter the table, select all/none, then apply.
- Download or copy the modified HTML.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>.

Environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `IDGEN_HOST` | `127.0.0.1` | Bind address |
| `IDGEN_PORT` | `5000` | Port |
| `IDGEN_DEBUG` | `1` | Set to `0` to disable the Flask debugger |

## How it works

1. **Analyse** — `POST /analyze` parses the markup with BeautifulSoup and returns one suggestion per element:
   ```json
   {
     "suggestions": [
       {
         "element_type": "button",
         "content": "Save",
         "suggested_id": "button-save",
         "path": "form > button",
         "original_html": "<button>Save</button>",
         "element_key": "html:nth-of-type(1)/body:nth-of-type(1)/form:nth-of-type(1)/button:nth-of-type(1)"
       }
     ],
     "original_html": "…",
     "count": 1
   }
   ```
2. **Apply** — `POST /apply` receives the original markup plus a map of `element_key → id` and returns the updated markup.

Suggestions are addressed by a **structural key** (tag names plus their position among same-tag siblings), not by matching serialized HTML. Adding an `id` does not change the structure, so identical siblings such as two `<button>Save</button>` elements are updated independently and reliably.

## API

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| `GET` | `/` | — | The web UI |
| `GET` | `/health` | — | `{"status": "ok"}` |
| `POST` | `/analyze` | `multipart/form-data` (`file`) or form field `html_content` | `{suggestions, original_html, count}` |
| `POST` | `/apply` | JSON `{html_content, id_mapping}` | `{updated_html, applied}` |

Errors are returned as JSON with an `error` message and a `400` (bad input) or `413` (file too large) status. Uploads are capped at 16 MB and written to a temporary file with a sanitised name.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

24 tests cover the engine (slugging, deduplication, uniqueness, container handling, stable keys, applying to identical siblings) and the HTTP routes.

## Project structure

```
app.py                # Flask routes
id_engine.py          # suggestion + apply logic (framework free)
templates/index.html  # UI
static/css/style.css
static/js/main.js
tests/
├── test_id_engine.py
└── test_app.py
```

## Notes

- BeautifulSoup re-serialises the document, so whitespace/attribute quoting may be normalised in the output. Structure and content are preserved.
- The app is intended to run locally. Do not expose it publicly without adding authentication.

## License

MIT © Manikandan Kandasamy
