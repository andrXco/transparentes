def pytest_configure(config):
    config.addinivalue_line("markers", "live: opt-in requests to external providers")
