def test_cli_imports():
    # catches syntax errors in modules the menu loads (setup_tools, naming)
    import pvpcut.cli  # noqa: F401
