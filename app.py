"""Streamlit app for converting DOCX blog posts to a WordPress import CSV."""

from __future__ import annotations

import csv
from io import StringIO

import pandas as pd
import streamlit as st

from converter import ConvertedPost, convert_many


CSV_COLUMNS = [
    "post_title",
    "post_name",
    "post_status",
    "post_type",
    "post_category",
    "meta_title",
    "meta_description",
    "post_content",
]


def build_dataframe(posts: list[ConvertedPost]) -> pd.DataFrame:
    """Build a DataFrame in the required WordPress import column order."""
    return pd.DataFrame([post.to_csv_row() for post in posts], columns=CSV_COLUMNS)


def _excel_safe_cell(value: object) -> object:
    """Remove internal line breaks so Excel keeps each post on one row."""
    if not isinstance(value, str):
        return value
    return " ".join(value.splitlines())


def dataframe_to_csv(df: pd.DataFrame) -> bytes:
    """Export an Excel-friendly UTF-8 CSV suitable for WP All Import."""
    export_df = df.map(_excel_safe_cell)
    buffer = StringIO()
    export_df.to_csv(
        buffer,
        index=False,
        encoding="utf-8",
        quoting=csv.QUOTE_ALL,
        lineterminator="\r\n",
    )
    return buffer.getvalue().encode("utf-8-sig")


def render_header() -> None:
    st.set_page_config(
        page_title="DOCX to WordPress CSV Converter",
        page_icon="DOCX",
        layout="wide",
    )
    st.title("DOCX to WordPress CSV Converter")
    st.caption("Convert one or many DOCX blog drafts into a WP All Import-ready CSV.")


def render_upload_section():
    st.subheader("Upload DOCX Files")
    uploaded_files = st.file_uploader(
        "Drag and drop DOCX files here",
        type=["docx"],
        accept_multiple_files=True,
        help="Each DOCX file becomes one WordPress blog post row.",
    )

    if uploaded_files:
        st.write("Uploaded files")
        for uploaded_file in uploaded_files:
            st.write(f"- {uploaded_file.name}")

    return uploaded_files


def render_category_section() -> str:
    st.subheader("Category Input")
    return st.text_input(
        "Post category",
        placeholder="Dogs, Cats, Pet Food, Pet Health",
        help="The entered value is used for every generated row.",
    )


def render_preview(df: pd.DataFrame) -> None:
    st.subheader("Preview")
    preview_df = df.rename(
        columns={
            "post_title": "Title",
            "post_name": "Slug",
            "meta_title": "Meta Title",
            "meta_description": "Meta Description",
        }
    )[["Title", "Slug", "Meta Title", "Meta Description"]]
    st.dataframe(preview_df, use_container_width=True, hide_index=True)


def main() -> None:
    render_header()

    with st.container(border=True):
        uploaded_files = render_upload_section()

    with st.container(border=True):
        category = render_category_section()

    if not uploaded_files:
        st.info("Upload one or more DOCX files to generate a CSV preview.")
        return

    posts, errors = convert_many(uploaded_files, category)

    for error in errors:
        st.error(error)

    if not posts:
        st.warning("No valid DOCX files were converted.")
        return

    df = build_dataframe(posts)

    with st.container(border=True):
        render_preview(df)

    st.subheader("Download CSV")
    csv_data = dataframe_to_csv(df)
    st.success("CSV generated successfully.")
    st.download_button(
        "Download CSV",
        data=csv_data,
        file_name="wordpress-import.csv",
        mime="text/csv",
        use_container_width=True,
    )


if __name__ == "__main__":
    main()
