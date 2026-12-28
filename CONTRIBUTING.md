# Contributing to Adaona

Thank you for helping improve Adaona. Open an issue for reproducible bugs or feature ideas. Contributions are accepted under the project's MIT license.

1. Fork the repository, create a focused branch, and install the project in a virtual environment: `python -m pip install -e .`.
2. Make one focused change. Preserve existing CLI flags and Termux compatibility.
3. Run `python -m unittest discover -s tests -v`. Test using authorized or original test media only; the offline suite does not download media.
4. Submit a pull request describing the problem, change, and test results. Mention your Python version and platform where relevant.

Never include passwords, browser cookies, session tokens, personal download history, private URLs, or real user data in logs, issues, screenshots, or commits. Report sensitive vulnerabilities privately to [contact@laitei.dev](mailto:contact@laitei.dev) rather than disclosing them in a public issue.
