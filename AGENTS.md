# Agent Guidelines

## Test organization

- Group tests by behavior or component instead of putting unrelated cases in one large test module.
- Keep discoverable test modules named `test_*.py`.
- Put shared Tkinter test setup and loading-loop helpers in `tests/ui_test_support.py`.
- Keep GUI entry-point tests in `tests/test_app_entrypoint.py`.
- Keep startup responsiveness and error tests in `tests/test_app_loading.py`.
- Keep password masking, copy, and export tests in `tests/test_password_visibility.py`.
- Keep `netsh` output parsing tests in `tests/test_profile_retrieval.py`.
- Use mocked profile data in tests; do not read real saved Wi-Fi passwords.
- Run the suite with `python -m unittest discover -s tests -v`.
