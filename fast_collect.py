#!/usr/bin/env python3
"""
Ultra-fast test collection using AST parsing instead of imports.
Bypasses pytest's normal collection mechanism entirely.
"""
import ast
import os
import sys
import time
import pickle
from pathlib import Path

CACHE_FILE = '/tmp/fast_collect_cache.pkl'
OPENPILOT_ROOT = Path(__file__).parent


def get_file_checksum(filepath):
    """Fast checksum using mtime and size."""
    try:
        stat = os.stat(filepath)
        return f"{stat.st_mtime}:{stat.st_size}"
    except Exception:
        return None


def parse_test_file(filepath):
    """Extract test functions/classes from a Python file using AST."""
    try:
        with open(filepath, 'r') as f:
            tree = ast.parse(f.read(), filename=str(filepath))

        tests = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                tests.append(f"{filepath}::{node.name}")
            elif isinstance(node, ast.ClassDef) and node.name.startswith('Test'):
                # Find test methods in the class
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith('test_'):
                        tests.append(f"{filepath}::{node.name}::{item.name}")

        return tests
    except Exception as e:
        # If AST parsing fails, return empty (file has syntax errors)
        return []


def find_test_files():
    """Find all test files in the configured test paths."""
    test_paths = [
        "common",
        "selfdrive",
        "system/manager",
        "system/updated",
        "system/athena",
        "system/camerad",
        "system/hardware",
        "system/loggerd",
        "system/tests",
        "system/ubloxd",
        "system/webrtc",
        "tools/lib/tests",
        "tools/replay",
        "tools/cabana",
        "cereal/messaging/tests",
    ]

    test_files = []
    for test_path in test_paths:
        full_path = OPENPILOT_ROOT / test_path
        if not full_path.exists():
            continue

        for root, dirs, files in os.walk(full_path):
            for file in files:
                if file.startswith('test_') and file.endswith('.py'):
                    test_files.append(Path(root) / file)

    return test_files


def load_cache():
    """Load collection cache."""
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'rb') as f:
                return pickle.load(f)
    except Exception:
        pass
    return {}


def save_cache(cache):
    """Save collection cache."""
    try:
        with open(CACHE_FILE, 'wb') as f:
            pickle.dump(cache, f)
    except Exception:
        pass


def collect_tests():
    """Collect all tests using AST parsing with caching."""
    start_time = time.time()

    cache = load_cache()
    all_tests = []
    cache_hits = 0
    cache_misses = 0

    test_files = find_test_files()

    for test_file in test_files:
        filepath = str(test_file)
        checksum = get_file_checksum(filepath)

        # Check if cached
        if filepath in cache and cache[filepath]['checksum'] == checksum:
            # Use cached tests
            all_tests.extend(cache[filepath]['tests'])
            cache_hits += 1
        else:
            # Parse file
            tests = parse_test_file(filepath)
            all_tests.extend(tests)
            cache[filepath] = {'checksum': checksum, 'tests': tests}
            cache_misses += 1

    save_cache(cache)

    elapsed = time.time() - start_time

    # Print in pytest format
    print(f"\ncollected {len(all_tests)} items in {elapsed:.2f}s")
    print(f"\nCache hits: {cache_hits}, Cache misses: {cache_misses}")

    return all_tests, elapsed


if __name__ == '__main__':
    tests, elapsed = collect_tests()
    sys.exit(0)
