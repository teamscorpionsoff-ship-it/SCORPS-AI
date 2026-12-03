# Workspace interface

The Streamlit frontend uses an ink, violet and mint visual theme. Shared presentation styles live in `frontend/theme.css`; Streamlit's native theme is configured in `.streamlit/config.toml`. No external fonts, image services, scripts or UI dependencies are needed.

The overview displays actual task counts, completion progress and the configured AI mode. Its three shortcuts navigate to Assistant, Tasks and Planner using the sidebar's existing workspace state; they do not execute backend actions. Task previews show up to five active tasks. User-supplied text interpolated into presentation HTML must be escaped.

Sign-in and registration use native Streamlit forms. The remaining screens retain native authenticated controls, loading/error feedback, private storage access, Google connection confirmation and exact-message approval. Presentation HTML is decorative; do not replace consequential controls with HTML lookalikes.

Responsive styles stack columns on smaller canvases and metric cards at phone widths. Keyboard focus indicators and reduced-motion preferences are preserved. Use semantic Streamlit test IDs for styling, and visually inspect after Streamlit upgrades because widget markup can change.

Verification: all nine workspace screens render in AppTest; dashboard shortcut tests confirm navigation. Desktop and 400-pixel Chrome previews were reviewed with loopback-only synthetic data. The preview API is temporary, ignored development material and is not part of public deployment.

Streamlit Cloud can launch the script without the repository root on Python's import path. Home.py resolves its own frontend directory before importing calendar_time, and reads CSS relative to the script. The isolated startup regression test runs AppTest from a different working directory with Python isolated mode; keep it passing when adding local frontend helpers.
