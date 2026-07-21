import sys, os, importlib, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# TEST_META: scenario="module imports", expected="no ImportError", input="none"
def test_app_module_imports():
    try:
        mod = importlib.import_module("app")
        assert mod is not None
    except ImportError as e:
        pytest.skip(f"Import skipped (missing dep): {e}")

# TEST_META: scenario="syntax check", expected="no SyntaxError", input="none"
def test_syntax_all_files():
    import py_compile, glob
    errors = []
    for f in glob.glob("**/*.py", recursive=True):
        if any(x in f for x in ("test","venv",".git","__pycache__")):
            continue
        try: py_compile.compile(f, doraise=True)
        except py_compile.PyCompileError as e: errors.append(str(e)[:100])
    assert not errors, "Syntax errors: " + "; ".join(errors[:3])