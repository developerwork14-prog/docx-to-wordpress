# DOCX to WordPress CSV Converter

A local Streamlit application that converts one or multiple `.docx` blog files into a WordPress import CSV compatible with WP All Import, WordPress, and WooCommerce blog imports.

## Features

- Single or batch DOCX upload with drag-and-drop support
- Automatic title extraction from the first non-empty line
- SEO-friendly slug generation
- DOCX body conversion to HTML
- Word heading structure converted to supported HTML headings
- Bold paragraphs converted to `<h2>`
- FAQ-style questions converted to `<h3>`
- `Q:` FAQ lines converted to `<h3>` and `A:` lines converted to `<p>`
- Common FAQ section labels converted to `<h2>`
- Normal text converted to `<p>`
- Word tables converted to HTML tables in their original document position
- Automatic meta title and meta description generation
- Explicit `Meta Title:` and `Meta Description:` lines used for metadata and excluded from content
- Category input applied to every generated post
- Preview table before download
- Excel-friendly UTF-8 CSV export with quoted fields
- Friendly errors for empty, corrupted, missing-title, and unsupported files

## CSV Columns

```text
post_title
post_name
post_status
post_type
post_category
meta_title
meta_description
post_content
```

## Project Structure

```text
docx-to-wordpress/
|-- app.py
|-- converter.py
|-- utils.py
|-- requirements.txt
`-- README.md
```

## Setup

Use Python 3.12 or newer.

```bash
cd docx-to-wordpress
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate the virtual environment with:

```bash
source .venv/bin/activate
```

## Run

```bash
streamlit run app.py
```

The app runs locally in your browser. No AI APIs, SEO APIs, OpenAI, Gemini, or external services are used.

## DOCX Formatting Rules

The first non-empty line becomes the WordPress post title.

Example title:

```text
What is DHA in Pet Food and Why Does My Puppy Need It?
```

Generated slug:

```text
what-is-dha-in-pet-food-and-why-does-my-puppy-need-it
```

Body conversion:

```text
Benefits of DHA
```

becomes:

```html
<h2>Benefits of DHA</h2>
```

```text
How much DHA does a puppy need?
```

becomes:

```html
<h3>How much DHA does a puppy need?</h3>
```

```text
Frequently Asked Questions
Q: Can puppies eat food with DHA?
A: Yes, DHA is commonly included in puppy food formulas.
```

becomes:

```html
<h2>Frequently Asked Questions</h2>
<h3>Can puppies eat food with DHA?</h3>
<p>Yes, DHA is commonly included in puppy food formulas.</p>
```

```text
DHA supports brain development.
```

becomes:

```html
<p>DHA supports brain development.</p>
```

Word tables are preserved in the body content as HTML tables.

Example DOCX table:

```text
Ingredient | Benefit
DHA        | Supports brain development
```

becomes:

```html
<table>
<tbody>
<tr><td>Ingredient</td><td>Benefit</td></tr>
<tr><td>DHA</td><td>Supports brain development</td></tr>
</tbody>
</table>
```

Explicit metadata lines in the DOCX are used for CSV metadata columns and removed from `post_content`.

```text
Meta Title: What Is DHA in Pet Food? Why Puppies Need DHA for Growth
Meta Description: Learn why DHA is essential for puppies and how it supports brain development.
```

These lines populate `meta_title` and `meta_description`; they are not exported inside the HTML content.

## Heading Structure

- Word `Heading 1` and `Heading 2` styles in the body are exported as `<h2>`.
- Word `Heading 3` styles in the body are exported as `<h3>`.
- Fully bold paragraphs are exported as `<h2>`.
- FAQ questions take priority and are exported as `<h3>`.
- `FAQ`, `FAQs`, and `Frequently Asked Questions` section titles are exported as `<h2>`.
- `Q:` FAQ labels are stripped and exported as `<h3>`.
- `A:` FAQ labels are stripped and exported as `<p>`.

## FAQ Detection

A paragraph is treated as a FAQ question when it ends with `?` or starts with one of:

```text
What, Why, How, When, Where, Can, Is, Are
```

Detected questions are converted to `<h3>`. Following normal paragraphs remain `<p>` answer content.

Lines starting with `Q:` are treated as FAQ questions. Lines starting with `A:` are treated as FAQ answers.

## Notes

- `post_status` is always `publish`.
- `post_type` is always `post`.
- Meta titles are limited to 60 characters.
- Meta descriptions are limited to 155 characters without cutting words in the middle.
- If no explicit metadata lines are present, metadata is generated automatically.
- Exported CSV fields are quoted and internal line breaks are flattened so Excel keeps each post on one row.
